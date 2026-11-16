frappe.listview_settings["Sales Promotion"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {
			Draft: "gray",
			Active: "blue",
			"Ended - Expired": "orange",
			"Ended - Quantity Reached": "orange",
			Cancelled: "red",
		};
		return [__(doc.status), colors[doc.status], `status,=,${doc.status}`];
	},
};
