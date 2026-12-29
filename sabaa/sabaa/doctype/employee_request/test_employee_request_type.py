# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

import frappe

from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVE,
	APPROVED,
	PENDING_HR,
	SEND,
	SUBMIT_TO_GM,
)
from sabaa.sabaa.doctype.employee_request.testing_records import EmployeeRequestTestCase
from sabaa.sabaa.doctype.request_type.request_type import ACTIVE, DISABLED

OLD_TYPE = "_Test Old Request Type"


class TestEmployeeRequestType(EmployeeRequestTestCase):
	def setUp(self):
		super().setUp()
		self.staff = self.make_staff()
		self.user, self.employee = self.make_person("type_worker")
		frappe.get_doc({"doctype": "Request Type", "request_type": OLD_TYPE}).insert()

	def disable(self, request_type):
		frappe.db.set_value("Request Type", request_type, "status", DISABLED)

	def test_new_request_type_is_active(self):
		self.assertEqual(frappe.db.get_value("Request Type", OLD_TYPE, "status"), ACTIVE)

	def test_new_request_with_a_disabled_type_is_refused(self):
		self.disable(OLD_TYPE)

		with self.assertRaisesRegex(frappe.ValidationError, "is disabled"):
			self.make_request(self.employee, self.user, OLD_TYPE)

	def test_draft_cannot_switch_to_a_disabled_type(self):
		request = self.make_request(self.employee, self.user)
		self.disable(OLD_TYPE)
		doc = frappe.get_doc("Employee Request", request)
		doc.request_type = OLD_TYPE

		with self.assertRaisesRegex(frappe.ValidationError, "is disabled"):
			doc.save()

	def test_request_keeps_its_type_after_the_type_is_disabled(self):
		request = self.make_request(self.employee, self.user, OLD_TYPE)
		self.disable(OLD_TYPE)

		self.assertEqual(self.act(request, self.user, SEND), PENDING_HR)
		for approver, action in (
			(self.staff.hr, APPROVE),
			(self.staff.accounts, APPROVE),
			(self.staff.dgm, SUBMIT_TO_GM),
			(self.staff.gm, APPROVE),
		):
			status = self.act(request, approver, action)
		self.assertEqual(status, APPROVED)

	def test_link_field_offers_only_active_types(self):
		field = frappe.get_meta("Employee Request").get_field("request_type")

		self.assertEqual(frappe.parse_json(field.link_filters), [["Request Type", "status", "=", ACTIVE]])
