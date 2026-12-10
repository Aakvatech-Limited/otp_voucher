from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from otp_voucher.api import store as store_api
from otp_voucher.services.phone import (
	InvalidMobileNumber,
	MobileNumber,
	mask_mobile,
	normalize_mobile,
	sms_number,
)
from otp_voucher.tests.utils import STORE_A, clear_mobile, make_voucher, setup_stores


class TestMobileNumber(IntegrationTestCase):
	def test_normalize(self):
		for raw in ("0712345678", "+255 712 345 678", "255712345678", "712345678", "00255712345678"):
			self.assertEqual(MobileNumber(raw, "TZ").normalize(), "+255-712345678")

	def test_country_code_overrides_default_region(self):
		self.assertEqual(MobileNumber("+254 712 345678", "TZ").normalize(), "+254-712345678")

	def test_default_region_comes_from_system_settings(self):
		with patch("frappe.get_system_settings", return_value="Tanzania"):
			self.assertEqual(normalize_mobile("0712345678"), "+255-712345678")

	def test_invalid(self):
		for raw in ("", "12345", "0012345678", "07123456789", "abc"):
			with self.assertRaises(InvalidMobileNumber):
				MobileNumber(raw, "TZ").normalize()

	def test_sms_and_mask_use_digits(self):
		self.assertEqual(sms_number("+255-712345678"), "255712345678")
		self.assertEqual(mask_mobile("+255-712345678"), "255******678")


class TestIssuance(IntegrationTestCase):
	"""Acceptance tests 1 and 10."""

	def setUp(self):
		for number in ("+255-700000201", "+255-700000202", "+255-700000301", "+255-700000302"):
			clear_mobile(number)

	def make_batch(self, rows):
		return frappe.get_doc(
			{
				"doctype": "Voucher Batch",
				"purpose": "Bonus",
				"issuance_reference": "PO-TEST-1",
				"valid_from": nowdate(),
				"valid_upto": add_days(nowdate(), 90),
				"allocations": [{"mobile_no": m, "amount": a} for m, a in rows],
			}
		)

	def test_batch_flags_duplicates_and_invalid_numbers_before_activation(self):
		batch = self.make_batch(
			[("0700000201", 15000), ("+255700000201", 5000), ("abc", 1000), ("0700000202", 0)]
		)
		with self.assertRaises(frappe.ValidationError) as ctx:
			batch.insert()
		message = str(ctx.exception)
		self.assertIn("Row 2", message)
		self.assertIn("duplicate of row 1", message)
		self.assertIn("Row 3", message)
		self.assertIn("Row 4", message)

	def test_submitted_batch_activates_distinct_vouchers(self):
		batch = self.make_batch([("0700000201", 15000), ("0700000202", 20000)]).insert()
		batch.submit()
		vouchers = [row.voucher for row in batch.allocations]
		self.assertEqual(len(set(vouchers)), 2)
		amounts = {frappe.db.get_value("OTP Voucher", v, "amount") for v in vouchers}
		self.assertEqual(amounts, {15000, 20000})
		self.assertEqual(frappe.db.get_value("OTP Voucher", vouchers[0], "purpose"), "Bonus")
		self.assertEqual(frappe.db.get_value("OTP Voucher", vouchers[0], "voucher_batch"), batch.name)
		batch.cancel()
		self.assertEqual(frappe.db.get_value("OTP Voucher", vouchers[0], "status"), "Cancelled")

	def test_individual_gift_and_bonus_record_purpose(self):
		gift = make_voucher("+255-700000301", purpose="Gift", issuance_reference="APPROVAL-7")
		bonus = make_voucher("+255-700000302", purpose="Bonus")
		self.assertEqual(gift.purpose, "Gift")
		self.assertEqual(gift.issuance_reference, "APPROVAL-7")
		self.assertEqual(bonus.purpose, "Bonus")
		self.assertEqual(gift.masked_mobile_no, "255******301")

	def test_amount_and_status_are_protected(self):
		voucher = make_voucher("+255-700000301")
		voucher.status = "Redeemed"
		with self.assertRaises(frappe.ValidationError):
			voucher.save()
		with self.assertRaises(frappe.ValidationError):
			make_voucher("+255-700000302", amount=0)

	def test_no_cash_out_path(self):
		meta = frappe.get_meta("OTP Voucher")
		self.assertFalse([f for f in meta.fields if "cash" in f.fieldname or "refund" in f.fieldname])
		methods = [
			m for m in dir(frappe.get_doc("OTP Voucher", make_voucher("+255-700000301").name)) if "cash" in m
		]
		self.assertEqual(methods, [])


class TestStoreApiAccess(IntegrationTestCase):
	def setUp(self):
		setup_stores()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_store_user_is_resolved(self):
		frappe.set_user("store-a@example.com")
		self.assertEqual(store_api.ping().store, STORE_A)

	def test_user_without_store_role_is_refused(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			store_api.ping()
