// Limit the Item Code dropdown in Purchase Order items to items whose
// Default Supplier (Item Defaults) is the selected supplier, for the PO company.
frappe.ui.form.on("Purchase Order", {
	refresh(frm) {
		frm.set_query("item_code", "items", () => {
			if (!frm.doc.supplier) {
				frappe.throw(__("Please select the Supplier first"));
			}

			return {
				query: "sabaa.override.purchase_order_default_supplier.get_items_by_default_supplier",
				filters: {
					supplier: frm.doc.supplier,
					company: frm.doc.company,
					is_purchase_item: 1,
					has_variants: 0,
				},
			};
		});
	},
});
