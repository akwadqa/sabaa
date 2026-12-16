// Show the request's step in the list instead of only "Draft" / "Submitted".
frappe.listview_settings["Employee Request"] = {
	add_fields: ["status", "docstatus", "rejection_reason"],
	has_indicator_for_draft: 1,
	get_indicator(doc) {
		if (doc.status === "Draft" && doc.rejection_reason) {
			return [__("Rejected"), "red", "status,=,Draft"];
		}

		const colors = {
			Draft: "gray",
			"Pending HR Review": "orange",
			"Pending Accounts Review": "orange",
			"Pending GM Approval": "orange",
			Approved: "green",
			Paid: "blue",
			Cancelled: "red",
		};
		if (colors[doc.status]) {
			return [__(doc.status), colors[doc.status], "status,=," + doc.status];
		}
	},
};
