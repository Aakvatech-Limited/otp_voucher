// Copyright (c) 2026, Aakvatech and contributors
// For license information, please see license.txt

frappe.ui.form.on("OTP Voucher", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.status === "Active") {
			frm.add_custom_button(__("Cancel Voucher"), () => {
				frappe.confirm(__("Cancel this voucher? It can no longer be redeemed."), () =>
					frm.call("cancel_voucher").then(() => frm.reload_doc())
				);
			});
		}
	},
});
