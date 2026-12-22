import re

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from otp_voucher.services.voucher_id import (
	UnknownIdGuard,
	VoucherIdFlow,
	new_voucher_id,
	normalize_voucher_id,
	voucher_qr_code,
)
from otp_voucher.tests.utils import (
	STORE_A,
	STORE_B,
	Replying,
	SmsCapture,
	clear_mobile,
	flow,
	lifecycle,
	make_voucher,
	setup_stores,
)

SALE = "Sales Invoice:ACC-SINV-TEST-0101"
MOBILE_ID = "+255-700000401"
ID_PATTERN = re.compile(r"^VCH-[2-9A-HJ-NP-Z]{4}-[2-9A-HJ-NP-Z]{4}$")


def id_voucher(amount=10000, mobile_no=None, **values):
	return make_voucher(mobile_no=mobile_no, amount=amount, redemption_method="Voucher ID", **values)


def delete_vouchers(names):
	if names:
		frappe.db.delete("Voucher Redemption", {"voucher": ["in", names]})
		frappe.db.delete("Voucher Allowed Store", {"parenttype": "OTP Voucher", "parent": ["in", names]})
		frappe.db.delete("OTP Voucher", {"name": ["in", names]})


class TestVoucherIdFormat(IntegrationTestCase):
	def test_new_id_is_random_and_readable(self):
		ids = {new_voucher_id() for _ in range(50)}
		self.assertEqual(len(ids), 50)
		for name in ids:
			self.assertRegex(name, ID_PATTERN)

	def test_normalize_accepts_common_typing(self):
		for raw in ("VCH-7K3Q-9XPM", "vch-7k3q-9xpm", " VCH 7K3Q 9XPM ", "7K3Q9XPM", "7k3q-9xpm"):
			self.assertEqual(normalize_voucher_id(raw), "VCH-7K3Q-9XPM")

	def test_normalize_rejects_what_cannot_be_an_id(self):
		for raw in ("", None, "VCH-2026-00032", "VCH-7K3Q-9XP", "VCH-7K3Q-9XP0", "VCH-7K3Q-9XPI"):
			self.assertIsNone(normalize_voucher_id(raw))

	def test_qr_code_is_an_svg_data_uri(self):
		self.assertTrue(voucher_qr_code("VCH-7K3Q-9XPM").startswith("data:image/svg+xml;base64,"))


class TestVoucherIdIssuance(IntegrationTestCase):
	def setUp(self):
		self.created = []

	def tearDown(self):
		delete_vouchers(self.created)

	def make_batch(self, method, rows):
		return frappe.get_doc(
			{
				"doctype": "Voucher Batch",
				"purpose": "Gift",
				"redemption_method": method,
				"issuance_reference": "PO-TEST-ID",
				"valid_from": nowdate(),
				"valid_upto": add_days(nowdate(), 30),
				"allocations": [{"mobile_no": m, "amount": a} for m, a in rows],
			}
		)

	def test_voucher_id_batch_needs_no_mobile_and_gets_random_ids(self):
		batch = self.make_batch("Voucher ID", [(None, 5000), (None, 7000), (MOBILE_ID, 9000)]).insert()
		batch.submit()
		names = [row.voucher for row in batch.allocations]
		self.created += names
		self.assertEqual(len(set(names)), 3)
		for name in names:
			self.assertRegex(name, ID_PATTERN)
			self.assertEqual(frappe.db.get_value("OTP Voucher", name, "redemption_method"), "Voucher ID")
		self.assertIsNone(frappe.db.get_value("OTP Voucher", names[0], "mobile_no"))
		self.assertEqual(frappe.db.get_value("OTP Voucher", names[2], "masked_mobile_no"), "255******401")
		batch.cancel()

	def test_sms_batch_still_needs_a_mobile_number(self):
		with self.assertRaises(frappe.ValidationError) as ctx:
			self.make_batch("SMS Code", [(None, 5000)]).insert()
		self.assertIn("mobile number is required", str(ctx.exception))

	def test_sms_voucher_keeps_naming_series_and_needs_mobile(self):
		clear_mobile(MOBILE_ID)
		voucher = make_voucher(MOBILE_ID)
		self.created.append(voucher.name)
		self.assertTrue(voucher.name.startswith(f"VCH-{nowdate()[:4]}-"))
		self.assertEqual(voucher.redemption_method, "SMS Code")
		with self.assertRaises(frappe.ValidationError):
			make_voucher(mobile_no=None)


