from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from otp_voucher.api import store as api


class TestStoreApi(IntegrationTestCase):
	def test_deadlock_becomes_retryable_reply(self):
		def deadlock(store):
			raise frappe.QueryDeadlockError("Deadlock found when trying to get lock")

		with patch.object(api, "current_store", return_value="_Test Store A"):
			reply = api.as_store(deadlock)

		self.assertFalse(reply["ok"])
		self.assertEqual(reply["code"], "BUSY")
