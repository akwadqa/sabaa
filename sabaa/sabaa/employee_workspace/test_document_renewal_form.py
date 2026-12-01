"""The Document Renewal Form print format on Employee Reference."""

import frappe

from sabaa.sabaa.employee_workspace.testing_records import (
	EmployeeWorkspaceTestCase,
	make_reference,
	make_test_employee,
)

PRINT_FORMAT = "Document Renewal Form"


class TestDocumentRenewalForm(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.employee = make_test_employee("renewal_form", nationality="Indian")
		self.employee_name = frappe.db.get_value("Employee", self.employee, "employee_name")

	def render(self, reference):
		return frappe.get_print("Employee Reference", reference.name, PRINT_FORMAT, no_letterhead=1)

	def test_pending_qid_renewal_prints_new_period(self):
		make_reference(self.employee, "QID", "2026-11-03", reference_no="27835649466")
		pending = make_reference(
			self.employee,
			"QID",
			"2027-11-03",
			status="Pending Approval",
			is_current=0,
			reference_no="27835649466",
			issue_date="2026-11-03",
		)

		html = self.render(pending)

		self.assertIn("Request for Renewal Qatar ID card", html)
		self.assertIn("renew my Qid:27835649466", html)
		self.assertIn("03-Nov-2026", html)
		self.assertIn("03-Nov-2027", html)
		self.assertIn(self.employee_name, html)
		self.assertIn("Indian", html)
		self.assertIn(self.employee, html)

	def test_approved_passport_prints_the_current_qid(self):
		make_reference(self.employee, "QID", "2027-01-01", reference_no="28800000001")
		passport = make_reference(self.employee, "Passport", "2030-05-01", reference_no="P1234567")

		html = self.render(passport)

		self.assertIn("Request for Renewal Passport", html)
		self.assertIn("renew my Passport:P1234567", html)
		self.assertIn("28800000001", html)
		self.assertIn("01-May-2030", html)
