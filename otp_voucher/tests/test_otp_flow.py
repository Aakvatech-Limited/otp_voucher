from datetime import timedelta

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, now_datetime, nowdate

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

SALE = "Sales Invoice:ACC-SINV-TEST-0001"


class TestOtpRequest(IntegrationTestCase):
	"""Acceptance tests 2, 5, 7, 8 (SMS part) and 9: what happens before a discount exists."""

	def setUp(self):
		setup_stores()
		clear_mobile()
		self.flow = flow(STORE_A)

	def request(self, total=15001, request_id=None, mobile=MOBILE):
		return self.flow.request_otp(mobile, total, SALE, request_id or frappe.generate_hash(), "cashier")

	def test_request_sends_code_and_stores_only_a_hash(self):
		voucher = make_voucher()
		with SmsCapture() as sms:
			reply = self.request()
		self.assertTrue(reply.ok)
		self.assertEqual(reply.voucher, voucher.name)
		self.assertEqual(reply.masked_mobile_no, "255******101")
		code = sms.last()
		self.assertEqual(len(code), 6)
		stored = frappe.db.get_value("Voucher OTP Request", reply.otp_request, "otp_hash")
		self.assertNotIn(code, stored)
		self.assertEqual(frappe.db.get_value("OTP Voucher", voucher.name, "status"), "Active")

	def test_equal_or_lower_total_sends_nothing(self):
		make_voucher()
		with SmsCapture() as sms:
			for total in (15000, 14999):
				reply = self.request(total)
				self.assertFalse(reply.ok)
				self.assertEqual(reply.code, "SALE_TOTAL_TOO_LOW")
		self.assertIsNone(sms.last())
		self.assertFalse(frappe.db.exists("Voucher OTP Request", {"mobile_no": MOBILE}))

	def test_validity_is_checked_before_amount(self):
		make_voucher(valid_from=add_days(nowdate(), -10), valid_upto=add_days(nowdate(), -1))
		with SmsCapture() as sms:
			reply = self.request(15000)
		self.assertEqual(reply.code, "EXPIRED")
		self.assertIsNone(sms.last())

	def test_redeemed_voucher_is_rejected_before_amount(self):
		voucher = make_voucher()
		frappe.db.set_value("OTP Voucher", voucher.name, "status", "Redeemed")
		with SmsCapture():
			reply = self.request(15001)
		self.assertEqual(reply.code, "ALREADY_REDEEMED")

	def test_unknown_and_invalid_numbers(self):
		with SmsCapture():
			self.assertEqual(self.request(mobile="0700000999").code, "NOT_FOUND")
			self.assertEqual(self.request(mobile="12ab").code, "INVALID_MOBILE")

	def test_store_restriction(self):
		make_voucher(allowed_stores=[{"store": STORE_B}])
		with SmsCapture():
			self.assertEqual(self.request().code, "STORE_NOT_ELIGIBLE")

	def test_soonest_expiry_is_offered_first(self):
		make_voucher(valid_upto=add_days(nowdate(), 60))
		soonest = make_voucher(valid_upto=add_days(nowdate(), 5))
		with SmsCapture():
			self.assertEqual(self.request().voucher, soonest.name)

	def test_resend_rules(self):
		make_voucher()
		with SmsCapture():
			first = self.request()
			self.assertEqual(self.request().code, "RESEND_TOO_SOON")
			self.age_requests(seconds=61)
			second = self.request()
			self.assertTrue(second.ok)
			self.age_requests(seconds=61)
			self.assertTrue(self.request().ok)
			self.age_requests(seconds=61)
			self.assertEqual(self.request().code, "SEND_LIMIT")
		self.assertEqual(
			frappe.db.get_value("Voucher OTP Request", first.otp_request, "status"), "Superseded"
		)

	def test_same_request_id_does_not_resend(self):
		make_voucher()
		with SmsCapture():
			first = self.request(request_id="retry-1")
			again = self.request(request_id="retry-1")
		self.assertEqual(first.otp_request, again.otp_request)
		self.assertEqual(frappe.db.count("Voucher OTP Request", {"mobile_no": MOBILE}), 1)

	def test_sms_failure_applies_nothing(self):
		voucher = make_voucher()
		with SmsCapture(fail=True):
			reply = self.request()
		self.assertEqual(reply.code, "SMS_FAILED")
		self.assertEqual(frappe.db.get_value("OTP Voucher", voucher.name, "status"), "Active")
		self.assertEqual(
			frappe.db.get_value("Voucher OTP Request", {"mobile_no": MOBILE}, "status"), "SMS Failed"
		)

	def test_retry_after_sms_failure_is_not_delayed(self):
		make_voucher()
		with SmsCapture(fail=True):
			self.request()
		with SmsCapture() as sms:
			reply = self.request()
		self.assertTrue(reply.ok)
		self.assertTrue(sms.last())

	def test_failed_sms_counts_toward_send_limit(self):
		make_voucher()
		with SmsCapture(fail=True):
			for _ in range(3):
				self.request()
		with SmsCapture():
			reply = self.request()
		self.assertEqual(reply.code, "SEND_LIMIT")

	@staticmethod
	def age_requests(seconds):
		for row in frappe.get_all("Voucher OTP Request", {"mobile_no": MOBILE}, ["name", "sent_at"]):
			frappe.db.set_value(
				"Voucher OTP Request", row.name, "sent_at", row.sent_at - timedelta(seconds=seconds)
			)


