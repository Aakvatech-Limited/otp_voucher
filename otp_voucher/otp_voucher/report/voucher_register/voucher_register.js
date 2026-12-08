// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

frappe.query_reports["Voucher Register"] = {
	filters: [
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: "\nActive\nReserved\nPending Sale\nRedeemed\nExpired\nCancelled",
		},
		{ fieldname: "purpose", label: __("Purpose"), fieldtype: "Link", options: "Voucher Purpose" },
		{ fieldname: "customer", label: __("Funded By"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "voucher_batch", label: __("Batch"), fieldtype: "Link", options: "Voucher Batch" },
		{ fieldname: "from_date", label: __("Issued From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Issued To"), fieldtype: "Date" },
	],
};
