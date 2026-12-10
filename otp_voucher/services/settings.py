import frappe
from frappe.utils import cint

DEFAULTS = {
	"currency": "TZS",
	"default_validity_days": 365,
	"country_code": "255",
	"local_number_length": 9,
	"otp_length": 6,
	"otp_validity_minutes": 5,
	"resend_interval_seconds": 60,
	"max_sends_per_window": 3,
	"send_window_minutes": 15,
	"max_failed_attempts": 5,
	"lockout_minutes": 15,
	"reservation_minutes": 10,
	"sms_timeout_seconds": 15,
}

INT_FIELDS = {key for key, value in DEFAULTS.items() if isinstance(value, int)}


def get_settings():
	"""Return OTP Voucher Settings with defaults for empty values."""
	doc = frappe.get_cached_doc("OTP Voucher Settings")
	values = frappe._dict(DEFAULTS)
	values.issuer_name = frappe.defaults.get_global_default("company") or ""
	for key in (*DEFAULTS, "issuer_name", "sms_template", "sender_parameter", "sender_id"):
		value = doc.get(key)
		if value in (None, ""):
			continue
		values[key] = cint(value) if key in INT_FIELDS else value
	return values
