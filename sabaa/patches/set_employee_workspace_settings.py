import frappe

from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import SETTINGS

DEFAULT_ROLE = "HR Manager"


def execute():
	"""Fill the settings with the rules that were fixed in code: the HR Manager approves and gets the reminders."""
	settings = frappe.get_single(SETTINGS)
	if not settings.approval_levels:
		settings.append("approval_levels", {"title": DEFAULT_ROLE, "approver_role": DEFAULT_ROLE})
	if not settings.reminder_recipients:
		settings.append("reminder_recipients", {"role": DEFAULT_ROLE})
	settings.save()

	frappe.db.set_value(
		"Employee Reference",
		{"status": "Pending Approval", "approval_level": ("in", (0, None))},
		"approval_level",
		1,
		update_modified=False,
	)
