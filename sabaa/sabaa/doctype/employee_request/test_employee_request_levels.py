# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

import frappe

from sabaa.patches import set_employee_request_approval_levels as levels_patch
from sabaa.sabaa.doctype.employee_request.testing_records import EmployeeRequestTestCase, set_request_levels
from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import (
	SETTINGS,
	InvalidApprovalLevelError,
)


class TestRequestApprovalLevels(EmployeeRequestTestCase):
	def test_level_needs_a_role_or_a_user_not_both(self):
		user, _employee = self.make_person("both")

		self.assertRaises(InvalidApprovalLevelError, set_request_levels, ("GM", "HR Manager", user))
		self.assertRaises(InvalidApprovalLevelError, set_request_levels, ("GM", None, None))

	def test_approver_must_be_able_to_open_requests(self):
		self.assertRaises(InvalidApprovalLevelError, set_request_levels, ("Website", "Website Manager", None))

	def test_patch_starts_with_the_renewal_levels(self):
		settings = frappe.get_single(SETTINGS)
		settings.request_approval_levels = []
		settings.save()

		levels_patch.execute()

		settings = frappe.get_single(SETTINGS)
		renewal = [(row.title, row.approver_role, row.approver_user) for row in settings.approval_levels]
		request = [
			(row.title, row.approver_role, row.approver_user) for row in settings.request_approval_levels
		]
		self.assertEqual(request, renewal)

	def test_patch_moves_old_pending_requests_to_level_one(self):
		user, employee = self.make_person("old")
		request = self.make_request(employee, user)
		frappe.db.set_value("Employee Request", request, "status", "Pending Accounts Review")

		levels_patch.execute()

		values = frappe.db.get_value("Employee Request", request, ["status", "approval_level"], as_dict=True)
		self.assertEqual(values, {"status": "Pending Approval", "approval_level": 1})
