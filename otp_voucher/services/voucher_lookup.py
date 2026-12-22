import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from otp_voucher.services.redemption_method import SMS_METHOD
from otp_voucher.services.result import Rejection

LOOKUP_FIELDS = ["name", "status", "amount", "currency", "valid_from", "valid_upto", "creation"]


class VoucherLookup:
	"""Find the voucher a cashier may redeem for a mobile number at a store.

	Rule: soonest expiry first, then earliest issued. When none is eligible,
	the rejection names the most useful reason for the cashier.
	"""

	def __init__(self, mobile_no, store):
		self.mobile_no = mobile_no
		self.store = store
		self.today = getdate(nowdate())

	def find(self):
		vouchers = frappe.get_all(
			"OTP Voucher",
			# A Voucher ID voucher is never redeemed with an SMS code, even if it has a number.
			filters={"mobile_no": self.mobile_no, "redemption_method": SMS_METHOD},
			fields=LOOKUP_FIELDS,
			order_by="valid_upto asc, creation asc",
		)
		if not vouchers:
			raise Rejection("NOT_FOUND", _("No voucher is assigned to this mobile number."))
		for voucher in vouchers:
			if self.is_redeemable(voucher):
				return voucher
		raise self._reason(vouchers)

	def is_redeemable(self, voucher):
		return (
			voucher.status == "Active"
			and getdate(voucher.valid_from) <= self.today <= getdate(voucher.valid_upto)
			and self.store_allowed(voucher.name)
		)

	def assert_redeemable(self, voucher):
		"""Re-check one voucher, for example after taking its row lock."""
		if not self.is_redeemable(voucher):
			raise self._reason([voucher])

	def store_allowed(self, voucher_name):
		allowed = frappe.get_all(
			"Voucher Allowed Store",
			filters={"parenttype": "OTP Voucher", "parent": voucher_name},
			pluck="store",
		)
		return not allowed or self.store in allowed

	def _reason(self, vouchers):
		statuses = {v.status for v in vouchers}
		active = [v for v in vouchers if v.status == "Active"]
		if statuses & {"Reserved", "Pending Sale"}:
			return Rejection("IN_USE", _("This voucher is being redeemed in another sale."))
		if any(getdate(v.valid_from) > self.today for v in active):
			return Rejection("NOT_YET_VALID", _("This voucher is not valid yet."))
		if any(getdate(v.valid_upto) < self.today for v in active) or "Expired" in statuses:
			return Rejection("EXPIRED", _("This voucher has expired."))
		if active:
			return Rejection("STORE_NOT_ELIGIBLE", _("This voucher cannot be redeemed at this store."))
		if "Redeemed" in statuses:
			return Rejection("ALREADY_REDEEMED", _("This voucher has already been redeemed."))
		return Rejection("CANCELLED", _("This voucher has been cancelled."))
