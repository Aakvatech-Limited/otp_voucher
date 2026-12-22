# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, flt, getdate, nowdate

from otp_voucher.services.locking import lock_voucher, set_voucher_state
from otp_voucher.services.phone import mask_mobile, normalize_mobile
from otp_voucher.services.redemption_method import ID_METHOD, SMS_METHOD
from otp_voucher.services.settings import get_settings
from otp_voucher.services.voucher_id import new_voucher_id


class OTPVoucher(Document):
	"""A prepaid voucher assigned to a mobile number. It has no cash value and
	no cash-out path: it can only be applied as a discount on a store sale."""

	def autoname(self):
		# A Voucher ID pays without an SMS code, so it must not be guessable.
		# SMS Code vouchers keep the naming series.
		if self.redemption_method == ID_METHOD:
			self.name = new_voucher_id()

	def validate(self):
		self.redemption_method = self.redemption_method or SMS_METHOD
		self.set_mobile_no()
		self.set_defaults()
		self.validate_amount_and_dates()
		self.validate_status_change()

	def on_trash(self):
		if frappe.db.exists("Voucher Redemption", {"voucher": self.name}):
			frappe.throw(_("A voucher with redemptions cannot be deleted. Cancel it instead."))

	@frappe.whitelist()
	def cancel_voucher(self):
		self.check_permission("write")
		voucher = lock_voucher(self.name)
		if voucher.status != "Active":
			frappe.throw(
				_("Only an Active voucher can be cancelled. This voucher is {0}.").format(voucher.status)
			)
		set_voucher_state(voucher, "Cancelled")

	def set_mobile_no(self):
		if not self.mobile_no and self.redemption_method == SMS_METHOD:
			frappe.throw(_("A mobile number is required for an SMS Code voucher."))
		self.mobile_no = normalize_mobile(self.mobile_no) if self.mobile_no else None
		self.masked_mobile_no = mask_mobile(self.mobile_no) if self.mobile_no else None

	def set_defaults(self):
		settings = get_settings()
		self.currency = self.currency or settings.currency
		self.valid_from = self.valid_from or nowdate()
		if not self.valid_upto:
			self.valid_upto = add_days(self.valid_from, settings.default_validity_days)

	def validate_amount_and_dates(self):
		if flt(self.amount) <= 0:
			frappe.throw(_("Voucher amount must be more than zero."))
		if getdate(self.valid_upto) < getdate(self.valid_from):
			frappe.throw(_("Valid Up To cannot be before Valid From."))

	def validate_status_change(self):
		if self.is_new():
			self.status = "Active"
			return
		if self.has_value_changed("status") and not self.flags.allow_status_change:
			frappe.throw(_("Voucher status changes only through issuance, redemption or Cancel Voucher."))
