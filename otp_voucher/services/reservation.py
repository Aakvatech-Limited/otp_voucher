import frappe
from frappe import _
from frappe.utils import add_to_date, flt, get_datetime, getdate, now_datetime, nowdate

from otp_voucher.services.locking import lock_voucher, locked_doc, set_voucher_state
from otp_voucher.services.otp_flow import assert_total_exceeds, redemption_reply
from otp_voucher.services.result import Rejection
from otp_voucher.services.settings import get_settings

OPEN_STATES = ("Reserved", "Pending Sale")


class ReservationLifecycle:
	"""Move a store's redemption through Reserved -> Pending Sale -> Redeemed.

	Every call is idempotent, so a store may retry it after a timeout.
	"""

	def __init__(self, store):
		self.store = store

	def start_submission(self, redemption, sale_ref, sale_total):
		voucher, doc = self._load(redemption, sale_ref)
		if doc.status == "Pending Sale":
			return redemption_reply(doc)
		self._assert_status(doc, "Reserved")
		if get_datetime(doc.reserved_until) < now_datetime():
			expire_redemption(doc, voucher)
			raise Rejection("RESERVATION_EXPIRED", _("The voucher reservation expired. Verify a new code."))
		assert_total_exceeds(sale_total, voucher)
		doc.db_set(
			{"status": "Pending Sale", "submission_started_at": now_datetime(), "sale_total": flt(sale_total)}
		)
		set_voucher_state(voucher, "Pending Sale")
		return redemption_reply(doc)

	def abort_submission(self, redemption, sale_ref):
		"""The store's submit failed and rolled back: hold the voucher as Reserved again."""
		voucher, doc = self._load(redemption, sale_ref)
		if doc.status == "Pending Sale":
			minutes = get_settings().reservation_minutes
			doc.db_set({"status": "Reserved", "reserved_until": add_to_date(now_datetime(), minutes=minutes)})
			set_voucher_state(voucher, "Reserved")
		return redemption_reply(doc)

	def confirm(self, redemption, sale_ref, invoice):
		voucher, doc = self._load(redemption, sale_ref)
		if doc.status == "Redeemed":
			return redemption_reply(doc)
		# Reserved is accepted too: a late abort from an earlier failed submit may
		# have moved it back after this sale's start_submission.
		if doc.status not in OPEN_STATES:
			self._assert_status(doc, "Pending Sale")
		now = now_datetime()
		doc.db_set({"status": "Redeemed", "redeemed_at": now, "invoice": invoice})
		set_voucher_state(
			voucher, "Redeemed", redeemed_store=self.store, redeemed_sale_ref=doc.sale_ref, redeemed_on=now
		)
		return redemption_reply(doc)

	def release(self, redemption, sale_ref, reason=None):
		voucher, doc = self._load(redemption, sale_ref)
		if doc.status == "Redeemed":
			raise Rejection("ALREADY_REDEEMED", _("A redeemed voucher cannot be released."))
		if doc.status in OPEN_STATES:
			doc.db_set({"status": "Released", "released_at": now_datetime(), "release_reason": reason})
			reopen_voucher(voucher, doc.name)
		return redemption_reply(doc)

	def _load(self, redemption, sale_ref):
		owner = frappe.db.get_value(
			"Voucher Redemption", redemption, ["voucher", "store", "sale_ref"], as_dict=True
		)
		if not owner or owner.store != self.store or owner.sale_ref != sale_ref:
			raise Rejection("NOT_FOUND", _("This voucher reservation does not belong to this sale."))
		voucher = lock_voucher(owner.voucher)
		return voucher, locked_doc("Voucher Redemption", redemption)

	@staticmethod
	def _assert_status(doc, expected):
		if doc.status != expected:
			raise Rejection(
				"NOT_RESERVED",
				_("The voucher reservation is {0}. Verify a new code.").format(_(doc.status)),
				status=doc.status,
			)


def expire_redemption(doc, voucher):
	doc.db_set(
		{"status": "Expired", "released_at": now_datetime(), "release_reason": "Reservation timed out"}
	)
	reopen_voucher(voucher, doc.name)


def reopen_voucher(voucher, redemption_name):
	if voucher.current_redemption != redemption_name or voucher.status not in OPEN_STATES:
		return
	expired = getdate(voucher.valid_upto) < getdate(nowdate())
	set_voucher_state(voucher, "Expired" if expired else "Active", current_redemption=None)


def expire_stale_reservations():
	"""Scheduler: release reservations whose sale never started submission.

	Pending Sale is never expired here; only the store may resolve it.
	"""
	for row in frappe.get_all(
		"Voucher Redemption",
		filters={"status": "Reserved", "reserved_until": ["<", now_datetime()]},
		fields=["name", "voucher"],
	):
		voucher = lock_voucher(row.voucher)
		doc = locked_doc("Voucher Redemption", row.name)
		if doc.status == "Reserved":
			expire_redemption(doc, voucher)
		frappe.db.commit()  # nosemgrep: frappe-manual-commit -- release each voucher lock promptly


def expire_past_vouchers():
	"""Scheduler: mark active vouchers past their end date as Expired."""
	for name in frappe.get_all(
		"OTP Voucher", filters={"status": "Active", "valid_upto": ["<", nowdate()]}, pluck="name"
	):
		voucher = lock_voucher(name)
		if voucher.status == "Active":
			set_voucher_state(voucher, "Expired")
		frappe.db.commit()  # nosemgrep: frappe-manual-commit -- release each voucher lock promptly
