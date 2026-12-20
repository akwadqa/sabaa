// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

frappe.query_reports["Promotion Usage"] = {
	filters: [
		{
			fieldname: "sales_promotion",
			label: __("Sales Promotion"),
			fieldtype: "Link",
			options: "Sales Promotion",
			reqd: 1,
		},
		{
			fieldname: "document_type",
			label: __("Document Type"),
			fieldtype: "Select",
			// no empty option: an order and the invoice made from it would both count
			options: ["Sales Invoice", "Sales Order"],
			default: "Sales Invoice",
			reqd: 1,
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "Link",
			options: "Item",
		},
	],
	// A sum of rates means nothing: leave Rate empty in the total row and in a copy of it.
	get_datatable_options(options) {
		const column_total = options.hooks && options.hooks.columnTotal;
		options.hooks = {
			...options.hooks,
			columnTotal(values, cell, type) {
				if (cell.column && cell.column.fieldname === "rate") return "";
				return column_total ? column_total.call(this, values, cell, type) : null;
			},
		};
		return options;
	},
	// Link columns open in a new tab, so the report stays open (Frappe below v16).
	formatter(value, row, column, data, default_formatter) {
		// the total row has no data
		if (column.fieldname === "rate" && !data) return "";
		const doctype =
			column.fieldtype === "Dynamic Link" ? data && data[column.options] : column.options;
		if (!value || !data || !["Link", "Dynamic Link"].includes(column.fieldtype) || !doctype) {
			return default_formatter(value, row, column, data);
		}

		const href = `/app/${frappe.router.slug(doctype)}/${encodeURIComponent(value)}`;
		return `<a href="${href}" target="_blank" rel="noopener">${frappe.utils.escape_html(value)}</a>`;
	},
};
