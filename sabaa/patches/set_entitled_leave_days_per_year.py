import frappe

from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import SETTINGS

# HR's leave report counts 15 days for each year of service (read from HR's sample, 2026-12-13).
ENTITLED_LEAVE_DAYS_PER_YEAR = 15


def execute():
	"""A new field on a Single stays empty on the saved record, so set the default once."""
	if frappe.db.get_single_value(SETTINGS, "entitled_leave_days_per_year"):
		return

	frappe.db.set_single_value(SETTINGS, "entitled_leave_days_per_year", ENTITLED_LEAVE_DAYS_PER_YEAR)
