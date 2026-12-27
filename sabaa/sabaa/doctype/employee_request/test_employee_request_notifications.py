# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.utils import formatdate

from sabaa.sabaa.doctype.employee_request import cash_advance
from sabaa.sabaa.doctype.employee_request import employee_request_notifications as notifications
from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVE,
	CASH_ADVANCE,
	PENDING_HR,
	REJECT,
	SEND,
	SUBMIT_TO_GM,
)
from sabaa.sabaa.doctype.employee_request.testing_records import EmployeeRequestTestCase

NOTIFICATIONS = "sabaa.sabaa.doctype.employee_request.employee_request_notifications"


class TestEmployeeRequestNotifications(EmployeeRequestTestCase):
	def setUp(self):
		super().setUp()
		self.staff = self.make_staff()
		self.user, self.employee = self.make_person("asker")
		self.request = self.make_request(self.employee, self.user, CASH_ADVANCE)

	def get_bell(self, user) -> list[frappe._dict]:
		return frappe.get_all(
			"Notification Log",
			filters={"document_type": "Employee Request", "document_name": self.request, "for_user": user},
			fields=["subject", "email_content"],
		)

	def get_mail_recipients(self) -> set[str]:
		queues = frappe.get_all(
			"Email Queue",
			filters={"reference_doctype": "Employee Request", "reference_name": self.request},
			pluck="name",
		)
		return set(
			frappe.get_all("Email Queue Recipient", filters={"parent": ("in", queues)}, pluck="recipient")
		)

	def test_each_step_notifies_the_next_party_by_email_and_system(self):
		self.act(self.request, self.user, SEND)
		self.assertTrue(self.get_bell(self.staff.hr))
		self.assertIn(self.staff.hr, self.get_mail_recipients())
		self.assertFalse(self.get_bell(self.staff.gm))

		self.act(self.request, self.staff.hr, APPROVE)
		self.assertTrue(self.get_bell(self.staff.accounts))

		self.act(self.request, self.staff.accounts, APPROVE)
		self.assertTrue(self.get_bell(self.staff.dgm))
		self.assertFalse(self.get_bell(self.staff.gm))

		self.act(self.request, self.staff.dgm, SUBMIT_TO_GM)
		self.assertTrue(self.get_bell(self.staff.gm))

	def test_approval_tells_accounts_to_pay_and_the_requester_it_is_approved(self):
		for user, action in (
			(self.user, SEND),
			(self.staff.hr, APPROVE),
			(self.staff.accounts, APPROVE),
			(self.staff.dgm, SUBMIT_TO_GM),
			(self.staff.gm, APPROVE),
		):
			self.act(self.request, user, action)

		self.assertTrue(any("Approved" in row.subject for row in self.get_bell(self.user)))
		self.assertTrue(any("Action Required" in row.subject for row in self.get_bell(self.staff.accounts)))

	def test_the_user_who_acted_is_not_notified(self):
		self.act(self.request, self.staff.hr, SEND)

		self.assertFalse(self.get_bell(self.staff.hr))

	def test_message_has_the_request_id_type_date_employee_details_and_link(self):
		doc = frappe.get_doc("Employee Request", self.request)

		subject, body = notifications.build_message(doc, "action", self.staff.hr)

		self.assertIn(self.request, subject)
		for text in (
			self.request,
			"Cash Advance",
			formatdate(doc.request_date),
			doc.employee_name,
			doc.request_details,
		):
			self.assertIn(text, body)
		self.assertIn(f"/app/employee-request/{self.request}", body)

	def test_arabic_user_gets_the_message_in_arabic_only(self):
		frappe.db.set_value("User", self.staff.hr, "language", "ar")
		frappe.db.set_value("User", self.staff.accounts, "language", "en")
		self.act(self.request, self.user, SEND)
		self.act(self.request, self.staff.hr, APPROVE)

		self.assertIn("إجراء مطلوب", self.get_bell(self.staff.hr)[0].subject)
		self.assertIn("Action Required", self.get_bell(self.staff.accounts)[0].subject)
		self.assertIn('dir="rtl"', self.get_bell(self.staff.hr)[0].email_content)

	def test_rejection_notifies_the_requester_side_and_earlier_approvers(self):
		self.act(self.request, self.user, SEND)
		self.act(self.request, self.staff.hr, APPROVE)

		self.act(self.request, self.staff.accounts, REJECT, "Amount too high")

		self.assertIn("Amount too high", self.get_bell(self.user)[-1].email_content)
		self.assertTrue(any("Rejected" in row.subject for row in self.get_bell(self.staff.hr)))
		self.assertFalse(any("Rejected" in row.subject for row in self.get_bell(self.staff.accounts)))

	def test_payment_notifies_the_requester_side(self):
		self.approve()

		cash_advance.update_employee_request_on_payment(
			frappe._dict(
				party_type="Employee", custom_employee_request=self.request, paid_amount=5, name="PE-1"
			)
		)

		self.assertTrue(any("Paid" in row.subject for row in self.get_bell(self.user)))

	def approve(self):
		for user, action in (
			(self.user, SEND),
			(self.staff.hr, APPROVE),
			(self.staff.accounts, APPROVE),
			(self.staff.dgm, SUBMIT_TO_GM),
			(self.staff.gm, APPROVE),
		):
			self.act(self.request, user, action)

	def test_a_notification_failure_does_not_undo_the_action(self):
		with patch(f"{NOTIFICATIONS}.send", side_effect=RuntimeError("mail down")):
			status = self.act(self.request, self.user, SEND)

		self.assertEqual(status, PENDING_HR)
		self.assertTrue(
			frappe.db.exists(
				"Error Log", {"reference_doctype": "Employee Request", "reference_name": self.request}
			)
		)

	def test_a_user_who_lost_the_role_is_not_notified(self):
		frappe.get_doc("User", self.staff.hr).remove_roles("HR Manager")

		self.act(self.request, self.user, SEND)

		self.assertFalse(self.get_bell(self.staff.hr))
