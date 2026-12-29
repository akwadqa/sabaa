import frappe

SETTINGS = "Employee Workspace Settings"
OLD_ROLE = "Employee Request Approver"
OLD_STATUS = "Pending Approval"
FIRST_STATUS = "Pending HR Review"


def execute():
	"""The configurable approval levels are replaced by the fixed HR, Accounts, DGM and GM steps."""
	restart_waiting_requests()
	frappe.db.delete("Renewal Approval Level", {"parent": SETTINGS, "parentfield": "request_approval_levels"})
	remove_old_role()


def restart_waiting_requests():
	"""A request that waited at a level starts again at HR, without the old levels' approvals."""
	requests = frappe.get_all(
		"Employee Request", filters={"status": OLD_STATUS, "docstatus": 0}, pluck="name"
	)
	for name in requests:
		frappe.db.delete("Employee Request Approval", {"parent": name, "parenttype": "Employee Request"})
		frappe.db.set_value("Employee Request", name, "status", FIRST_STATUS, update_modified=False)


def remove_old_role():
	if frappe.db.exists("Role", OLD_ROLE):
		frappe.db.delete("Has Role", {"role": OLD_ROLE})
		frappe.delete_doc("Role", OLD_ROLE)
