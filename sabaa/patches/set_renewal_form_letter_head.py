import frappe

from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import SETTINGS

# HR asked for the Sabaa letter head on the renewal form (2026-12-13).
LETTER_HEAD = "Sabaa"


def execute():
	"""Fill the renewal form letter head once: Sabaa, or the site's default letter head without it."""
	if frappe.db.get_single_value(SETTINGS, "renewal_form_letter_head"):
		return

	letter_head = (
		LETTER_HEAD
		if frappe.db.exists("Letter Head", LETTER_HEAD)
		else frappe.db.get_value("Letter Head", {"is_default": 1})
	)
	if letter_head:
		frappe.db.set_single_value(SETTINGS, "renewal_form_letter_head", letter_head)
