# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import frappe

from sabaa.sabaa.employee_workspace.testing_records import EmployeeWorkspaceTestCase, make_test_user
from sabaa.sabaa.payroll_access import PAYROLL_ROLE, limit_doctype, limit_payroll_records


def can_read(doctype, user):
	frappe.clear_cache(doctype=doctype)
	return frappe.has_permission(doctype, "read", user=user)


def rules(doctype):
	return frappe.get_all(
		"Custom DocPerm",
		filters={"parent": doctype},
		fields=["role", "permlevel", "read", "write", "submit"],
		order_by="role, permlevel",
	)


class TestPayrollAccess(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		limit_payroll_records()

	def test_hr_roles_lose_payroll_records(self):
		hr_user = make_test_user("payroll_hr", ["HR User", "HR Manager"])
		payroll_user = make_test_user("payroll_access", [PAYROLL_ROLE])

		for doctype in ("Salary Slip", "Salary Structure", "Payroll Entry", "Additional Salary"):
			self.assertFalse(can_read(doctype, hr_user), doctype)
			self.assertTrue(can_read(doctype, payroll_user), doctype)

	def test_employee_keeps_own_salary_slip_rule(self):
		employee_rules = [rule for rule in rules("Salary Slip") if rule.role == "Employee"]
		self.assertTrue(employee_rules)
		self.assertTrue(all(rule.read and not rule.write for rule in employee_rules))

	def test_payroll_settings_stay_with_system_manager(self):
		roles = {rule.role for rule in frappe.get_all("DocPerm", {"parent": "Payroll Settings"}, ["role"])}
		roles |= {rule.role for rule in rules("Payroll Settings")}
		self.assertIn("System Manager", roles)
		self.assertNotIn(PAYROLL_ROLE, roles)

	def test_moves_a_new_hr_rule_with_its_rights(self):
		frappe.get_doc(
			{
				"doctype": "Custom DocPerm",
				"parent": "Salary Slip",
				"parenttype": "DocType",
				"parentfield": "permissions",
				"role": "HR User",
				"permlevel": 0,
				"read": 1,
				"write": 1,
				"submit": 1,
			}
		).insert()

		limit_doctype("Salary Slip")

		roles = {rule.role for rule in rules("Salary Slip")}
		self.assertNotIn("HR User", roles)
		payroll_rule = next(r for r in rules("Salary Slip") if r.role == PAYROLL_ROLE and r.permlevel == 0)
		self.assertEqual((payroll_rule.read, payroll_rule.write, payroll_rule.submit), (1, 1, 1))

	def test_second_run_changes_nothing(self):
		before = {doctype: rules(doctype) for doctype in ("Salary Slip", "Salary Component")}
		limit_payroll_records()
		after = {doctype: rules(doctype) for doctype in ("Salary Slip", "Salary Component")}
		self.assertEqual(before, after)
