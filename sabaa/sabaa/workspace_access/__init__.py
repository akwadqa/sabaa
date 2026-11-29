"""Limits the HR and Payroll workspaces to named roles.

The HR and Payroll workspaces belong to akwad_erpnext_fixes, which other clients use too, and a
migrate of that app syncs them again. So sabaa sets their roles after every migrate.
"""

import frappe

WORKSPACE_ROLES = {
	"HR": ("HR Dashboard Access",),
	"Payroll": ("Payroll Access",),
}
ACCESS_ROLES = ("HR Dashboard Access", "Payroll Access")


def apply_workspace_roles():
	changed = False
	for workspace, roles in WORKSPACE_ROLES.items():
		if frappe.db.exists("Workspace", workspace) and get_workspace_roles(workspace) != set(roles):
			set_workspace_roles(workspace, roles)
			changed = True

	if changed:
		frappe.clear_cache()


def get_workspace_roles(workspace):
	return set(
		frappe.get_all("Has Role", filters={"parenttype": "Workspace", "parent": workspace}, pluck="role")
	)


def set_workspace_roles(workspace, roles):
	# Write the role rows only. Saving the Workspace would export it into the other app in developer mode.
	frappe.db.delete("Has Role", {"parenttype": "Workspace", "parent": workspace})
	for idx, role in enumerate(roles, start=1):
		frappe.get_doc(
			{
				"doctype": "Has Role",
				"parent": workspace,
				"parenttype": "Workspace",
				"parentfield": "roles",
				"role": role,
				"idx": idx,
			}
		).db_insert()
