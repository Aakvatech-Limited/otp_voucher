"""Endpoints called by store servers (otp_voucher_client), never by browsers.

Each store authenticates with the API key of its Voucher Store user.
"""

import frappe
from frappe import _

from otp_voucher.services.otp_flow import OtpFlow
from otp_voucher.services.reservation import ReservationLifecycle
from otp_voucher.services.result import Rejection, success
from otp_voucher.services.voucher_id import VoucherIdFlow

STORE_ROLE = "Voucher Store Client"


def as_store(action):
	"""Run action(store) for the calling store; business rejections become replies."""
	store = current_store()
	try:
		return action(store)
	except Rejection as rejection:
		return rejection.as_reply()
	except frappe.QueryDeadlockError:
		# MariaDB already rolled the transaction back; end it cleanly so the
		# store gets a retryable reply instead of an HTTP 500.
		frappe.db.rollback()  # nosemgrep
		return Rejection("BUSY", _("The voucher service is busy. Try again.")).as_reply()


def current_store():
	if STORE_ROLE not in frappe.get_roles():
		raise frappe.PermissionError(_("Only participating store servers can call this method."))
	store = frappe.db.get_value("Voucher Store", {"api_user": frappe.session.user, "enabled": 1})
	if not store:
		raise frappe.PermissionError(_("This user is not linked to an enabled Voucher Store."))
	return store


@frappe.whitelist(methods=["POST"])
def ping():
	issuer = frappe.db.get_single_value("OTP Voucher Settings", "issuer_name")
	return as_store(lambda store: success(store=store, issuer=issuer))


@frappe.whitelist(methods=["POST"])
def request_otp(
	mobile_no: str, sale_total: float, sale_ref: str, request_id: str, cashier: str | None = None
):
	return as_store(
		lambda store: OtpFlow(store).request_otp(mobile_no, sale_total, sale_ref, request_id, cashier)
	)


@frappe.whitelist(methods=["POST"])
def verify_otp(otp_request: str, otp: str, sale_total: float, sale_ref: str, cashier: str | None = None):
	return as_store(lambda store: OtpFlow(store).verify_otp(otp_request, otp, sale_total, sale_ref, cashier))


@frappe.whitelist(methods=["POST"])
def redeem_voucher_id(voucher_id: str, sale_total: float, sale_ref: str, cashier: str | None = None):
	"""Check a Voucher ID voucher and reserve it in one step, with no SMS code."""
	return as_store(lambda store: VoucherIdFlow(store).redeem(voucher_id, sale_total, sale_ref, cashier))


@frappe.whitelist(methods=["POST"])
def start_submission(redemption: str, sale_ref: str, sale_total: float):
	return as_store(
		lambda store: ReservationLifecycle(store).start_submission(redemption, sale_ref, sale_total)
	)


@frappe.whitelist(methods=["POST"])
def abort_submission(redemption: str, sale_ref: str):
	return as_store(lambda store: ReservationLifecycle(store).abort_submission(redemption, sale_ref))


@frappe.whitelist(methods=["POST"])
def confirm_redemption(redemption: str, sale_ref: str, invoice: str):
	return as_store(lambda store: ReservationLifecycle(store).confirm(redemption, sale_ref, invoice))


@frappe.whitelist(methods=["POST"])
def release_redemption(redemption: str, sale_ref: str, reason: str | None = None):
	return as_store(lambda store: ReservationLifecycle(store).release(redemption, sale_ref, reason))