class TestOtpVerify(IntegrationTestCase):
	"""Acceptance tests 3, 4 and 5: verification, reservation and reuse."""

	def setUp(self):
		setup_stores()
		clear_mobile()
		self.voucher = make_voucher()
		self.flow = flow(STORE_A)
		with SmsCapture() as sms:
			self.otp_request = self.flow.request_otp(MOBILE, 15001, SALE, frappe.generate_hash()).otp_request
			self.code = sms.last()

	def verify(self, code, store=STORE_A, sale=SALE):
		return flow(store).verify_otp(self.otp_request, code, 15001, sale)

	def test_valid_code_reserves_voucher(self):
		reply = self.verify(self.code)
		self.assertTrue(reply.ok)
		self.assertEqual(reply.amount, 15000)
		self.assertEqual(frappe.db.get_value("OTP Voucher", self.voucher.name, "status"), "Reserved")
		again = self.verify(self.code)
		self.assertEqual(again.redemption, reply.redemption)

	def test_wrong_code_counts_and_locks(self):
		wrong = "000000" if self.code != "000000" else "111111"
		for left in (4, 3, 2, 1):
			reply = self.verify(wrong)
			self.assertEqual(reply.code, "OTP_INVALID")
			self.assertEqual(reply.attempts_left, left)
		self.assertEqual(self.verify(wrong).code, "LOCKED")
		self.assertEqual(self.verify(self.code).code, "LOCKED")
		self.assertEqual(frappe.db.get_value("OTP Voucher", self.voucher.name, "status"), "Active")

	def test_expired_code(self):
		frappe.db.set_value(
			"Voucher OTP Request", self.otp_request, "expires_at", now_datetime() - timedelta(seconds=1)
		)
		self.assertEqual(self.verify(self.code).code, "OTP_EXPIRED")

	def test_code_is_bound_to_store_and_sale(self):
		self.assertEqual(self.verify(self.code, store=STORE_B).code, "OTP_INVALID")
		self.assertEqual(self.verify(self.code, sale="Sales Invoice:OTHER").code, "OTP_INVALID")

	def test_second_store_cannot_use_reserved_or_redeemed_voucher(self):
		reply = self.verify(self.code)
		with SmsCapture():
			other = flow(STORE_B).request_otp(MOBILE, 15001, "Sales Invoice:B-1", frappe.generate_hash())
		self.assertEqual(other.code, "IN_USE")
		store_a = lifecycle(STORE_A)
		store_a.start_submission(reply.redemption, SALE, 15001)
		store_a.confirm(reply.redemption, SALE, "ACC-SINV-TEST-0001")
		with SmsCapture():
			other = flow(STORE_B).request_otp(MOBILE, 15001, "Sales Invoice:B-2", frappe.generate_hash())
		self.assertEqual(other.code, "ALREADY_REDEEMED")

	def test_basket_lowered_before_verify(self):
		reply = flow(STORE_A).verify_otp(self.otp_request, self.code, 15000, SALE)
		self.assertEqual(reply.code, "SALE_TOTAL_TOO_LOW")
