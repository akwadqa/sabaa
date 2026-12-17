# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVE,
	CASH_ADVANCE,
	REJECT,
	SEND,
)

MESSAGES = (
	"You cannot {0} this request at status {1}.",
	"Please enter the reason for the rejection.",
	"Rejected at {0}: {1}",
	"You can only create requests for yourself.",
	"Use the action buttons to change the status.",
	"{0} cannot be changed after the request is sent for approval.",
	"You can't change {0} at this step.",
	"{0} changes only through the action buttons.",
	"The request is submitted by the last level's approval.",
	"Set the Employee Request approval levels in Employee Workspace Settings first.",
	"Waiting for {0}.",
	"Approve Request",
	"Comment",
	"Cancel Payment Entry {0} first.",
	"Employee Request {0} must be Approved before it is paid. Its status is {1}.",
	"Cash Advance against {0}",
	"Reject Request",
	"Request Type {0} is disabled. Choose an active request type.",
)


class TestEmployeeRequestTranslations(FrappeTestCase):
	def get_untranslated(self, texts) -> list[str]:
		return sorted(text for text in texts if frappe._(text, lang="ar") == text)

	def test_labels_statuses_and_actions_have_arabic(self):
		meta = frappe.get_meta("Employee Request")
		texts = {field.label for field in meta.fields if field.label}
		texts |= set(meta.get_field("status").options.split("\n"))
		texts |= {
			SEND,
			APPROVE,
			REJECT,
			CASH_ADVANCE,
		}
		texts |= {field.label for field in frappe.get_meta("Employee Request Approval").fields if field.label}
		texts |= {"Employee Request", "Request Type"}

		self.assertEqual(self.get_untranslated(texts), [])

	def test_messages_have_arabic(self):
		self.assertEqual(self.get_untranslated(MESSAGES), [])
