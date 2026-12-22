import frappe
from frappe import _
from frappe.utils import add_to_date, flt, fmt_money, get_datetime, now_datetime

from otp_voucher.services.locking import current_rows, lock_voucher, locked_doc, set_voucher_state
from otp_voucher.services.otp import generate_otp, hash_otp, otp_matches
from otp_voucher.services.phone import InvalidMobileNumber, mask_mobile, normalize_mobile
from otp_voucher.services.rate_limit import OtpRateLimiter
from otp_voucher.services.redemption_method import SMS_METHOD
from otp_voucher.services.result import Rejection, success
from otp_voucher.services.settings import get_settings
from otp_voucher.services.sms import OtpSmsSender, SmsDeliveryError
from otp_voucher.services.voucher_lookup import VoucherLookup


class OtpFlow:
	"""Request and verify the checkout OTP for one store."""

	def __init__(self, store):
		self.store = store
		self.settings = get_settings()

	def request_otp(self, mobile_no, sale_total, sale_ref, request_id, cashier=None):
		# Plain read: a locking read here takes a gap lock on request_id, which
		# deadlocks concurrent requests against the winner's insert.
		if frappe.db.exists("Voucher OTP Request", {"store": self.store, "request_id": request_id}):
			return self._otp_reply(self._existing_request(request_id))
		mobile_no = self._normalize(mobile_no)
		lookup = VoucherLookup(mobile_no, self.store)
		voucher = lock_voucher(lookup.find().name)
		# A concurrent retry with the same request_id may have sent while we waited.
		existing = self._existing_request(request_id)
		if existing:
			return self._otp_reply(existing)
		lookup.assert_redeemable(voucher)
		assert_total_exceeds(sale_total, voucher)
		OtpRateLimiter(mobile_no, self.settings).check_can_send()
		return self._send(voucher, mobile_no, sale_total, sale_ref, request_id, cashier)

	def verify_otp(self, otp_request, otp, sale_total, sale_ref, cashier=None):
		request = self._own_request(otp_request, sale_ref)
		voucher = lock_voucher(request.voucher)
		request = locked_doc("Voucher OTP Request", request.name)
		if request.status == "Verified":
			return self._existing_reservation(request)
		OtpRateLimiter(request.mobile_no, self.settings).check_not_locked()
		self._assert_usable(request)
		if not otp_matches(otp, request.name, request.otp_hash):
			return self._record_failure(request)
		VoucherLookup(request.mobile_no, self.store).assert_redeemable(voucher)
		assert_total_exceeds(sale_total, voucher)
		return self._reserve(voucher, request, sale_total, cashier)

	def _send(self, voucher, mobile_no, sale_total, sale_ref, request_id, cashier):
		otp = generate_otp(self.settings.otp_length)
		now = now_datetime()
		request = frappe.get_doc(
			{
				"doctype": "Voucher OTP Request",
				"status": "Sent",
				"voucher": voucher.name,
				"store": self.store,
				"request_id": request_id,
				"sale_ref": sale_ref,
				"sale_total": flt(sale_total),
				"cashier": cashier,
				"mobile_no": mobile_no,
				"masked_mobile_no": mask_mobile(mobile_no),
				"sent_at": now,
				"expires_at": add_to_date(now, minutes=self.settings.otp_validity_minutes),
			}
		).insert(ignore_permissions=True)
		request.db_set("otp_hash", hash_otp(otp, request.name))
		try:
			OtpSmsSender(self.settings).send(mobile_no, otp)
		except SmsDeliveryError:
			request.db_set("status", "SMS Failed")
			raise Rejection("SMS_FAILED", _("The SMS could not be sent. Try again.")) from None
		self._supersede_others(request)
		return self._otp_reply(request)

	def _supersede_others(self, request):
		for row in current_rows(
			"Voucher OTP Request",
			filters={"voucher": request.voucher, "status": "Sent", "name": ["!=", request.name]},
			fields=["name"],
		):
			frappe.db.set_value("Voucher OTP Request", row.name, "status", "Superseded")

	def _reserve(self, voucher, request, sale_total, cashier):
		redemption = create_reservation(
			self.store,
			voucher,
			request.sale_ref,
			sale_total,
			cashier or request.cashier,
			self.settings,
			otp_request=request.name,
		)
		request.db_set("status", "Verified")
		return redemption_reply(redemption)

	def _record_failure(self, request):
		request.db_set({"failed_attempts": request.failed_attempts + 1, "last_failed_at": now_datetime()})
		limiter = OtpRateLimiter(request.mobile_no, self.settings)
		if limiter.locked_until():
			raise Rejection(
				"LOCKED",
				_("Too many incorrect codes. Verification is locked for {0} minutes.").format(
					self.settings.lockout_minutes
				),
			)
		remaining = limiter.remaining_attempts()
		raise Rejection(
			"OTP_INVALID",
			_("Incorrect code. {0} attempts left.").format(remaining),
			attempts_left=remaining,
		)

	def _assert_usable(self, request):
		if request.status == "Superseded":
			raise Rejection("OTP_SUPERSEDED", _("A newer code was sent. Use the latest code."))
		if request.status != "Sent":
			raise Rejection("OTP_INVALID", _("This code cannot be used. Request a new code."))
		if get_datetime(request.expires_at) < now_datetime():
			request.db_set("status", "Expired")
			raise Rejection("OTP_EXPIRED", _("The code has expired. Request a new code."))

	def _existing_reservation(self, request):
		rows = current_rows("Voucher Redemption", filters={"otp_request": request.name}, fields=["name"])
		redemption = locked_doc("Voucher Redemption", rows[0].name)
		if redemption.status not in ("Reserved", "Pending Sale"):
			raise Rejection("OTP_INVALID", _("This code was already used. Request a new code."))
		return redemption_reply(redemption)

	def _own_request(self, name, sale_ref):
		request = frappe.db.get_value(
			"Voucher OTP Request", name, ["name", "store", "sale_ref", "voucher"], as_dict=True
		)
		if not request or request.store != self.store or request.sale_ref != sale_ref:
			raise Rejection("OTP_INVALID", _("This code does not belong to this sale."))
		return frappe.get_doc("Voucher OTP Request", name)

	def _existing_request(self, request_id):
		rows = current_rows(
			"Voucher OTP Request", filters={"store": self.store, "request_id": request_id}, fields=["name"]
		)
		return locked_doc("Voucher OTP Request", rows[0].name) if rows else None

	def _otp_reply(self, request):
		if request.status == "SMS Failed":
			raise Rejection("SMS_FAILED", _("The SMS could not be sent. Try again."))
		voucher = frappe.db.get_value("OTP Voucher", request.voucher, ["amount", "currency"], as_dict=True)
		return success(
			otp_request=request.name,
			voucher=request.voucher,
			amount=voucher.amount,
			currency=voucher.currency,
			masked_mobile_no=request.masked_mobile_no,
			expires_at=str(request.expires_at),
			resend_after=self.settings.resend_interval_seconds,
		)

	@staticmethod
	def _normalize(mobile_no):
		try:
			return normalize_mobile(mobile_no)
		except InvalidMobileNumber as e:
			raise Rejection("INVALID_MOBILE", str(e)) from None


