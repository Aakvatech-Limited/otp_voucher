# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

STORE_ROLE = "Voucher Store Client"


class VoucherStore(Document):
	def validate(self):
		if self.enabled and STORE_ROLE not in frappe.get_roles(self.api_user):
			frappe.msgprint(
				_("Give user {0} the {1} role, or the store cannot call the voucher API.").format(
					frappe.bold(self.api_user), frappe.bold(STORE_ROLE)
				),
				indicator="orange",
				alert=True,
			)
