# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import frappe
from frappe.client import save as client_save

from sabaa.patches.set_employee_reference_status import execute as set_status_patch
from sabaa.sabaa.doctype.employee_reference.employee_reference import (
	DuplicatePendingRenewalError,
	InvalidReferenceTransitionError,
	RenewalApprovalPermissionError,
)
from sabaa.sabaa.employee_workspace.testing_records import (
	EmployeeWorkspaceTestCase,
	make_reference,
	make_test_employee,
	make_test_user,
)


class TestEmployeeReferenceApproval(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.employee = make_test_employee("ref")
		self.current = make_reference(self.employee, "QID", "2026-12-10")

	def make_pending_renewal(self):
		renewal = frappe.get_doc("Employee Reference", self.current.make_renewal())
		renewal.expiry_date = "2028-12-10"
		renewal.submit_for_approval()
		return renewal

	def test_renewal_starts_as_draft_and_keeps_old_copy_current(self):
		renewal = frappe.get_doc("Employee Reference", self.current.make_renewal())

		self.assertEqual(renewal.status, "Draft")
		self.assertEqual(renewal.old_document_no, self.current.reference_no)
		self.assertEqual(frappe.db.get_value("Employee Reference", self.current.name, "is_current"), 1)

	def test_approve_makes_new_copy_current(self):
		renewal = self.make_pending_renewal()

		renewal.approve()

		self.assertEqual(renewal.status, "Approved")
		self.assertEqual(renewal.is_current, 1)
		self.assertEqual(renewal.approved_by, "Administrator")
		self.assertEqual(frappe.db.get_value("Employee Reference", self.current.name, "is_current"), 0)

	def test_reject_keeps_current_copy(self):
		renewal = self.make_pending_renewal()

		renewal.reject("Wrong expiry date")

		self.assertEqual(renewal.status, "Rejected")
		self.assertEqual(renewal.is_current, 0)
		self.assertEqual(frappe.db.get_value("Employee Reference", self.current.name, "is_current"), 1)

	def test_reject_needs_a_reason(self):
		renewal = self.make_pending_renewal()
		self.assertRaises(frappe.ValidationError, renewal.reject, " ")

	def test_second_pending_renewal_is_refused(self):
		self.make_pending_renewal()
		second = frappe.get_doc("Employee Reference", self.current.make_renewal())

		self.assertRaises(DuplicatePendingRenewalError, second.submit_for_approval)

	def test_approved_copy_cannot_go_back_to_draft(self):
		self.current.status = "Draft"
		self.assertRaises(InvalidReferenceTransitionError, self.current.save)

	def test_draft_cannot_be_approved_directly(self):
		renewal = frappe.get_doc("Employee Reference", self.current.make_renewal())
		self.assertRaises(frappe.ValidationError, renewal.approve)

	def test_new_copy_cannot_start_current(self):
		reference = frappe.get_doc(
			{
				"doctype": "Employee Reference",
				"employee": self.employee,
				"document": "Passport",
				"is_current": 1,
			}
		)
		self.assertRaises(InvalidReferenceTransitionError, reference.insert)

	def test_hr_user_cannot_approve(self):
		renewal = self.make_pending_renewal()
		frappe.set_user(make_test_user("hr_user", ["HR User"]))

		self.assertRaises(RenewalApprovalPermissionError, renewal.approve)

	def test_hr_user_can_submit_renewal(self):
		frappe.set_user(make_test_user("hr_user", ["HR User"]))
		renewal = frappe.get_doc("Employee Reference", self.current.make_renewal())

		renewal.submit_for_approval()

		self.assertEqual(renewal.status, "Pending Approval")

	def test_plain_save_cannot_approve(self):
		renewal = self.make_pending_renewal()
		frappe.set_user(make_test_user("hr_user", ["HR User"]))
		values = frappe.get_doc("Employee Reference", renewal.name).as_dict()
		values.update({"status": "Approved", "is_current": 1})

		self.assertRaises(RenewalApprovalPermissionError, client_save, values)

		self.assertEqual(
			frappe.db.get_value("Employee Reference", renewal.name, "status"), "Pending Approval"
		)
		self.assertEqual(frappe.db.get_value("Employee Reference", self.current.name, "is_current"), 1)

	def test_plain_save_cannot_reject(self):
		renewal = self.make_pending_renewal()
		renewal.status = "Rejected"

		self.assertRaises(RenewalApprovalPermissionError, renewal.save)

	def test_plain_save_cannot_change_approval_fields(self):
		renewal = self.make_pending_renewal()
		frappe.set_user(make_test_user("hr_user", ["HR User"]))
		changes = (
			(self.current.name, "is_current", 0),
			(self.current.name, "approved_by", "Guest"),
			(renewal.name, "approval_level", 3),
			(renewal.name, "previous_reference", None),
		)
		for name, field, value in changes:
			reference = frappe.get_doc("Employee Reference", name)
			reference.set(field, value)
			self.assertRaises(RenewalApprovalPermissionError, reference.save)

	def test_new_copy_cannot_carry_an_approval(self):
		reference = frappe.get_doc(
			{
				"doctype": "Employee Reference",
				"employee": self.employee,
				"document": "Passport",
				"approved_by": "Guest",
				"approval_level": 3,
			}
		).insert()

		saved = frappe.db.get_value(
			"Employee Reference", reference.name, ["approved_by", "approval_level"], as_dict=True
		)
		self.assertEqual(saved, {"approved_by": None, "approval_level": 0})


class TestSetEmployeeReferenceStatusPatch(EmployeeWorkspaceTestCase):
	def test_patch_approves_old_copies_and_renames_health_insurance(self):
		employee = make_test_employee("patch")
		reference = make_reference(employee, "Passport", "2027-01-01", status="Draft")
		frappe.db.set_value("Employee Reference", reference.name, "document", "Health Insurance")

		set_status_patch()

		values = frappe.db.get_value(
			"Employee Reference", reference.name, ["status", "document"], as_dict=True
		)
		self.assertEqual(values, {"status": "Approved", "document": "Insurance"})
