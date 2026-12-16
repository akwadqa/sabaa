// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

// The same thresholds as sabaa/sabaa/company_documents/expiry_status.py (design decision 4).
const DUE_SOON_DAYS = 30;
const DUE_LATER_DAYS = 60;

frappe.listview_settings["Company Legal Document"] = {
	add_fields: ["status", "expiry_date"],
	filters: [["status", "=", "Current"]],

	get_indicator(doc) {
		if (doc.status !== "Current") {
			return [__(doc.status), "gray", `status,=,${doc.status}`];
		}
		const [label, color] = get_expiry_status(doc.expiry_date);
		return [__(label), color, "status,=,Current"];
	},
};

function get_expiry_status(expiry_date) {
	const days_left = frappe.datetime.get_day_diff(expiry_date, frappe.datetime.get_today());
	if (days_left < 0) return ["Expired", "red"];
	if (days_left <= DUE_SOON_DAYS) return ["Due in 30 Days", "orange"];
	if (days_left <= DUE_LATER_DAYS) return ["Due in 60 Days", "yellow"];
	return ["Valid", "green"];
}
