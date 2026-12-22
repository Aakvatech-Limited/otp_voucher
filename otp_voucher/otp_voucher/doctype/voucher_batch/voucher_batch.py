# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, flt, fmt_money, getdate, nowdate

from otp_voucher.services.locking import lock_voucher, set_voucher_state
from otp_voucher.services.phone import InvalidMobileNumber, normalize_mobile
from otp_voucher.services.redemption_method import ID_METHOD, SMS_METHOD
from otp_voucher.services.settings import get_settings


class VoucherBatch(Document):
	"""A funded batch of voucher allocations. Submitting the batch activates one
	OTP Voucher per allocation row."""

	def validate(self):
		settings = get_settings()
		self.currency = self.currency or settings.currency
		self.valid_from = self.valid_from or nowdate()
		self.valid_upto = self.valid_upto or add_days(self.valid_from, settings.default_validity_days)
		if getdate(self.valid_upto) < getdate(self.valid_from):
			frappe.throw(_("Valid Up To cannot be before Valid From."))
		self.validate_allocations()
		self.total_amount = sum(flt(row.amount) for row in self.allocations)
		self.voucher_count = len(self.allocations)
		self.title = (
			f"{self.customer or self.purpose} - {fmt_money(self.total_amount, currency=self.currency)}"
		)

	def validate_allocations(self):
		errors = AllocationValidator(self.allocations, self.redemption_method).errors()
		if errors:
			frappe.throw(
				"<br>".join(errors),
				title=_("Fix these allocations before activation"),
			)

	def on_submit(self):
		for row in self.allocations:
			voucher = frappe.get_doc(
				{
					"doctype": "OTP Voucher",
					"purpose": self.purpose,
					"voucher_batch": self.name,
					"redemption_method": self.redemption_method,
					"customer": self.customer,
					"issuance_reference": self.issuance_reference,
					"mobile_no": row.mobile_no,
					"recipient_name": row.recipient_name,
					"amount": row.amount,
					"currency": self.currency,
					"valid_from": self.valid_from,
					"valid_upto": self.valid_upto,
					"allowed_stores": [{"store": d.store} for d in self.allowed_stores],
				}
			).insert(ignore_permissions=True)
			row.db_set("voucher", voucher.name)

	def on_cancel(self):
		vouchers = [lock_voucher(row.voucher) for row in self.allocations if row.voucher]
		in_use = [v.name for v in vouchers if v.status != "Active"]
		if in_use:
			frappe.throw(
				_("These vouchers are already used or no longer active: {0}").format(", ".join(in_use))
			)
		for voucher in vouchers:
			set_voucher_state(voucher, "Cancelled")


class AllocationValidator:
	"""Collect every allocation error at once, so a bulk import is fixed in one pass."""

	def __init__(self, rows, redemption_method=SMS_METHOD):
		self.rows = rows
		self.needs_mobile = redemption_method != ID_METHOD

	def errors(self):
		errors, seen = [], {}
		for row in self.rows:
			error = self._row_error(row, seen)
			if error:
				errors.append(_("Row {0}: {1}").format(row.idx, error))
		return errors

	def _row_error(self, row, seen):
		if flt(row.amount) <= 0:
			return _("amount must be more than zero")
		if not row.mobile_no:
			return _("mobile number is required") if self.needs_mobile else None
		try:
			row.mobile_no = normalize_mobile(row.mobile_no)
		except InvalidMobileNumber as e:
			return str(e)
		if self.needs_mobile and row.mobile_no in seen:
			return _("duplicate of row {0} ({1})").format(seen[row.mobile_no], row.mobile_no)
		seen[row.mobile_no] = row.idx
		return None
