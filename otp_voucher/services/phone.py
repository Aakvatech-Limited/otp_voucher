import re

import frappe
import phonenumbers
from frappe import _
from phonenumbers import NumberParseException, PhoneNumberType

MOBILE_TYPES = (PhoneNumberType.MOBILE, PhoneNumberType.FIXED_LINE_OR_MOBILE)


class InvalidMobileNumber(frappe.ValidationError):
	pass


class MobileNumber:
	"""Normalize a mobile number to the Phone field format, such as +255-712345678.

	A number without a country code takes the country from System Settings."""

	def __init__(self, raw, region=None):
		self.raw = (raw or "").strip()
		self.region = region

	def normalize(self):
		number = self._parse()
		if not (phonenumbers.is_valid_number(number) and phonenumbers.number_type(number) in MOBILE_TYPES):
			self._throw()
		return f"+{number.country_code}-{phonenumbers.national_significant_number(number)}"

	def _parse(self):
		# "00" is the international prefix in most countries, but phonenumbers only
		# accepts the prefix of the default region (Tanzania uses 000).
		text = "+" + self.raw[2:] if self.raw.startswith("00") else self.raw
		try:
			return phonenumbers.parse(text, self.region or default_region())
		except NumberParseException:
			self._throw()

	def _throw(self):
		shown = frappe.utils.escape_html(self.raw) if self.raw else _("Empty")
		raise InvalidMobileNumber(_("{0} is not a valid mobile number.").format(shown))


def normalize_mobile(raw):
	return MobileNumber(raw).normalize()


def sms_number(mobile_no):
	"""SMS gateways expect digits only: +255-712345678 -> 255712345678."""
	return re.sub(r"\D", "", mobile_no or "")


def mask_mobile(mobile_no):
	"""Keep the first 3 and last 3 digits: +255-712345678 -> 255******678."""
	digits = sms_number(mobile_no)
	if len(digits) <= 6:
		return "*" * len(digits)
	return digits[:3] + "*" * (len(digits) - 6) + digits[-3:]


def default_region():
	country = frappe.get_system_settings("country")
	code = country and frappe.get_cached_value("Country", country, "code")
	return (code or "").upper() or None
