# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

import frappe
from frappe.client import save as client_save

from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVE,
	APPROVED,
	DRAFT,
	PENDING_ACCOUNTS,
	PENDING_GM,
	PENDING_HR,
	REJECT,
	SEND,
	SEND_TO_GM,
)
from sabaa.sabaa.doctype.employee_request.testing_records import EmployeeRequestTestCase


class TestEmployeeRequestFlow(EmployeeRequestTestCase):
	def setUp(self):
		super().setUp()
		self.staff = self.make_staff()
		self.user, self.employee = self.make_person("worker")
		self.request = self.make_request(self.employee, self.user)

	def get_request(self):
		return frappe.get_doc("Employee Request", self.request)

	def run_to(self, status):
		"""Move the request through the flow until it reaches the status."""
		actors = {
			DRAFT: (self.user, SEND),
			PENDING_HR: (self.staff.hr, APPROVE),
			PENDING_ACCOUNTS: (self.staff.accounts, SEND_TO_GM),
			PENDING_GM: (self.staff.gm, APPROVE),
		}
		while self.get_request().status != status:
			user, action = actors[self.get_request().status]
			self.act(self.request, user, action)

	def test_new_request_is_a_draft_for_the_employee(self):
		doc = self.get_request()

		self.assertEqual(doc.status, DRAFT)
		self.assertEqual(doc.docstatus, 0)
		self.assertTrue(doc.name.startswith("EMP-REQ-"))

	def test_full_flow_ends_submitted_with_each_signature(self):
		self.run_to(APPROVED)

		doc = self.get_request()
		self.assertEqual((doc.status, doc.docstatus), (APPROVED, 1))
		self.assertEqual(doc.sent_by, self.user)
		self.assertEqual(doc.hr_approved_by, self.staff.hr)
		self.assertEqual(doc.accounts_approved_by, self.staff.accounts)
		self.assertEqual(doc.gm_approved_by, self.staff.gm)
		self.assertTrue(doc.gm_approved_on)

	def test_a_supervisor_sends_for_any_employee(self):
		self.assertEqual(self.act(self.request, self.staff.supervisor, SEND), PENDING_HR)

	def test_employee_cannot_send_another_employees_request(self):
		other_user, _employee = self.make_person("other")

		self.assertRaises(frappe.PermissionError, self.act, self.request, other_user, SEND)

	def test_no_step_can_be_skipped_or_done_by_another_party(self):
		self.assertRaises(frappe.PermissionError, self.act, self.request, self.staff.hr, APPROVE)
		self.run_to(PENDING_HR)
		self.assertRaises(frappe.PermissionError, self.act, self.request, self.staff.gm, APPROVE)
		self.assertRaises(frappe.PermissionError, self.act, self.request, self.staff.accounts, APPROVE)
		self.run_to(PENDING_GM)
		self.assertRaises(frappe.PermissionError, self.act, self.request, self.staff.hr, APPROVE)

	def test_accounts_sends_to_the_gm_instead_of_approving(self):
		self.run_to(PENDING_ACCOUNTS)

		self.assertEqual(self.act(self.request, self.staff.accounts, SEND_TO_GM), PENDING_GM)
		self.assertRaises(frappe.PermissionError, self.act, self.request, self.staff.accounts, APPROVE)

	def test_reject_needs_a_reason_and_returns_to_draft(self):
		self.run_to(PENDING_GM)
		self.assertRaises(frappe.ValidationError, self.act, self.request, self.staff.gm, REJECT, " ")

		self.act(self.request, self.staff.gm, REJECT, "Amount is too high")

		doc = self.get_request()
		self.assertEqual((doc.status, doc.docstatus), (DRAFT, 0))
		self.assertEqual(doc.rejection_reason, "Amount is too high")
		self.assertFalse(doc.sent_by or doc.hr_approved_by or doc.accounts_approved_by)

	def test_sending_again_clears_the_rejection(self):
		self.act(self.request, self.user, SEND)
		self.act(self.request, self.staff.hr, REJECT, "Add details")

		self.act(self.request, self.user, SEND)

		self.assertFalse(self.get_request().rejection_reason)

	def test_status_changes_only_through_the_flow(self):
		frappe.set_user(self.user)
		doc = self.get_request()
		doc.status = APPROVED

		self.assertRaises(frappe.PermissionError, doc.save)

	def test_submit_button_path_is_refused(self):
		doc = self.get_request()

		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_plain_save_cannot_sign_a_step(self):
		self.run_to(PENDING_GM)
		frappe.set_user(self.staff.hr)
		values = self.get_request().as_dict()
		values.update({"gm_approved_by": self.staff.hr, "gm_approved_on": "2026-12-17 10:00:00"})

		self.assertRaises(frappe.PermissionError, client_save, values)

		self.assertIsNone(self.get_request().gm_approved_by)

	def test_form_save_with_the_signatures_as_text_still_works(self):
		self.act(self.request, self.user, SEND)
		frappe.set_user(self.staff.hr)
		# As the form sends the document: every date and datetime as text.
		values = frappe.parse_json(frappe.as_json(self.get_request().as_dict()))
		values["hr_comments"] = "Checked."

		client_save(values)

		self.assertEqual(self.get_request().hr_comments, "Checked.")

	def test_employee_cannot_sign_their_own_draft(self):
		frappe.set_user(self.user)
		doc = self.get_request()
		doc.hr_approved_by = self.user

		self.assertRaises(frappe.PermissionError, doc.save)

	def test_plain_save_cannot_change_the_rejection_or_the_payment(self):
		self.act(self.request, self.user, SEND)
		self.act(self.request, self.staff.hr, REJECT, "Add details")
		frappe.set_user(self.staff.hr)
		for field, value in (("rejection_reason", "Something else"), ("payment_entry", "ACC-PAY-0001")):
			doc = self.get_request()
			doc.set(field, value)
			# Only the controller rule is under test, not whether the Payment Entry exists.
			doc.flags.ignore_links = True
			self.assertRaises(frappe.PermissionError, doc.save)

	def test_new_request_cannot_carry_a_payment(self):
		doc = frappe.get_doc(
			{
				"doctype": "Employee Request",
				"request_type": "Letter",
				"name_of_employee": self.employee,
				"request_date": "2026-12-10",
				"request_details": "Please issue the letter.",
				"payment_entry": "ACC-PAY-0001",
			}
		)
		# Only the controller rule is under test, not whether the Payment Entry exists.
		doc.flags.ignore_links = True
		doc.insert()

		self.assertIsNone(frappe.db.get_value("Employee Request", doc.name, "payment_entry"))

	def test_request_fields_lock_after_sending(self):
		self.act(self.request, self.user, SEND)
		frappe.set_user(self.staff.hr)
		doc = self.get_request()
		doc.request_details = "Something else"

		self.assertRaises(frappe.ValidationError, doc.save)

	def test_each_party_writes_its_comment_only_at_its_step(self):
		self.act(self.request, self.user, SEND)

		self.assert_comment_saves(self.staff.hr, "hr_comments")
		self.assert_comment_refused(self.staff.hr, "general_manager_remarks")
		self.assert_comment_refused(self.staff.accounts, "finance_manager_comments")
		self.assert_comment_refused(self.user, "hr_comments")

	def assert_comment_saves(self, user, field):
		frappe.set_user(user)
		doc = self.get_request()
		doc.set(field, "Checked")
		doc.save()
		self.assertEqual(self.get_request().get(field), "Checked")

	def assert_comment_refused(self, user, field):
		frappe.set_user(user)
		doc = self.get_request()
		doc.set(field, "Not mine")
		self.assertRaises(frappe.PermissionError, doc.save)

	def test_comment_saves_when_the_form_sends_the_date_as_text(self):
		self.act(self.request, self.user, SEND)
		frappe.set_user(self.staff.hr)
		doc = self.get_request()
		doc.request_date = "2026-12-10"
		doc.hr_comments = "Checked"

		doc.save()

	def test_allowed_actions_follow_the_step_and_the_role(self):
		doc = self.get_request()
		self.assertEqual(doc.get_allowed_actions(self.user), [SEND])
		self.assertEqual(doc.get_allowed_actions(self.staff.hr), [SEND])

		self.act(self.request, self.user, SEND)
		doc = self.get_request()
		self.assertEqual(doc.get_allowed_actions(self.staff.hr), [APPROVE, REJECT])
		self.assertEqual(doc.get_allowed_actions(self.user), [])

	def test_cancel_marks_the_request_cancelled(self):
		self.run_to(APPROVED)

		self.get_request().cancel()

		self.assertEqual(self.get_request().status, "Cancelled")
