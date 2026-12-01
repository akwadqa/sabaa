import frappe

from sabaa.sabaa.workspace_access import ACCESS_ROLES


def execute():
	for role in ACCESS_ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert()
