# Copyright (c) 2026, Aakvatech and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days


def execute(filters=None):
	return RedemptionReconciliation(filters or {}).run()


class RedemptionReconciliation:
	"""Redemptions per store and sale, to match against store invoices.

	Rows still Pending Sale are exceptions: the store submitted or tried to
	submit, and the central confirmation has not arrived yet.
	"""

	def __init__(self, filters):
		self.filters = frappe._dict(filters)

	def run(self):
		data = frappe.get_list(
			"Voucher Redemption",
			filters=self.conditions(),
			fields=[
				"name",
				"status",
				"voucher",
				"purpose",
				"voucher_batch",
				"store",
				"invoice",
				"sale_ref",
				"cashier",
				"amount",
				"sale_total",
				"currency",
				"reserved_at",
				"redeemed_at",
				"release_reason",
			],
			order_by="reserved_at desc",
		)
		return self.columns(), data, None, None, self.summary(data)

	def conditions(self):
		conditions = {}
		for key in ("store", "status", "purpose"):
			if self.filters.get(key):
				conditions[key] = self.filters[key]
		if self.filters.get("from_date") and self.filters.get("to_date"):
			conditions["reserved_at"] = [
				"between",
				[self.filters.from_date, add_days(self.filters.to_date, 1)],
			]
		return conditions

	@staticmethod
	def summary(data):
		redeemed = [row for row in data if row.status == "Redeemed"]
		pending = [row for row in data if row.status == "Pending Sale"]
		return [
			{"label": _("Redeemed"), "value": len(redeemed), "datatype": "Int", "indicator": "Green"},
			{
				"label": _("Redeemed Amount"),
				"value": sum(row.amount for row in redeemed),
				"datatype": "Currency",
				"indicator": "Green",
			},
			{
				"label": _("Awaiting Store Confirmation"),
				"value": len(pending),
				"datatype": "Int",
				"indicator": "Red",
			},
		]

	@staticmethod
	def columns():
		return [
			{
				"label": _("Redemption"),
				"fieldname": "name",
				"fieldtype": "Link",
				"options": "Voucher Redemption",
				"width": 150,
			},
			{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 100},
			{
				"label": _("Voucher"),
				"fieldname": "voucher",
				"fieldtype": "Link",
				"options": "OTP Voucher",
				"width": 140,
			},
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
				"label": _("Store"),
				"fieldname": "store",
				"fieldtype": "Link",
				"options": "Voucher Store",
				"width": 120,
			},
			{"label": _("Store Invoice"), "fieldname": "invoice", "fieldtype": "Data", "width": 160},
			{"label": _("Sale Reference"), "fieldname": "sale_ref", "fieldtype": "Data", "width": 180},
			{"label": _("Cashier"), "fieldname": "cashier", "fieldtype": "Data", "width": 140},
			{
				"label": _("Amount"),
				"fieldname": "amount",
				"fieldtype": "Currency",
				"options": "currency",
				"width": 110,
			},
			{
				"label": _("Sale Total"),
				"fieldname": "sale_total",
				"fieldtype": "Currency",
				"options": "currency",
				"width": 110,
			},
			{"label": _("Reserved At"), "fieldname": "reserved_at", "fieldtype": "Datetime", "width": 150},
			{"label": _("Redeemed At"), "fieldname": "redeemed_at", "fieldtype": "Datetime", "width": 150},
			{"label": _("Release Reason"), "fieldname": "release_reason", "fieldtype": "Data", "width": 160},
			{
				"label": _("Currency"),
				"fieldname": "currency",
				"fieldtype": "Link",
				"options": "Currency",
				"hidden": 1,
			},
		]
