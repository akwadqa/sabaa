// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

frappe.ui.form.on("Sales Promotion", {
	setup(frm) {
		frm.set_query("price_list", () => ({ filters: { selling: 1 } }));
		frm.set_query("item_code", "items", () => ({ filters: { is_sales_item: 1 } }));
		frm.set_query("uom", "items", (doc, cdt, cdn) => ({
			query: "sabaa.sabaa.doctype.sales_promotion.sales_promotion.get_item_uoms",
			filters: { item_code: locals[cdt][cdn].item_code },
		}));
	},

	refresh(frm) {
		if (frm.doc.docstatus === 1) {
			frm.add_custom_button(__("Promotion Usage"), () =>
				frappe.set_route("query-report", "Promotion Usage", { sales_promotion: frm.doc.name })
			);
		}
	},
});
