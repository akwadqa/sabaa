// Limit the UOM dropdown on item rows to the item's stock UOM and the UOMs in its
// conversion factors table. Saving any other UOM is refused on the server
// (sabaa.override.item_uom.validate_item_uoms).
(() => {
	const DOCTYPES = ["Sales Order", "Delivery Note", "Sales Invoice"];

	function set_uom_query(frm) {
		if (!frm.fields_dict.items?.grid.get_field("uom")) return;

		frm.set_query("uom", "items", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			if (!row.item_code) {
				frappe.throw(__("Please select the Item first"));
			}

			return {
				query: "sabaa.override.item_uom.item_uom_query",
				filters: { item_code: row.item_code },
			};
		});
	}

	// ERPNext sets its own UOM query when the form is set up; set ours afterwards.
	DOCTYPES.forEach((doctype) => {
		frappe.ui.form.on(doctype, {
			onload: set_uom_query,
			refresh: set_uom_query,
		});
	});
})();
