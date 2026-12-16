// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

frappe.query_reports["Company Legal Documents Expiry"] = {
	filters: [
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: ["", "Current", "Renewed", "Cancelled"].map((value) => ({
				value,
				label: value ? __(value) : __("All"),
			})),
			default: "Current",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		const formatted = default_formatter(value, row, column, data);
		const name = data?.[`${column.fieldname}_name`];
		if (!name) return formatted;

		// Status shows as text as well as colour.
		const status = frappe.utils.escape_html(data[`${column.fieldname}_status`]);
		const color = data[`${column.fieldname}_color`];
		// Documents open on the Company Documents page (design decision 11).
		const url = `/app/company-documents?document=${encodeURIComponent(name)}`;
		return `<a href="${url}" class="indicator-pill ${color}" title="${status}">${formatted} · ${status}</a>`;
	},
};
