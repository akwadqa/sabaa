// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

frappe.query_reports["Salesperson Warehouse Stock"] = {
	filters: [
		{
			fieldname: "warehouse",
			label: __("Salesperson Warehouse"),
			fieldtype: "MultiSelectList",
			options: "Warehouse",
			get_data: function (txt) {
				return frappe
					.call({
						method: "sabaa.sabaa.report.salesperson_warehouse_stock.salesperson_warehouse_stock.get_salesperson_warehouses",
						args: { txt: txt || "" },
					})
					.then((r) => r.message || []);
			},
		},
		{
			fieldname: "item_group",
			label: __("Item Group"),
			fieldtype: "Link",
			options: "Item Group",
			get_data: function (txt) {
				return frappe.db.get_link_options("Item Group", txt);
			},
			on_change: function () {
				frappe.query_report.set_filter_value("item_code", []);
				frappe.query_report.refresh();
			},
		},
		{
			fieldname: "item_code",
			label: __("Item"),
			fieldtype: "MultiSelectList",
			options: "Item",
			get_data: function (txt) {
				let item_groups = frappe.query_report.get_filter_value("item_group");
				let filters = {};
				if (item_groups && item_groups.length > 0) {
					filters["item_group"] = ["in", item_groups];
				}
				return frappe.db.get_link_options("Item", txt, filters);
			},
		},
		{
			fieldname: "batch_no",
			label: __("Batch ID"),
			fieldtype: "MultiSelectList",
			options: "Batch",
			get_data: function (txt) {
				// the report shows only expired batches, so offer only those
				let filters = { expiry_date: ["<", frappe.datetime.get_today()] };
				let item_codes = frappe.query_report.get_filter_value("item_code");
				if (item_codes && item_codes.length > 0) {
					filters["item"] = ["in", item_codes];
				}
				return frappe.db.get_link_options("Batch", txt, filters);
			},
		},
		{
			fieldname: "batch_expiry",
			label: __("Batch Expiry"),
			fieldtype: "Date Range",
			// "default": [
			//     frappe.datetime.get_today(),
			// 	frappe.datetime.add_months(frappe.datetime.get_today(), +1)
			// ],
		},
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
	],

	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data?.is_expired) {
			return value;
		}

		if (column.fieldname === "batch_expiry") {
			return `<span class="indicator-pill red">${value}</span>`;
		}
		return `<span class="text-danger">${value}</span>`;
	},
};
