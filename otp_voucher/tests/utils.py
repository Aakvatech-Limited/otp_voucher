from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate

from otp_voucher.services.otp_flow import OtpFlow
from otp_voucher.services.reservation import ReservationLifecycle
from otp_voucher.services.result import Rejection
from otp_voucher.services.sms import SmsDeliveryError

STORE_A = "_Test Store A"
STORE_B = "_Test Store B"
MOBILE = "+255-700000101"


class SmsCapture:
	"""Patch the SMS sender and keep the last code sent to each number."""

	def __init__(self, fail=False):
		self.fail = fail
		self.sent = {}

	def __enter__(self):
		self._patch = patch("otp_voucher.services.otp_flow.OtpSmsSender.send", self._send)
		self._patch.start()
		return self

	def __exit__(self, *exc):
		self._patch.stop()

	def _send(self, mobile_no, otp):
		if self.fail:
			raise SmsDeliveryError("ConnectionError")
		self.sent[mobile_no] = otp

	def last(self, mobile_no=MOBILE):
		return self.sent.get(mobile_no)


def make_store(name, user):
	if not frappe.db.exists("User", user):
		frappe.get_doc(
			{"doctype": "User", "email": user, "first_name": name, "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	frappe.get_doc("User", user).add_roles("Voucher Store Client")
	if not frappe.db.exists("Voucher Store", name):
		frappe.get_doc({"doctype": "Voucher Store", "store_name": name, "api_user": user}).insert(
			ignore_permissions=True
		)
	return name


def setup_stores():
	make_store(STORE_A, "store-a@example.com")
	make_store(STORE_B, "store-b@example.com")


def make_voucher(mobile_no=MOBILE, amount=15000, purpose="Gift", **values):
	doc = frappe.get_doc(
		{
			"doctype": "OTP Voucher",
			"purpose": purpose,
			"issuance_reference": "TEST-REF",
			"mobile_no": mobile_no,
			"amount": amount,
			"valid_from": values.pop("valid_from", nowdate()),
			"valid_upto": values.pop("valid_upto", add_days(nowdate(), 30)),
			**values,
		}
	)
	return doc.insert(ignore_permissions=True)


def clear_mobile(mobile_no=MOBILE):
	"""Remove earlier rows for the test number so rate limits start fresh."""
	vouchers = frappe.get_all("OTP Voucher", filters={"mobile_no": mobile_no}, pluck="name")
	if vouchers:
		frappe.db.delete("Voucher Redemption", {"voucher": ["in", vouchers]})
		frappe.db.delete("OTP Voucher", {"name": ["in", vouchers]})
	frappe.db.delete("Voucher OTP Request", {"mobile_no": mobile_no})


class Replying:
	"""Call a service the way otp_voucher.api.store does: a Rejection becomes a reply."""

	def __init__(self, target):
		self.target = target

	def __getattr__(self, name):
		method = getattr(self.target, name)

		def call(*args, **kwargs):
			try:
				return method(*args, **kwargs)
			except Rejection as rejection:
				return rejection.as_reply()

		return call


def flow(store):
	return Replying(OtpFlow(store))


def lifecycle(store):
	return Replying(ReservationLifecycle(store))