class TestVoucherIdRedemption(IntegrationTestCase):
	def setUp(self):
		setup_stores()
		clear_mobile(MOBILE_ID)
		self.created = []
		self.flow = Replying(VoucherIdFlow(STORE_A))
		self.reset_guards()

	def tearDown(self):
		delete_vouchers(self.created)
		self.reset_guards()

	def reset_guards(self):
		settings = frappe.get_single("OTP Voucher Settings")
		for store in (STORE_A, STORE_B):
			UnknownIdGuard(store, settings).reset()

	def voucher(self, **values):
		voucher = id_voucher(**values)
		self.created.append(voucher.name)
		return voucher

	def redeem(self, voucher_id, total=15001, sale=SALE, store_flow=None):
		return (store_flow or self.flow).redeem(voucher_id, total, sale, "cashier")

	def test_redeem_reserves_in_one_step_without_sms(self):
		voucher = self.voucher()
		with SmsCapture() as sms:
			reply = self.redeem(voucher.name.lower())
		self.assertTrue(reply.ok, reply)
		self.assertEqual(sms.sent, {})
		self.assertEqual(reply.voucher, voucher.name)
		self.assertEqual(reply.status, "Reserved")
		redemption = frappe.get_doc("Voucher Redemption", reply.redemption)
		self.assertEqual(redemption.redemption_method, "Voucher ID")
		self.assertFalse(redemption.otp_request)
		self.assertEqual(redemption.store, STORE_A)
		self.assertEqual(frappe.db.get_value("OTP Voucher", voucher.name, "status"), "Reserved")

	def test_retry_of_the_same_sale_returns_the_same_reservation(self):
		voucher = self.voucher()
		first = self.redeem(voucher.name)
		second = self.redeem(voucher.name)
		self.assertTrue(second.ok)
		self.assertEqual(first.redemption, second.redemption)

	def test_second_store_and_second_sale_are_refused(self):
		voucher = self.voucher()
		self.assertTrue(self.redeem(voucher.name).ok)
		other_store = self.redeem(voucher.name, store_flow=Replying(VoucherIdFlow(STORE_B)))
		self.assertEqual(other_store.code, "IN_USE")
		other_sale = self.redeem(voucher.name, sale="Sales Invoice:ACC-SINV-TEST-0102")
		self.assertEqual(other_sale.code, "IN_USE")

	def test_full_lifecycle_redeems_the_voucher(self):
		voucher = self.voucher()
		reply = self.redeem(voucher.name)
		store = lifecycle(STORE_A)
		self.assertTrue(store.start_submission(reply.redemption, SALE, 15001).ok)
		self.assertTrue(store.confirm(reply.redemption, SALE, "ACC-SINV-TEST-0101").ok)
		self.assertEqual(frappe.db.get_value("OTP Voucher", voucher.name, "status"), "Redeemed")
		again = self.redeem(voucher.name, sale="Sales Invoice:ACC-SINV-TEST-0103")
		self.assertEqual(again.code, "ALREADY_REDEEMED")

	def test_sale_total_must_exceed_voucher_amount(self):
		voucher = self.voucher(amount=10000)
		self.assertEqual(self.redeem(voucher.name, total=10000).code, "SALE_TOTAL_TOO_LOW")
		self.assertEqual(frappe.db.get_value("OTP Voucher", voucher.name, "status"), "Active")

	def test_store_not_allowed_and_expired_are_refused(self):
		limited = self.voucher(allowed_stores=[{"store": STORE_B}])
		self.assertEqual(self.redeem(limited.name).code, "STORE_NOT_ELIGIBLE")
		expired = self.voucher(valid_from=add_days(nowdate(), -10), valid_upto=add_days(nowdate(), -1))
		self.assertEqual(self.redeem(expired.name).code, "EXPIRED")

	def test_sms_voucher_never_pays_by_id_alone(self):
		sms_voucher = make_voucher(MOBILE_ID)
		self.created.append(sms_voucher.name)
		reply = self.redeem(sms_voucher.name)
		self.assertEqual(reply.code, "CODE_REQUIRED")
		self.assertEqual(frappe.db.get_value("OTP Voucher", sms_voucher.name, "status"), "Active")
		self.assertEqual(UnknownIdGuard(STORE_A, frappe.get_single("OTP Voucher Settings")).count(), 0)

	def test_unknown_ids_lock_the_store_out(self):
		voucher = self.voucher()
		settings = frappe.get_single("OTP Voucher Settings")
		for left in range(settings.max_failed_attempts - 1, 0, -1):
			reply = self.redeem("VCH-2222-2222")
			self.assertEqual(reply.code, "NOT_FOUND")
			self.assertEqual(reply.attempts_left, left)
		self.assertEqual(self.redeem("VCH-2222-2222").code, "LOCKED")
		# Even a real ID is refused while the store is locked; other stores are not affected.
		self.assertEqual(self.redeem(voucher.name).code, "LOCKED")
		other = self.redeem(voucher.name, store_flow=Replying(VoucherIdFlow(STORE_B)))
		self.assertTrue(other.ok)

	def test_id_voucher_is_not_found_by_mobile_number(self):
		self.voucher(mobile_no=MOBILE_ID)
		with SmsCapture():
			reply = flow(STORE_A).request_otp(MOBILE_ID, 15001, SALE, frappe.generate_hash(), "cashier")
		self.assertEqual(reply.code, "NOT_FOUND")
