import frappe
import requests
from frappe.core.doctype.sms_settings.sms_settings import get_headers

from otp_voucher.services.phone import sms_number


class SmsDeliveryError(Exception):
	pass


class OtpSmsSender:
	"""Send an OTP through the gateway in SMS Settings.

	Frappe's send_sms writes the message to SMS Log, which would store the
	readable OTP. This sender reuses the gateway settings without that log.
	"""

	def __init__(self, settings):
		self.settings = settings

	def send(self, mobile_no, otp):
		gateway = frappe.get_cached_doc("SMS Settings")
		if not gateway.sms_gateway_url:
			raise SmsDeliveryError("SMS gateway is not configured")
		params = self._params(gateway, mobile_no, self.render(otp))
		self._post(gateway, params)

	def render(self, otp):
		message = self.settings.sms_template or ""
		for key, value in (
			("{issuer_name}", self.settings.issuer_name),
			("{minutes}", str(self.settings.otp_validity_minutes)),
			("{otp}", otp),
		):
			message = message.replace(key, value)
		return message

	def _params(self, gateway, mobile_no, message):
		params = {gateway.message_parameter: message, gateway.receiver_parameter: sms_number(mobile_no)}
		for row in gateway.get("parameters"):
			if not row.header:
				params[row.parameter] = row.value
		if self.settings.sender_parameter and self.settings.sender_id:
			params[self.settings.sender_parameter] = self.settings.sender_id
		return params

	def _post(self, gateway, params):
		headers = get_headers(gateway)
		kwargs = {"headers": headers, "timeout": self.settings.sms_timeout_seconds}
		if headers.get("Content-Type") == "application/json":
			kwargs["json"] = params
		elif gateway.use_post:
			kwargs["data"] = params
		else:
			kwargs["params"] = params
		method = requests.post if gateway.use_post else requests.get
		try:
			response = method(gateway.sms_gateway_url, **kwargs)
			response.raise_for_status()
		except requests.RequestException as e:
			# Never log the request: its parameters hold the OTP and may hold gateway credentials.
			status = getattr(e.response, "status_code", None)
			frappe.log_error(title="OTP Voucher SMS failed", message=f"{type(e).__name__} (status {status})")
			raise SmsDeliveryError(type(e).__name__) from None
