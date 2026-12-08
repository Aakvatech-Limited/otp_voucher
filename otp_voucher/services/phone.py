import re

import frappe
from frappe import _

from otp_voucher.services.settings import get_settings


class InvalidMobileNumber(frappe.ValidationError):
	pass


class MobileNumber:
	"""Normalize a mobile number to <country code><local number> digits."""

	def __init__(self, raw, country_code=None, local_length=None):
		settings = get_settings() if country_code is None or local_length is None else None
		self.raw = raw or ""
		self.country_code = str(country_code or settings.country_code)
		self.local_length = int(local_length or settings.local_number_length)

	def normalize(self):
		digits = re.sub(r"\D", "", self.raw.strip())
		local = self._local_part(digits)
		if not local or len(local) != self.local_length or local.startswith("0"):
			shown = frappe.utils.escape_html(self.raw) if self.raw else _("Empty")
			raise InvalidMobileNumber(_("{0} is not a valid mobile number.").format(shown))
		return self.country_code + local

	def _local_part(self, digits):
		if digits.startswith("00" + self.country_code):
			return digits[2 + len(self.country_code) :]
		if digits.startswith(self.country_code) and len(digits) == len(self.country_code) + self.local_length:
			return digits[len(self.country_code) :]
		if digits.startswith("0") and len(digits) == self.local_length + 1:
			return digits[1:]
		return digits


def normalize_mobile(raw):
	return MobileNumber(raw).normalize()


def mask_mobile(number):
	"""Keep the first 3 and last 3 digits: 255712345678 -> 255******678."""
	number = number or ""
	if len(number) <= 6:
		return "*" * len(number)
	return number[:3] + "*" * (len(number) - 6) + number[-3:]
