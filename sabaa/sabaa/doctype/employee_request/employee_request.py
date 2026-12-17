# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, now_datetime

from sabaa.sabaa.doctype.employee_request import approval_flow
from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVED,
	CANCELLED,
	COMMENT_FIELDS,
	DRAFT,
	FLOW_FIELDS,
	REJECT,
	REQUEST_FIELDS,
	SEND,
	SIGNATURE_FIELDS,
	STEPS,
)
from sabaa.sabaa.doctype.employee_request.cash_advance import get_last_cash_advance_amount
from sabaa.sabaa.doctype.employee_request.employee_request_notifications import notify_action
from sabaa.sabaa.doctype.employee_request.permissions import get_user_employees, is_staff


class EmployeeRequest(Document):
	def onload(self):
		self.set_onload("allowed_actions", self.get_allowed_actions())
		self.set_onload("editable_comment_fields", self.get_editable_comment_fields())

	# Flow

	def get_allowed_actions(self, user=None) -> list[str]:
		if self.docstatus != 0 or self.is_new():
			return []
		user = user or frappe.session.user
		is_own_request = self.name_of_employee in get_user_employees(user)
		return approval_flow.get_allowed_actions(user, self.status, is_own_request)

	def get_editable_comment_fields(self, user=None, status=None) -> list[str]:
		if self.docstatus != 0:
			return []
		return approval_flow.get_editable_comment_fields(
			user or frappe.session.user, status or self.status or DRAFT
		)

	@frappe.whitelist(methods=["POST"])
	def apply_action(self, action: str, reason: str | None = None):
		self.check_action_allowed(action)
		step_status = self.status
		signers_before = self.get_signers()

		if action == REJECT:
			self.send_back(reason)
		else:
			self.move_to_next_step(step_status, is_send=action == SEND)

		self.save_or_submit()
		self.add_comment("Info", self.get_action_message(action, step_status))
		notify_action(self, action, step_status, signers_before)
		return self.status

	def check_action_allowed(self, action):
		if action not in self.get_allowed_actions():
			frappe.throw(
				_("You cannot {0} this request at status {1}.").format(_(action), _(self.status)),
				frappe.PermissionError,
			)

	def get_signers(self) -> list[str]:
		return [self.get(by_field) for by_field, _on_field in SIGNATURE_FIELDS.values() if self.get(by_field)]

	def send_back(self, reason):
		if not (reason or "").strip():
			frappe.throw(_("Please enter the reason for the rejection."))
		self.status = DRAFT
		self.rejection_reason = reason.strip()
		self.clear_signatures()

	def move_to_next_step(self, step_status, is_send):
		by_field, on_field = SIGNATURE_FIELDS[step_status]
		self.set(by_field, frappe.session.user)
		self.set(on_field, now_datetime())
		self.status = STEPS[step_status]["next"]
		if is_send:
			self.rejection_reason = None

	def save_or_submit(self):
		self.flags.from_action = True
		# check_action_allowed has already checked the user's role at this step. The General Manager and
		# a supervisor may have no write permission on the DocType, so the permission check is skipped.
		self.flags.ignore_permissions = True
		if self.status == APPROVED:
			self.submit()
		else:
			self.save()

	def get_action_message(self, action, step_status) -> str:
		if action == REJECT:
			return _("Rejected at {0}: {1}").format(_(step_status), self.rejection_reason)
		return _("{0}: {1}").format(_(action), _(self.status))

	def clear_signatures(self):
		for by_field, on_field in SIGNATURE_FIELDS.values():
			self.set(by_field, None)
			self.set(on_field, None)

	# Validation

	def before_validate(self):
		if self.is_new():
			self.status = DRAFT
			self.rejection_reason = None
			self.payment_entry = None
			self.clear_signatures()

	def validate(self):
		before = self.get_doc_before_save()
		self.validate_own_employee()
		self.validate_status_change(before)
		self.validate_flow_fields(before)
		self.validate_request_fields(before)
		self.validate_comment_fields(before)
		self.set_last_cash_advance()

	def validate_own_employee(self):
		if not is_staff() and self.name_of_employee not in get_user_employees():
			frappe.throw(_("You can only create requests for yourself."), frappe.PermissionError)

	def validate_status_change(self, before):
		# The status moves only through apply_action. Paid and Cancelled are set with db_set.
		if before and before.status != self.status and not self.flags.from_action:
			frappe.throw(_("Use the action buttons to change the status."), frappe.PermissionError)

	def validate_flow_fields(self, before):
		if not before or self.flags.from_action:
			return
		for field in FLOW_FIELDS:
			# As text: the form sends a datetime as a string, the saved value is a datetime.
			if cstr(before.get(field)) != cstr(self.get(field)):
				frappe.throw(
					_("{0} changes only through the action buttons.").format(_(self.meta.get_label(field))),
					frappe.PermissionError,
				)

	def validate_request_fields(self, before):
		if not before or before.status == DRAFT:
			return
		for field in REQUEST_FIELDS:
			# As text: the form sends a date as "2026-12-02", the saved value is a date.
			if cstr(before.get(field)) != cstr(self.get(field)):
				frappe.throw(
					_("{0} cannot be changed after the request is sent for review.").format(
						_(self.meta.get_label(field))
					)
				)

	def validate_comment_fields(self, before):
		if not before and self.amended_from:
			# An amendment carries the comments of the cancelled request.
			before = frappe.get_doc("Employee Request", self.amended_from)
		# A comment is checked against the step it was written at (before the action moved on).
		editable = self.get_editable_comment_fields(status=before.status if before else DRAFT)
		for field in COMMENT_FIELDS:
			if cstr(self.get(field)) != cstr(before.get(field) if before else None) and field not in editable:
				frappe.throw(
					_("You can't change {0} at this step.").format(_(self.meta.get_label(field))),
					frappe.PermissionError,
				)

	def set_last_cash_advance(self):
		if self.docstatus != 0:
			return
		self.last_cash_advance = (
			get_last_cash_advance_amount(self.name_of_employee, self.request_date, self.name)
			if self.request_type == approval_flow.CASH_ADVANCE
			else 0
		)

	def before_submit(self):
		if not self.flags.from_action:
			frappe.throw(_("The request is submitted by the General Manager's approval."))

	def before_cancel(self):
		if self.payment_entry and frappe.db.get_value("Payment Entry", self.payment_entry, "docstatus") == 1:
			frappe.throw(_("Cancel Payment Entry {0} first.").format(self.payment_entry))

	def on_cancel(self):
		self.db_set("status", CANCELLED)
