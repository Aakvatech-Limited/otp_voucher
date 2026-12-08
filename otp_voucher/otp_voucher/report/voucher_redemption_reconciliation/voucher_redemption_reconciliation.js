// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

frappe.query_reports["Voucher Redemption Reconciliation"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -1),
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{ fieldname: "store", label: __("Store"), fieldtype: "Link", options: "Voucher Store" },
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: "\nReserved\nPending Sale\nRedeemed\nReleased\nExpired",
		},
		{ fieldname: "purpose", label: __("Purpose"), fieldtype: "Link", options: "Voucher Purpose" },
	],
};
