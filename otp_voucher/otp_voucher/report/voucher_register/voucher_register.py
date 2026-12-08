# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days


def execute(filters=None):
	return VoucherRegister(filters or {}).run()


class VoucherRegister:
	"""Status of every voucher allocation, with masked mobile numbers."""

	def __init__(self, filters):
		self.filters = frappe._dict(filters)

	def run(self):
		data = frappe.get_list(
			"OTP Voucher",
			filters=self.conditions(),
			fields=[
				"name",
				"status",
				"purpose",
				"voucher_batch",
				"customer",
				"issuance_reference",
				"masked_mobile_no",
				"recipient_name",
				"amount",
				"currency",
				"valid_upto",
				"redeemed_store",
				"redeemed_sale_ref",
				"redeemed_on",
			],
			order_by="creation desc",
		)
		return self.columns(), data, None, None, self.summary(data)

	def conditions(self):
		conditions = {}
		for key in ("status", "purpose", "customer", "voucher_batch"):
			if self.filters.get(key):
				conditions[key] = self.filters[key]
		if self.filters.get("from_date") and self.filters.get("to_date"):
			conditions["creation"] = ["between", [self.filters.from_date, add_days(self.filters.to_date, 1)]]
		return conditions

	@staticmethod
	def summary(data):
		def total(status=None):
			return sum(row.amount for row in data if status is None or row.status == status)

		return [
			{"label": _("Issued"), "value": total(), "datatype": "Currency", "indicator": "Blue"},
			{
				"label": _("Redeemed"),
				"value": total("Redeemed"),
				"datatype": "Currency",
				"indicator": "Green",
			},
			{"label": _("Active"), "value": total("Active"), "datatype": "Currency", "indicator": "Orange"},
		]

	@staticmethod
	def columns():
		return [
			{
				"label": _("Voucher"),
				"fieldname": "name",
				"fieldtype": "Link",
				"options": "OTP Voucher",
				"width": 150,
			},
			{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 100},
			{
				"label": _("Purpose"),
				"fieldname": "purpose",
				"fieldtype": "Link",
				"options": "Voucher Purpose",
				"width": 90,
			},
			{
				"label": _("Batch"),
				"fieldname": "voucher_batch",
				"fieldtype": "Link",
				"options": "Voucher Batch",
				"width": 120,
			},
			{
				"label": _("Funded By"),
				"fieldname": "customer",
				"fieldtype": "Link",
				"options": "Customer",
				"width": 150,
			},
			{"label": _("Reference"), "fieldname": "issuance_reference", "fieldtype": "Data", "width": 120},
			{"label": _("Mobile"), "fieldname": "masked_mobile_no", "fieldtype": "Data", "width": 120},
			{"label": _("Recipient"), "fieldname": "recipient_name", "fieldtype": "Data", "width": 140},
			{
				"label": _("Amount"),
				"fieldname": "amount",
				"fieldtype": "Currency",
				"options": "currency",
				"width": 110,
			},
			{"label": _("Valid Up To"), "fieldname": "valid_upto", "fieldtype": "Date", "width": 100},
			{
				"label": _("Store"),
				"fieldname": "redeemed_store",
				"fieldtype": "Link",
				"options": "Voucher Store",
				"width": 120,
			},
			{
				"label": _("Sale Reference"),
				"fieldname": "redeemed_sale_ref",
				"fieldtype": "Data",
				"width": 180,
			},
			{"label": _("Redeemed On"), "fieldname": "redeemed_on", "fieldtype": "Datetime", "width": 150},
			{
				"label": _("Currency"),
				"fieldname": "currency",
				"fieldtype": "Link",
				"options": "Currency",
				"hidden": 1,
			},
		]