def create_reservation(store, voucher, sale_ref, sale_total, cashier, settings, otp_request=None):
	"""Reserve a locked voucher for one store sale. The caller has checked the voucher."""
	now = now_datetime()
	redemption = frappe.get_doc(
		{
			"doctype": "Voucher Redemption",
			"status": "Reserved",
			"voucher": voucher.name,
			"redemption_method": voucher.redemption_method or SMS_METHOD,
			"masked_mobile_no": voucher.masked_mobile_no,
			"amount": voucher.amount,
			"currency": voucher.currency,
			"store": store,
			"cashier": cashier,
			"sale_ref": sale_ref,
			"sale_total": flt(sale_total),
			"otp_request": otp_request,
			"reserved_at": now,
			"reserved_until": add_to_date(now, minutes=settings.reservation_minutes),
		}
	).insert(ignore_permissions=True)
	set_voucher_state(voucher, "Reserved", current_redemption=redemption.name)
	return redemption


def assert_total_exceeds(sale_total, voucher):
	if flt(sale_total) <= flt(voucher.amount):
		raise Rejection(
			"SALE_TOTAL_TOO_LOW",
			_("The sale total must be more than the voucher amount of {0}.").format(
				fmt_money(voucher.amount, currency=voucher.currency)
			),
		)


def redemption_reply(redemption):
	return success(
		redemption=redemption.name,
		status=redemption.status,
		voucher=redemption.voucher,
		amount=redemption.amount,
		currency=redemption.currency,
		masked_mobile_no=redemption.masked_mobile_no,
		reserved_until=str(redemption.reserved_until or ""),
	)
