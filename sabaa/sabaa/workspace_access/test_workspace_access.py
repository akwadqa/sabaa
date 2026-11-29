# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import frappe
from frappe.desk.desktop import get_workspace_sidebar_items

from sabaa.sabaa.employee_workspace.testing_records import EmployeeWorkspaceTestCase, make_test_user
from sabaa.sabaa.workspace_access import apply_workspace_roles, get_workspace_roles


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
