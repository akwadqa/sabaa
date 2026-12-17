# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, now_datetime

from sabaa.sabaa.doctype.employee_request import approval_flow
from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVE,
	APPROVED,
	CANCELLED,
	DRAFT,
	FLOW_FIELDS,
	PENDING,
	REJECT,
	REJECTED,
	REQUEST_FIELDS,
	SEND,
)
from sabaa.sabaa.doctype.employee_request.cash_advance import get_last_cash_advance_amount
from sabaa.sabaa.doctype.employee_request.employee_request_notifications import notify_action
from sabaa.sabaa.doctype.employee_request.permissions import get_user_employees, is_staff
from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import (
	ApprovalLevel,
	get_settings,
)
from sabaa.sabaa.doctype.request_type.request_type import is_request_type_disabled


class NoApprovalLevelsError(frappe.ValidationError):
	pass


class EmployeeRequest(Document):
	def onload(self):
		self.set_onload("allowed_actions", self.get_allowed_actions())
		if self.status == PENDING and get_settings().request_level_count:
			self.set_onload("waiting_for", self.current_level.title)

	# Flow

	def get_allowed_actions(self, user=None) -> list[str]:
		if self.docstatus != 0 or self.is_new():
			return []
		user = user or frappe.session.user
		is_own_request = self.name_of_employee in get_user_employees(user)
		return approval_flow.get_allowed_actions(
			user, self.status, is_own_request, self.is_level_approver(user)
		)

	def is_level_approver(self, user) -> bool:
		return self.status == PENDING and self.current_level.is_approver(user)

	@property
	def current_level(self) -> ApprovalLevel:
		"""The level the request waits for, as for renewals: a level past the end is the last level."""
		return ApprovalLevel(get_settings_with_levels().get_request_level(self.approval_level or 1))

	@frappe.whitelist(methods=["POST"])
	def apply_action(self, action: str, reason: str | None = None, comment: str | None = None):
		"""reason: required to reject. comment: optional, kept with an approval."""
		self.check_action_allowed(action)
		step = self.current_level.title if self.status == PENDING else _(self.status)
		signers_before = self.get_signers()

		if action == SEND:
			self.send_for_approval()
		elif action == APPROVE:
			self.approve(comment)
		else:
			self.reject(reason)

		self.save_or_submit()
		self.add_comment("Info", self.get_action_message(action, step))
		notify_action(self, action, step, signers_before)
		return self.status

	def check_action_allowed(self, action):
		if action not in self.get_allowed_actions():
			frappe.throw(
				_("You cannot {0} this request at status {1}.").format(_(action), _(self.status)),
				frappe.PermissionError,
			)

	def get_signers(self) -> list[str]:
		return [row.approved_by for row in self.approvals if row.approved_by]

	def send_for_approval(self):
		get_settings_with_levels()
		self.sent_by = frappe.session.user
		self.sent_on = now_datetime()
		self.status = PENDING
		self.approval_level = 1

	def approve(self, comment):
		level = self.approval_level or 1
		self.append(
			"approvals",
			{
				"level": level,
				"title": self.current_level.title,
				"approved_by": frappe.session.user,
				"approved_on": now_datetime(),
				"comment": (comment or "").strip() or None,
			},
		)
		if level < get_settings().request_level_count:
			self.approval_level = level + 1
		else:
			self.status = APPROVED

	def reject(self, reason):
		if not (reason or "").strip():
			frappe.throw(_("Please enter the reason for the rejection."))
		self.status = REJECTED
		self.rejection_reason = reason.strip()

	def save_or_submit(self):
		self.flags.from_action = True
		# check_action_allowed has already checked that the user may act at this level. A level's
		# approver may have only read permission on the DocType, so the permission check is skipped.
		self.flags.ignore_permissions = True
		if self.status == APPROVED:
			self.submit()
		else:
			self.save()

	def get_action_message(self, action, step) -> str:
		if action == REJECT:
			return _("Rejected at {0}: {1}").format(step, self.rejection_reason)
		return _("{0}: {1}").format(_(action), step if action == APPROVE else _(self.status))

	# Validation

	def before_validate(self):
		if self.is_new():
			self.status = DRAFT
			for field in FLOW_FIELDS:
				self.set(field, None)
			self.approvals = []

	def validate(self):
		before = self.get_doc_before_save()
		self.validate_own_employee()
		self.validate_status_change(before)
		self.validate_flow_fields(before)
		self.validate_request_fields(before)
		self.validate_request_type(before)
		self.set_last_cash_advance()

	def validate_own_employee(self):
		# An action is checked by check_action_allowed; an approver acts on other employees' requests.
		if self.flags.from_action:
			return
		if not is_staff() and self.name_of_employee not in get_user_employees():
			frappe.throw(_("You can only create requests for yourself."), frappe.PermissionError)

	def validate_status_change(self, before):
		# The status moves only through apply_action. Paid and Cancelled are set with db_set.
		if before and before.status != self.status and not self.flags.from_action:
			frappe.throw(_("Use the action buttons to change the status."), frappe.PermissionError)

	def validate_flow_fields(self, before):
		if not before or self.flags.from_action:
			return
		changed = [field for field in FLOW_FIELDS if cstr(before.get(field)) != cstr(self.get(field))]
		if get_approval_rows(before) != get_approval_rows(self):
			changed.append("approvals")
		for field in changed:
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
					_("{0} cannot be changed after the request is sent for approval.").format(
						_(self.meta.get_label(field))
					)
				)

	def validate_request_type(self, before):
		# The link field offers only active types; this also stops the API and older open forms.
		# A request that already has a type keeps it after HR disables the type.
		if before and before.request_type == self.request_type:
			return
		if is_request_type_disabled(self.request_type):
			frappe.throw(
				_("Request Type {0} is disabled. Choose an active request type.").format(
					frappe.bold(_(self.request_type))
				)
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
			frappe.throw(_("The request is submitted by the last level's approval."))

	def before_cancel(self):
		if self.payment_entry and frappe.db.get_value("Payment Entry", self.payment_entry, "docstatus") == 1:
			frappe.throw(_("Cancel Payment Entry {0} first.").format(self.payment_entry))

	def on_cancel(self):
		self.db_set("status", CANCELLED)


def get_settings_with_levels():
	settings = get_settings()
	if not settings.request_level_count:
		frappe.throw(
			_("Set the Employee Request approval levels in Employee Workspace Settings first."),
			exc=NoApprovalLevelsError,
		)
	return settings


def get_approval_rows(doc) -> list[tuple]:
	# As text: the form sends the datetimes as strings.
	return [
		tuple(cstr(row.get(field)) for field in ("level", "title", "approved_by", "approved_on", "comment"))
		for row in doc.approvals
	]
