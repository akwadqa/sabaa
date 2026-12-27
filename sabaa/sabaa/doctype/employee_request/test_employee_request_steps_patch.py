# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

import frappe

from sabaa.patches import move_employee_requests_to_fixed_steps as steps_patch
from sabaa.sabaa.doctype.employee_request.approval_flow import PENDING_HR
from sabaa.sabaa.doctype.employee_request.testing_records import EmployeeRequestTestCase


class TestMoveToFixedSteps(EmployeeRequestTestCase):
	def test_waiting_request_starts_again_at_hr(self):
		user, employee = self.make_person("old")
		request = self.make_request(employee, user)
		frappe.db.set_value("Employee Request", request, "status", steps_patch.OLD_STATUS)
		frappe.get_doc(
			{
				"doctype": "Employee Request Approval",
				"parent": request,
				"parenttype": "Employee Request",
				"parentfield": "approvals",
				"title": "Deputy Manager",
			}
		).db_insert()

		steps_patch.execute()

		doc = frappe.get_doc("Employee Request", request)
		self.assertEqual((doc.status, doc.approvals), (PENDING_HR, []))
