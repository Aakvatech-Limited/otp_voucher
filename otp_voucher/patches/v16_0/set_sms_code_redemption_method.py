import frappe

from otp_voucher.services.redemption_method import SMS_METHOD


def execute():
	"""Vouchers, batches and redemptions made before Voucher ID redemption were all SMS Code."""
	for doctype in ("OTP Voucher", "Voucher Batch", "Voucher Redemption"):
		frappe.db.set_value(
			doctype,
			{"redemption_method": ["is", "not set"]},
			"redemption_method",
			SMS_METHOD,
			update_modified=False,
		)
