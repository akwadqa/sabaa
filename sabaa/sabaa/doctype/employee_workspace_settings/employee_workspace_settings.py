# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

"""Who approves paper renewals and employee requests, and who gets the expiry reminders. HR picks them in Desk."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.permissions import get_doctype_roles
from frappe.utils.user import get_users_with_role

SETTINGS = "Employee Workspace Settings"
APPROVER_ROLE = "Renewal Approver"
REQUEST_DOCTYPE = "Employee Request"
# Lets an approver who has no HR or Accounts role open Employee Requests (read only).
REQUEST_APPROVER_ROLE = "Employee Request Approver"
REMINDER_NOTIFICATIONS = (
	"Employee Paper Expiry 60 Days",
	"Employee Paper Expiry 30 Days",
	"Vehicle Istimara Expiry 60 Days",
	"Vehicle Istimara Expiry 30 Days",
)


class InvalidApprovalLevelError(frappe.ValidationError):
	pass


class EmployeeWorkspaceSettings(Document):
	def validate(self):
		if not self.approval_levels:
			frappe.throw(_("Add at least one approval level."), exc=InvalidApprovalLevelError)

		for row in self.approval_levels:
			self.validate_level(row)

		for row in self.request_approval_levels:
			validate_request_level(row)

		for row in self.reminder_recipients:
			if bool(row.role) == bool(row.user):
				frappe.throw(
					_("Reminder Recipients row {0}: pick a Role or a User, not both.").format(row.idx),
					exc=frappe.ValidationError,
				)

	def validate_level(self, row):
		if bool(row.approver_role) == bool(row.approver_user):
			frappe.throw(
				_("Approval level {0}: pick an Approver Role or an Approver User, not both.").format(row.idx),
				exc=InvalidApprovalLevelError,
			)

		if not can_open_references(row):
			frappe.throw(
				_(
					"Approval level {0} ({1}): {2} cannot open Employee Reference. Give it the {3} role."
				).format(row.idx, row.title, row.approver_role or row.approver_user, _(APPROVER_ROLE)),
				exc=InvalidApprovalLevelError,
			)

	def on_update(self):
		sync_reminder_recipients(self)

	@property
	def level_count(self) -> int:
		return len(self.approval_levels)

	def get_level(self, level: int):
		"""The row of a 1-based level. A level past the end, after rows were removed, is the last level."""
		return self.approval_levels[min(max(level, 1), self.level_count) - 1]

	@property
	def request_level_count(self) -> int:
		return len(self.request_approval_levels)

	def get_request_level(self, level: int):
		"""The Employee Request level row, chosen as for renewals (get_level)."""
		return self.request_approval_levels[min(max(level, 1), self.request_level_count) - 1]

	def is_request_approver(self, user: str) -> bool:
		return any(ApprovalLevel(row).is_approver(user) for row in self.request_approval_levels)


class ApprovalLevel:
	"""One row of the approval levels: who approves at that level."""

	def __init__(self, row):
		self.row = row

	@property
	def title(self) -> str:
		return self.row.title

	def is_approver(self, user: str) -> bool:
		if self.row.approver_user:
			return user == self.row.approver_user
		return self.row.approver_role in frappe.get_roles(user)

	def get_users(self) -> list[str]:
		if self.row.approver_user:
			return [self.row.approver_user]
		return get_users_with_role(self.row.approver_role)


def get_settings() -> EmployeeWorkspaceSettings:
	return frappe.get_cached_doc(SETTINGS)


def can_open_references(row) -> bool:
	"""Approvers need only read permission: Approve and Reject check the level, not write access."""
	if row.approver_user:
		return frappe.has_permission("Employee Reference", "read", user=row.approver_user)
	return row.approver_role in get_doctype_roles("Employee Reference", "read")


def validate_request_level(row):
	if bool(row.approver_role) == bool(row.approver_user):
		frappe.throw(
			_(
				"Employee Request approval level {0}: pick an Approver Role or an Approver User, not both."
			).format(row.idx),
			exc=InvalidApprovalLevelError,
		)

	if not can_open_requests(row):
		frappe.throw(
			_(
				"Employee Request approval level {0} ({1}): {2} cannot open Employee Request. Give it the {3} role."
			).format(row.idx, row.title, row.approver_role or row.approver_user, _(REQUEST_APPROVER_ROLE)),
			exc=InvalidApprovalLevelError,
		)


def can_open_requests(row) -> bool:
	"""Request approvers need only read permission: the flow checks the level, not write access."""
	if row.approver_user:
		return frappe.has_permission(REQUEST_DOCTYPE, "read", user=row.approver_user)
	return row.approver_role in get_doctype_roles(REQUEST_DOCTYPE, "read")


def sync_reminder_recipients(settings=None):
	"""Write the reminder recipients into the expiry notifications.

	A standard Notification cannot be saved on a site without developer mode, so its recipient
	rows are written directly. Runs on settings save and after migrate, which re-imports the
	notification files.
	"""
	settings = settings or get_settings()
	if not settings.reminder_recipients:
		return

	rows = [{"receiver_by_role": row.role} for row in settings.reminder_recipients if row.role]
	users = [row.user for row in settings.reminder_recipients if row.user]
	if users:
		emails = [frappe.db.get_value("User", user, "email") or user for user in users]
		rows.append({"cc": "\n".join(emails)})

	for name in REMINDER_NOTIFICATIONS:
		if frappe.db.exists("Notification", name):
			replace_recipients(name, rows)


def replace_recipients(notification: str, rows: list[dict]):
	frappe.db.delete("Notification Recipient", {"parent": notification, "parenttype": "Notification"})
	for idx, row in enumerate(rows, start=1):
		frappe.get_doc(
			{
				"doctype": "Notification Recipient",
				"parent": notification,
				"parenttype": "Notification",
				"parentfield": "recipients",
				"idx": idx,
				**row,
			}
		).db_insert()

	frappe.clear_document_cache("Notification", notification)
	frappe.cache.hdel("notifications", frappe.db.get_value("Notification", notification, "document_type"))
