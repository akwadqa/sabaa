// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

frappe.ui.form.on("Sales Promotion", {
	setup(frm) {
		frm.set_query("price_list", () => ({ filters: { selling: 1 } }));
		frm.set_query("item_code", "items", () => ({ filters: { is_sales_item: 1 } }));
	},
});
