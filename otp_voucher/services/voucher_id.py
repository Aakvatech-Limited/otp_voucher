"""Voucher ID redemption: the cashier enters only the voucher ID, with no SMS code.

Anyone who has the ID of such a voucher can spend it, so these vouchers get a
random ID that cannot be guessed, and a store that enters too many unknown IDs
is locked out for a while.
"""

import base64
import io
import re
import secrets

import frappe
from frappe import _
from frappe.utils import cint

from otp_voucher.services.locking import lock_voucher, locked_doc
from otp_voucher.services.otp_flow import assert_total_exceeds, create_reservation, redemption_reply
from otp_voucher.services.redemption_method import ID_METHOD
from otp_voucher.services.result import Rejection
from otp_voucher.services.settings import get_settings
from otp_voucher.services.voucher_lookup import VoucherLookup

PREFIX = "VCH-"
# No 0/O or 1/I, so an ID read aloud or typed from a card is not misread.
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
ID_LENGTH = 8
OPEN_STATES = ("Reserved", "Pending Sale")


class VoucherIdFlow:
	"""Check a voucher ID and reserve the voucher for one store in one step."""

	def __init__(self, store):
		self.store = store
		self.settings = get_settings()
		self.guard = UnknownIdGuard(store, self.settings)

	def redeem(self, voucher_id, sale_total, sale_ref, cashier=None):
		self.guard.check_not_locked()
		voucher = lock_voucher(self._find(voucher_id))
		existing = self._existing_reservation(voucher, sale_ref)
		if existing:
			return redemption_reply(existing)
		VoucherLookup(voucher.mobile_no, self.store).assert_redeemable(voucher)
		assert_total_exceeds(sale_total, voucher)
		redemption = create_reservation(self.store, voucher, sale_ref, sale_total, cashier, self.settings)
		return redemption_reply(redemption)

	def _find(self, raw):
		if not isinstance(raw, str):
			raise Rejection("NOT_FOUND", _("Enter the voucher ID."))
		name = normalize_voucher_id(raw)
		method = name and frappe.db.get_value("OTP Voucher", name, "redemption_method")
		if method == ID_METHOD:
			return name
		if method or frappe.db.exists("OTP Voucher", raw.strip().upper()):
			# A sequential SMS voucher ID is easy to guess, so it never pays without the code.
			raise Rejection(
				"CODE_REQUIRED",
				_("This voucher needs the SMS code. Redeem it with the mobile number."),
			)
		self.guard.record_unknown()

	def _existing_reservation(self, voucher, sale_ref):
		"""A retry of the same sale gets its first reservation back."""
		if not voucher.current_redemption:
			return None
		redemption = locked_doc("Voucher Redemption", voucher.current_redemption)
		if redemption.store == self.store and redemption.sale_ref == sale_ref:
			if redemption.status in OPEN_STATES:
				return redemption
		return None


class UnknownIdGuard:
	"""Count unknown voucher IDs per store; too many lock the store out of voucher ID entry."""

	def __init__(self, store, settings):
		self.settings = settings
		self.key = frappe.cache.make_key(f"otp_voucher:unknown_voucher_id:{store}")

	def check_not_locked(self):
		if self.count() >= self.settings.max_failed_attempts:
			raise self._locked()

	def record_unknown(self):
		seconds = self.settings.lockout_minutes * 60
		# make_key in __init__ adds the site to the key, so the raw counter is site-scoped.
		# nosemgrep: frappe-cache-breaks-multitenancy
		frappe.cache.set(self.key, 0, ex=seconds, nx=True)
		count = frappe.cache.incrby(self.key, 1)
		if count >= self.settings.max_failed_attempts:
			frappe.cache.expire(self.key, seconds)  # the lockout runs from the last attempt
			raise self._locked()
		remaining = self.settings.max_failed_attempts - count
		raise Rejection(
			"NOT_FOUND",
			_("No voucher has this ID. {0} attempts left.").format(remaining),
			attempts_left=remaining,
		)

	def count(self):
		# nosemgrep: frappe-cache-breaks-multitenancy
		return cint(frappe.cache.get(self.key))

	def reset(self):
		frappe.cache.delete(self.key)

	def _locked(self):
		return Rejection(
			"LOCKED",
			_("Too many unknown voucher IDs. Voucher ID entry is locked for {0} minutes.").format(
				self.settings.lockout_minutes
			),
		)


def new_voucher_id():
	"""A random ID such as VCH-7K3Q-9XPM: 8 characters from 32 give about 10^12 IDs."""
	while True:
		chars = "".join(secrets.choice(ALPHABET) for _ in range(ID_LENGTH))
		name = f"{PREFIX}{chars[:4]}-{chars[4:]}"
		if not frappe.db.exists("OTP Voucher", name):
			return name


def normalize_voucher_id(raw):
	"""Accept 'vch-7k3q-9xpm', 'VCH 7K3Q 9XPM' or '7K3Q9XPM'. Return None if it cannot be one."""
	text = re.sub(r"[\s-]", "", (raw or "").upper())
	if text.startswith(PREFIX[:-1]):
		text = text[len(PREFIX) - 1 :]
	if len(text) != ID_LENGTH or any(char not in ALPHABET for char in text):
		return None
	return f"{PREFIX}{text[:4]}-{text[4:]}"


def voucher_qr_code(value):
	"""QR code of a voucher ID as an SVG data URI, for print formats made on the desk:
	<img src="{{ voucher_qr_code(doc.name) }}">"""
	from pyqrcode import create as qrcreate

	stream = io.BytesIO()
	qrcreate(str(value)).svg(stream, scale=5, quiet_zone=1)
	return "data:image/svg+xml;base64," + base64.b64encode(stream.getvalue()).decode()
