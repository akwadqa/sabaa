import frappe


def execute():
	"""Turn on the total row of Promotion Usage (Qty and Value).

	Frappe keeps add_total_row from the database when it syncs a standard report, so the JSON alone
	does not change a site where the report exists.
	"""
	if frappe.db.exists("Report", "Promotion Usage"):
		frappe.db.set_value("Report", "Promotion Usage", "add_total_row", 1, update_modified=False)
