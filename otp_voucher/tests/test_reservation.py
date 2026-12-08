from datetime import timedelta

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime, nowdate

from otp_voucher.services.reservation import (
	expire_past_vouchers,
	expire_stale_reservations,
)
from otp_voucher.tests.utils import (
	MOBILE,
	STORE_A,
	STORE_B,
	SmsCapture,
	clear_mobile,
	flow,
	lifecycle,
	make_voucher,
	setup_stores,
)

SALE = "Sales Invoice:ACC-SINV-TEST-0002"


class TestReservationLifecycle(IntegrationTestCase):
	"""Acceptance tests 3, 6 and 8: pending sale, confirmation, release and retries."""

	def setUp(self):
		setup_stores()
		clear_mobile()
		self.voucher = make_voucher()
		store_flow = flow(STORE_A)
		with SmsCapture() as sms:
			request = store_flow.request_otp(MOBILE, 15001, SALE, frappe.generate_hash()).otp_request
		self.redemption = store_flow.verify_otp(request, sms.last(), 15001, SALE).redemption
		self.lifecycle = lifecycle(STORE_A)

	def status(self):
		return (
			frappe.db.get_value("OTP Voucher", self.voucher.name, "status"),
			frappe.db.get_value("Voucher Redemption", self.redemption, "status"),
		)

	def test_full_redemption_is_idempotent(self):
		self.assertTrue(self.lifecycle.start_submission(self.redemption, SALE, 15001).ok)
		self.assertTrue(self.lifecycle.start_submission(self.redemption, SALE, 15001).ok)
		self.assertEqual(self.status(), ("Pending Sale", "Pending Sale"))
		first = self.lifecycle.confirm(self.redemption, SALE, "ACC-SINV-TEST-0002")
		retry = self.lifecycle.confirm(self.redemption, SALE, "ACC-SINV-TEST-0002")
		self.assertTrue(first.ok and retry.ok)
		self.assertEqual(self.status(), ("Redeemed", "Redeemed"))
		self.assertEqual(
			frappe.db.count("Voucher Redemption", {"voucher": self.voucher.name, "status": "Redeemed"}), 1
		)
		voucher = frappe.get_doc("OTP Voucher", self.voucher.name)
		self.assertEqual(voucher.redeemed_store, STORE_A)
		self.assertEqual(voucher.redeemed_sale_ref, SALE)

	def test_submission_rechecks_total(self):
		reply = self.lifecycle.start_submission(self.redemption, SALE, 15000)
		self.assertEqual(reply.code, "SALE_TOTAL_TOO_LOW")
		self.assertEqual(self.status(), ("Reserved", "Reserved"))

	def test_release_returns_voucher(self):
		self.assertTrue(self.lifecycle.release(self.redemption, SALE, "abandoned").ok)
		self.assertEqual(self.status(), ("Active", "Released"))
		self.assertTrue(self.lifecycle.release(self.redemption, SALE).ok)
		self.assertEqual(self.lifecycle.start_submission(self.redemption, SALE, 15001).code, "NOT_RESERVED")

	def test_redeemed_cannot_be_released(self):
		self.lifecycle.start_submission(self.redemption, SALE, 15001)
		self.lifecycle.confirm(self.redemption, SALE, "ACC-SINV-TEST-0002")
		self.assertEqual(self.lifecycle.release(self.redemption, SALE).code, "ALREADY_REDEEMED")

	def test_other_store_cannot_touch_reservation(self):
		other = lifecycle(STORE_B)
		self.assertEqual(other.release(self.redemption, SALE).code, "NOT_FOUND")
		self.assertEqual(other.confirm(self.redemption, SALE, "X").code, "NOT_FOUND")

	def test_abort_returns_to_reserved(self):
		self.lifecycle.start_submission(self.redemption, SALE, 15001)
		self.assertTrue(self.lifecycle.abort_submission(self.redemption, SALE).ok)
		self.assertEqual(self.status(), ("Reserved", "Reserved"))

	def test_stale_reservation_expires_but_pending_sale_is_held(self):
		past = now_datetime() - timedelta(minutes=1)
		frappe.db.set_value("Voucher Redemption", self.redemption, "reserved_until", past)
		self.lifecycle.start_submission(self.redemption, SALE, 15001)
		self.assertEqual(self.status()[1], "Expired")
		self.assertEqual(self.status()[0], "Active")

	def test_scheduler_skips_pending_sale(self):
		self.lifecycle.start_submission(self.redemption, SALE, 15001)
		past = now_datetime() - timedelta(minutes=1)
		frappe.db.set_value("Voucher Redemption", self.redemption, "reserved_until", past)
		expire_stale_reservations()
		self.assertEqual(self.status(), ("Pending Sale", "Pending Sale"))

	def test_scheduler_expires_reserved(self):
		past = now_datetime() - timedelta(minutes=1)
		frappe.db.set_value("Voucher Redemption", self.redemption, "reserved_until", past)
		expire_stale_reservations()
		self.assertEqual(self.status(), ("Active", "Expired"))


class TestVoucherExpiry(IntegrationTestCase):
	def setUp(self):
		clear_mobile()

	def test_daily_job_expires_past_vouchers(self):
		voucher = make_voucher(valid_from=add_days(nowdate(), -5), valid_upto=add_days(nowdate(), -1))
		expire_past_vouchers()
		self.assertEqual(frappe.db.get_value("OTP Voucher", voucher.name, "status"), "Expired")
