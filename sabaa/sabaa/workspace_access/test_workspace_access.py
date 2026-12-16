# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import json

import frappe
from frappe.desk.desktop import get_workspace_sidebar_items

from sabaa.sabaa.employee_workspace.testing_records import EmployeeWorkspaceTestCase, make_test_user
from sabaa.sabaa.workspace_access import (
	HR_SHORTCUTS,
	HR_WORKSPACE,
	add_hr_shortcuts,
	apply_workspace_roles,
	get_workspace_roles,
)


def sidebar_workspaces():
	return {page["name"] for page in get_workspace_sidebar_items()["pages"]}


class TestWorkspaceAccess(EmployeeWorkspaceTestCase):
	def test_roles_are_set_and_second_run_changes_nothing(self):
		frappe.db.delete("Has Role", {"parenttype": "Workspace", "parent": "HR"})

		apply_workspace_roles()
		modified = frappe.db.get_value("Has Role", {"parenttype": "Workspace", "parent": "HR"}, "creation")
		apply_workspace_roles()

		self.assertEqual(get_workspace_roles("HR"), {"HR Dashboard Access"})
		self.assertEqual(get_workspace_roles("Payroll"), {"Payroll Access"})
		self.assertEqual(
			frappe.db.get_value("Has Role", {"parenttype": "Workspace", "parent": "HR"}, "creation"), modified
		)

	def test_only_users_with_the_role_see_the_workspaces(self):
		apply_workspace_roles()
		hr_manager = make_test_user("hr_manager_only", ["HR Manager"])
		named = make_test_user("hr_dashboard", ["HR Manager", "HR Dashboard Access", "Payroll Access"])

		# The site hides the Payroll workspace for everyone, so only its roles are checked above.
		frappe.set_user(hr_manager)
		frappe.clear_cache(user=hr_manager)
		self.assertFalse({"HR", "HR Dashboard"} & sidebar_workspaces())

		frappe.set_user(named)
		frappe.clear_cache(user=named)
		self.assertEqual({"HR", "HR Dashboard"} - sidebar_workspaces(), set())

	def test_hr_shortcuts_are_added_once(self):
		frappe.db.delete("Workspace Shortcut", {"parenttype": "Workspace", "parent": HR_WORKSPACE})

		add_hr_shortcuts()
		add_hr_shortcuts()

		labels = frappe.get_all(
			"Workspace Shortcut", filters={"parenttype": "Workspace", "parent": HR_WORKSPACE}, pluck="label"
		)
		self.assertEqual(sorted(labels), sorted(shortcut["label"] for shortcut in HR_SHORTCUTS))
		content = json.loads(frappe.db.get_value("Workspace", HR_WORKSPACE, "content"))
		shown = [block["data"]["shortcut_name"] for block in content if block["type"] == "shortcut"]
		self.assertEqual(shown[: len(HR_SHORTCUTS)], [shortcut["label"] for shortcut in HR_SHORTCUTS])
		self.assertEqual(len(shown), len(set(shown)))
