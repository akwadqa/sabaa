// Show the request's status in the list instead of only "Draft" / "Submitted".
frappe.listview_settings["Employee Request"] = {
	add_fields: ["status", "docstatus"],
	has_indicator_for_draft: 1,
	get_indicator(doc) {
		const colors = {
			Draft: "gray",
			"Pending HR Review": "orange",
			"Pending Accounts Review": "orange",
			"Pending DGM Submission": "orange",
			"Pending GM Approval": "yellow",
			Approved: "green",
			Rejected: "red",
			Paid: "blue",
			Cancelled: "red",
		};
		if (colors[doc.status]) {
			return [__(doc.status), colors[doc.status], "status,=," + doc.status];
		}
	},
};
