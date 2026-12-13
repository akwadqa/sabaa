// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

frappe.query_reports["Employee Master Info"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "department",
			label: __("Department"),
			fieldtype: "Link",
			options: "Department",
		},
		{
			fieldname: "designation",
			label: __("Designation"),
			fieldtype: "Link",
			options: "Designation",
		},
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: ["", "Active", "Inactive", "Suspended", "Left"],
			default: "Active",
		},
		{
			fieldname: "paper_status",
			label: __("Paper Status"),
			fieldtype: "Select",
			options: [
				{ value: "", label: "" },
				{ value: "expired", label: __("Expired") },
				{ value: "due_30", label: __("Due in 30 Days") },
				{ value: "due_60", label: __("Due in 60 Days") },
			],
		},
	],

	formatter(value, row, column, data, default_formatter) {
		const formatted = default_formatter(value, row, column, data);
		if (column.fieldtype === "Link") {
			// Frappe 15 opens Link cells in the same tab. HR keeps the report open.
			return formatted.replace("<a ", '<a target="_blank" rel="noopener" ');
		}

		// A Days Left cell takes the color of the expiry date it counts down to.
		const status_field = column.fieldname.replace(/_days_left$/, "_expiry") + "_status";
		const status =
			data &&
			(data[status_field] ||
				(column.fieldname === "papers" && data.papers_status));
		if (status && status.key !== "valid" && status.key !== "not_recorded") {
			return `<span class="indicator-pill ${frappe.utils.escape_html(
				status.color
			)}">${formatted}</span>`;
		}
		return formatted;
	},
};
