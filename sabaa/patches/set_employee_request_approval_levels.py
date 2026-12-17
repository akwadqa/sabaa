import frappe

from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import (
	SETTINGS,
	can_open_requests,
)

DEFAULT_ROLE = "HR Manager"
# Statuses of the first version of the flow (fixed HR, Accounts and General Manager steps).
OLD_PENDING_STATUSES = ("Pending HR Review", "Pending Accounts Review", "Pending GM Approval")


def execute():
	"""Employee Requests follow the renewal approval: start with the same levels, then HR changes them."""
	settings = frappe.get_single(SETTINGS)
	if not settings.request_approval_levels:
		for row in get_default_levels(settings):
			settings.append("request_approval_levels", row)
		settings.save()

	# A request that waited at one of the old steps waits at level 1 of the new levels.
	frappe.db.set_value(
		"Employee Request",
		{"status": ("in", OLD_PENDING_STATUSES), "docstatus": 0},
		{"status": "Pending Approval", "approval_level": 1},
		update_modified=False,
	)


def get_default_levels(settings) -> list[dict]:
	"""The renewal levels whose approver can open Employee Requests; else the HR Manager."""
	levels = [
		{"title": row.title, "approver_role": row.approver_role, "approver_user": row.approver_user}
		for row in settings.approval_levels
		if can_open_requests(row)
	]
	return levels or [{"title": DEFAULT_ROLE, "approver_role": DEFAULT_ROLE}]
