frappe.listview_settings["Sales Promotion"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {
			Draft: "red",
			Active: "blue",
			"Ended - Expired": "gray",
			"Ended - Quantity Reached": "orange",
			Cancelled: "gray",
		};
		return [__(doc.status), colors[doc.status], `status,=,${doc.status}`];
	},
};
