# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

import frappe

from sabaa.sabaa.doctype.employee_request import cash_advance, permissions
from sabaa.sabaa.doctype.employee_request.testing_records import EmployeeRequestTestCase, set_request_levels


class TestEmployeeRequestAccess(EmployeeRequestTestCase):
	def setUp(self):
		super().setUp()
		self.staff = self.make_staff()
		self.user, self.employee = self.make_person("mine")
		self.other_user, self.other_employee = self.make_person("theirs")
		self.mine = self.make_request(self.employee, self.user)
		self.theirs = self.make_request(self.other_employee, self.other_user)

	def get_visible(self, user) -> set[str]:
		frappe.set_user(user)
		try:
			return set(frappe.get_list("Employee Request", pluck="name", limit_page_length=0))
		finally:
			frappe.set_user("Administrator")

	def test_employee_sees_only_own_requests(self):
		visible = self.get_visible(self.user)

		self.assertIn(self.mine, visible)
		self.assertNotIn(self.theirs, visible)

	def test_staff_see_every_request(self):
		for user in (self.staff.hr, self.staff.accounts, self.staff.gm):
			self.assertLessEqual({self.mine, self.theirs}, self.get_visible(user))

	def test_an_approver_removed_from_the_levels_sees_only_own_requests(self):
		set_request_levels(("HR Manager", "HR Manager", None))

		visible = self.get_visible(self.staff.gm)

		self.assertNotIn(self.mine, visible)
		self.assertNotIn(self.theirs, visible)

	def test_user_without_an_employee_record_has_no_access(self):
		# ERPNext removes the Employee role from a user that has no Employee record, so the user has
		# no read permission on the DocType at all. The query condition is the second guard.
		user = "_test_er_noemployee@example.com"
		self.users.append(user)
		frappe.get_doc(
			{
				"doctype": "User",
				"email": user,
				"first_name": "noemployee",
				"send_welcome_email": 0,
				"roles": [{"doctype": "Has Role", "role": "Employee"}],
			}
		).insert()

		self.assertNotIn("Employee", frappe.get_roles(user))
		self.assertRaises(frappe.PermissionError, self.get_visible, user)
		self.assertEqual(permissions.get_permission_query_conditions(user), "1=0")

	def test_employee_cannot_open_another_employees_request(self):
		frappe.set_user(self.user)

		self.assertRaises(
			frappe.PermissionError, frappe.get_doc("Employee Request", self.theirs).check_permission
		)

	def test_single_record_and_list_agree(self):
		for user in (self.user, self.other_user, self.staff.hr):
			visible = self.get_visible(user)
			for request in (self.mine, self.theirs):
				doc = frappe.get_doc("Employee Request", request)
				self.assertEqual(permissions.has_permission(doc, user=user), request in visible)

	def test_permission_hook_returns_a_bool(self):
		doc = frappe.get_doc("Employee Request", self.mine)
		new_doc = frappe.new_doc("Employee Request")

		for user in (self.user, self.other_user, self.staff.hr):
			self.assertIsInstance(permissions.has_permission(doc, user=user), bool)
			self.assertIs(permissions.has_permission(new_doc, user=user), True)

	def test_employee_cannot_create_a_request_for_another_employee(self):
		self.assertRaises(frappe.PermissionError, self.make_request, self.other_employee, self.user)

	def test_staff_create_for_any_employee(self):
		request = self.make_request(self.employee, self.staff.hr)

		self.assertEqual(frappe.db.get_value("Employee Request", request, "name_of_employee"), self.employee)

	def test_last_cash_advance_is_not_shown_for_another_employee(self):
		frappe.set_user(self.user)

		self.assertRaises(frappe.PermissionError, cash_advance.get_last_cash_advance, self.other_employee)

	def test_apply_action_is_refused_without_access(self):
		self.assertRaises(frappe.PermissionError, self.act, self.theirs, self.user, "Send for Approval")
