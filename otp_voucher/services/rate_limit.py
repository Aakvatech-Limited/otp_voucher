from frappe import _
from frappe.utils import add_to_date, cint, get_datetime, now_datetime, time_diff_in_seconds

from otp_voucher.services.locking import current_rows
from otp_voucher.services.result import Rejection


class OtpRateLimiter:
	"""SMS send and incorrect-attempt limits, counted per mobile number across all stores."""

	def __init__(self, mobile_no, settings):
		self.mobile_no = mobile_no
		self.settings = settings
		self.now = now_datetime()

	def check_can_send(self):
		self.check_not_locked()
		sends = self._recent_sends()
		if len(sends) >= self.settings.max_sends_per_window:
			raise Rejection(
				"SEND_LIMIT",
				_("Too many codes sent to this number. Try again in {0} minutes.").format(
					self.settings.send_window_minutes
				),
			)
		# A failed SMS reached nobody, so the cashier may retry at once; it still
		# counts toward the window cap above so a down gateway is not hammered.
		delivered = [row for row in sends if row.status != "SMS Failed"]
		if delivered:
			waited = time_diff_in_seconds(self.now, delivered[0].sent_at)
			wait = self.settings.resend_interval_seconds - cint(waited)
			if wait > 0:
				raise Rejection(
					"RESEND_TOO_SOON",
					_("Wait {0} seconds before requesting a new code.").format(wait),
					retry_after=wait,
				)

	def check_not_locked(self):
		locked_until = self.locked_until()
		if locked_until:
			minutes = max(1, cint(time_diff_in_seconds(locked_until, self.now) / 60))
			raise Rejection(
				"LOCKED",
				_("Too many incorrect codes. Verification is locked for {0} more minutes.").format(minutes),
			)

	def locked_until(self):
		since = add_to_date(self.now, minutes=-self.settings.lockout_minutes)
		failed = current_rows(
			"Voucher OTP Request",
			filters={
				"mobile_no": self.mobile_no,
				"last_failed_at": [">=", since],
				"failed_attempts": [">", 0],
			},
			fields=["failed_attempts", "last_failed_at"],
			order_by="last_failed_at desc",
		)
		if sum(cint(row.failed_attempts) for row in failed) < self.settings.max_failed_attempts:
			return None
		return add_to_date(get_datetime(failed[0].last_failed_at), minutes=self.settings.lockout_minutes)

	def remaining_attempts(self):
		since = add_to_date(self.now, minutes=-self.settings.lockout_minutes)
		failed = current_rows(
			"Voucher OTP Request",
			filters={"mobile_no": self.mobile_no, "last_failed_at": [">=", since]},
			fields=["failed_attempts"],
		)
		return max(0, self.settings.max_failed_attempts - sum(cint(row.failed_attempts) for row in failed))

	def _recent_sends(self):
		since = add_to_date(self.now, minutes=-self.settings.send_window_minutes)
		return current_rows(
			"Voucher OTP Request",
			filters={"mobile_no": self.mobile_no, "sent_at": [">=", since]},
			fields=["sent_at", "status"],
			order_by="sent_at desc",
		)
