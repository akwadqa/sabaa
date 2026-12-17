import frappe

from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import (
	REQUEST_APPROVER_ROLE,
)


def execute():
	# Before the model sync: the Employee Request permissions name this role.
	if not frappe.db.exists("Role", REQUEST_APPROVER_ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": REQUEST_APPROVER_ROLE, "desk_access": 1}).insert()
