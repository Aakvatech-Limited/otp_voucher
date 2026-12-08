# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

POSITIVE_FIELDS = (
	"otp_length",
	"otp_validity_minutes",
	"max_sends_per_window",
	"send_window_minutes",
	"max_failed_attempts",
	"lockout_minutes",
	"reservation_minutes",
	"local_number_length",
)


class OTPVoucherSettings(Document):
	def validate(self):
		if not (self.country_code or "").isdigit():
			frappe.throw(_("Mobile Country Code must contain digits only."))
		for fieldname in POSITIVE_FIELDS:
			if self.get(fieldname) not in (None, "") and cint(self.get(fieldname)) <= 0:
				frappe.throw(_("{0} must be more than zero.").format(_(self.meta.get_label(fieldname))))
		if cint(self.otp_length) and not 4 <= cint(self.otp_length) <= 10:
			frappe.throw(_("OTP Length must be between 4 and 10."))
		if "{otp}" not in (self.sms_template or ""):
			frappe.throw(_("The SMS template must contain {otp}."))
