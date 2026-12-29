"""Limits the HR and Payroll workspaces to named roles, and adds the Employee Workspace and Employee Request
shortcuts to HR.

The HR and Payroll workspaces belong to akwad_erpnext_fixes, which other clients use too, and a
migrate of that app syncs them again. So sabaa sets their roles and shortcuts after every migrate.
"""

import json

import frappe

WORKSPACE_ROLES = {
	"HR": ("HR Dashboard Access",),
	"Payroll": ("Payroll Access",),
}
ACCESS_ROLES = ("HR Dashboard Access", "Payroll Access")
HR_WORKSPACE = "HR"
# Shown first on the HR workspace (2026-12-13; Employee Request added 2026-12-16).
HR_SHORTCUTS = (
	{"label": "Employee Request", "type": "DocType", "link_to": "Employee Request", "color": "Blue"},
	{"label": "Employee Workspace", "type": "Page", "link_to": "employee-workspace", "color": "Blue"},
	{
		"label": "Employee Workspace Settings",
		"type": "DocType",
		"link_to": "Employee Workspace Settings",
		"color": "Grey",
	},
)
SHORTCUT_COLUMNS = 3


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


def add_hr_shortcuts():
	"""Add the Employee Workspace shortcuts to the top of the HR workspace, when they are missing."""
	if not frappe.db.exists("Workspace", HR_WORKSPACE):
		return

	existing = frappe.get_all(
		"Workspace Shortcut", filters={"parenttype": "Workspace", "parent": HR_WORKSPACE}, pluck="label"
	)
	missing = [shortcut for shortcut in HR_SHORTCUTS if shortcut["label"] not in existing]
	if not missing:
		return

	# Write the rows and the content only. Saving the Workspace would export it into the other app in
	# developer mode.
	insert_shortcut_rows(missing, first_idx=len(existing) + 1)
	prepend_shortcut_blocks()
	frappe.clear_cache()


def insert_shortcut_rows(shortcuts, first_idx):
	for idx, shortcut in enumerate(shortcuts, start=first_idx):
		frappe.get_doc(
			{
				"doctype": "Workspace Shortcut",
				"parent": HR_WORKSPACE,
				"parenttype": "Workspace",
				"parentfield": "shortcuts",
				"idx": idx,
				**shortcut,
			}
		).db_insert()


def prepend_shortcut_blocks():
	content = json.loads(frappe.db.get_value("Workspace", HR_WORKSPACE, "content") or "[]")
	shown = {block["data"].get("shortcut_name") for block in content if block.get("type") == "shortcut"}
	blocks = [
		shortcut_block(shortcut["label"]) for shortcut in HR_SHORTCUTS if shortcut["label"] not in shown
	]
	frappe.db.set_value(
		"Workspace", HR_WORKSPACE, "content", json.dumps(blocks + content), update_modified=False
	)


def shortcut_block(label):
	return {
		"id": frappe.scrub(label)[:10] + frappe.generate_hash(length=4),
		"type": "shortcut",
		"data": {"shortcut_name": label, "col": SHORTCUT_COLUMNS},
	}
