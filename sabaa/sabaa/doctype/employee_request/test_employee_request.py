# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

import frappe
from frappe.client import save as client_save

from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVE,
	APPROVED,
	DRAFT,
	PENDING,
	REJECT,
	REJECTED,
	SEND,
)
from sabaa.sabaa.doctype.employee_request.employee_request import NoApprovalLevelsError
from sabaa.sabaa.doctype.employee_request.testing_records import (
	ACCOUNTS_TITLE,
	GM_TITLE,
	HR_TITLE,
	EmployeeRequestTestCase,
	set_request_levels,
)


class TestEmployeeRequestFlow(EmployeeRequestTestCase):
	def setUp(self):
		super().setUp()
		self.staff = self.make_staff()
		self.user, self.employee = self.make_person("worker")
		self.request = self.make_request(self.employee, self.user)

	def get_request(self):
		return frappe.get_doc("Employee Request", self.request)

	def approve_as(self, user, comment=None):
		frappe.set_user(user)
		try:
			return frappe.get_doc("Employee Request", self.request).apply_action(APPROVE, comment=comment)
		finally:
			frappe.set_user("Administrator")

	def run_to_level(self, level):
		"""Send the request, then approve it until it waits at the level."""
		self.act(self.request, self.user, SEND)
		approvers = (self.staff.hr, self.staff.accounts, self.staff.gm)
		for user in approvers[: level - 1]:
			self.approve_as(user)

	def test_new_request_is_a_draft_for_the_employee(self):
		doc = self.get_request()

		self.assertEqual((doc.status, doc.docstatus), (DRAFT, 0))
		self.assertTrue(doc.name.startswith("EMP-REQ-"))

	def test_send_waits_at_the_first_level(self):
		self.assertEqual(self.act(self.request, self.user, SEND), PENDING)

		doc = self.get_request()
		self.assertEqual((doc.approval_level, doc.sent_by), (1, self.user))
		self.assertEqual(doc.current_level.title, HR_TITLE)

	def test_request_passes_each_level_in_order_and_ends_submitted(self):
		self.run_to_level(1)

		self.approve_as(self.staff.hr, "Checked")
		self.assertEqual((self.get_request().status, self.get_request().approval_level), (PENDING, 2))
		self.approve_as(self.staff.accounts)
		self.assertEqual(self.get_request().approval_level, 3)
		self.approve_as(self.staff.gm)

		doc = self.get_request()
		self.assertEqual((doc.status, doc.docstatus), (APPROVED, 1))
		self.assertEqual(
			[(row.level, row.title, row.approved_by) for row in doc.approvals],
			[
				(1, HR_TITLE, self.staff.hr),
				(2, ACCOUNTS_TITLE, self.staff.accounts),
				(3, GM_TITLE, self.staff.gm),
			],
		)
		self.assertEqual(doc.approvals[0].comment, "Checked")

	def test_only_the_waiting_level_can_approve(self):
		self.assertRaises(frappe.PermissionError, self.act, self.request, self.staff.hr, APPROVE)
		self.run_to_level(1)
		self.assertRaises(frappe.PermissionError, self.approve_as, self.staff.gm)
		self.assertRaises(frappe.PermissionError, self.approve_as, self.staff.accounts)
		self.approve_as(self.staff.hr)
		self.assertRaises(frappe.PermissionError, self.approve_as, self.staff.hr)

	def test_a_user_level_approves_with_read_permission_only(self):
		self.run_to_level(3)
		self.assertTrue(
			frappe.has_permission("Employee Request", "read", doc=self.request, user=self.staff.gm)
		)
		self.assertFalse(
			frappe.has_permission("Employee Request", "write", doc=self.request, user=self.staff.gm)
		)

		self.approve_as(self.staff.gm)

		self.assertEqual(self.get_request().status, APPROVED)

	def test_one_level_approves_at_once(self):
		set_request_levels((HR_TITLE, "HR Manager", None))
		self.run_to_level(1)

		self.approve_as(self.staff.hr)

		self.assertEqual(self.get_request().status, APPROVED)

	def test_reject_needs_a_reason_and_ends_the_request(self):
		self.run_to_level(2)
		self.assertRaises(frappe.ValidationError, self.act, self.request, self.staff.accounts, REJECT, " ")

		self.act(self.request, self.staff.accounts, REJECT, "Amount is too high")

		doc = self.get_request()
		self.assertEqual((doc.status, doc.docstatus), (REJECTED, 0))
		self.assertEqual(doc.rejection_reason, "Amount is too high")
		self.assertEqual(doc.get_allowed_actions(self.user), [])

	def test_employee_cannot_send_another_employees_request(self):
		other_user, _employee = self.make_person("other")

		self.assertRaises(frappe.PermissionError, self.act, self.request, other_user, SEND)

	def test_hr_sends_for_any_employee(self):
		self.assertEqual(self.act(self.request, self.staff.hr, SEND), PENDING)

	def test_send_without_levels_fails_clearly(self):
		settings = frappe.get_single("Employee Workspace Settings")
		settings.request_approval_levels = []
		settings.save()

		self.assertRaises(NoApprovalLevelsError, self.act, self.request, self.user, SEND)

	def test_status_changes_only_through_the_flow(self):
		frappe.set_user(self.user)
		doc = self.get_request()
		doc.status = APPROVED

		self.assertRaises(frappe.PermissionError, doc.save)

	def test_submit_button_path_is_refused(self):
		doc = self.get_request()

		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_plain_save_cannot_add_an_approval(self):
		self.run_to_level(1)
		frappe.set_user(self.staff.hr)
		values = self.get_request().as_dict()
		values["approvals"] = [{"level": 1, "title": HR_TITLE, "approved_by": self.staff.hr}]

		self.assertRaises(frappe.PermissionError, client_save, values)

		self.assertEqual(self.get_request().approvals, [])

	def test_plain_save_cannot_change_the_flow_fields(self):
		self.run_to_level(2)
		frappe.set_user(self.staff.hr)
		changes = (
			("approval_level", 3),
			("sent_by", self.staff.hr),
			("rejection_reason", "Something"),
			("payment_entry", "ACC-PAY-0001"),
		)
		for field, value in changes:
			doc = self.get_request()
			doc.set(field, value)
			# Only the controller rule is under test, not whether the Payment Entry exists.
			doc.flags.ignore_links = True
			self.assertRaises(frappe.PermissionError, doc.save)

	def test_form_save_with_the_approvals_as_text_still_works(self):
		self.run_to_level(2)
		frappe.set_user(self.staff.hr)
		# As the form sends the document: every date and datetime as text.
		values = frappe.parse_json(frappe.as_json(self.get_request().as_dict()))

		client_save(values)

	def test_new_request_cannot_carry_an_approval(self):
		doc = frappe.get_doc(
			{
				"doctype": "Employee Request",
				"request_type": "Letter",
				"name_of_employee": self.employee,
				"request_date": "2026-12-10",
				"request_details": "Please issue the letter.",
				"payment_entry": "ACC-PAY-0001",
				"approval_level": 3,
				"approvals": [{"level": 1, "title": HR_TITLE, "approved_by": self.staff.hr}],
			}
		)
		# Only the controller rule is under test, not whether the Payment Entry exists.
		doc.flags.ignore_links = True
		doc.insert()

		saved = frappe.get_doc("Employee Request", doc.name)
		self.assertEqual((saved.payment_entry, saved.approval_level, saved.approvals), (None, 0, []))

	def test_request_fields_lock_after_sending(self):
		self.act(self.request, self.user, SEND)
		frappe.set_user(self.staff.hr)
		doc = self.get_request()
		doc.request_details = "Something else"

		self.assertRaises(frappe.ValidationError, doc.save)

	def test_allowed_actions_follow_the_status_and_the_level(self):
		doc = self.get_request()
		self.assertEqual(doc.get_allowed_actions(self.user), [SEND])
		self.assertEqual(doc.get_allowed_actions(self.staff.hr), [SEND])
		self.assertEqual(doc.get_allowed_actions(self.staff.gm), [])

		self.act(self.request, self.user, SEND)
		doc = self.get_request()
		self.assertEqual(doc.get_allowed_actions(self.staff.hr), [APPROVE, REJECT])
		self.assertEqual(doc.get_allowed_actions(self.staff.gm), [])
		self.assertEqual(doc.get_allowed_actions(self.user), [])

	def test_cancel_marks_the_request_cancelled(self):
		self.run_to_level(3)
		self.approve_as(self.staff.gm)

		doc = self.get_request()
		doc.cancel()

		self.assertEqual(self.get_request().status, "Cancelled")
