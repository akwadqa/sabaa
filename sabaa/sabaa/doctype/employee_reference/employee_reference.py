# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification
from frappe.model.document import Document
from frappe.utils import cstr, now_datetime

from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import (
	ApprovalLevel,
	get_settings,
)

ALLOWED_TRANSITIONS = {
	"Draft": {"Pending Approval"},
	"Pending Approval": {"Approved", "Rejected"},
}
NEW_COPY_STATUSES = {"Draft", "Pending Approval"}
DECISION_STATUSES = {"Approved", "Rejected"}

# Set only by approve() and reject(). A plain save, from the form or the REST API, cannot change them.
APPROVAL_FIELDS = (
	"is_current",
	"approval_level",
	"approved_by",
	"approved_on",
	"rejection_reason",
	"previous_reference",
)
# What the approvers approve. A change to one of them while the renewal waits starts the approval again.
REVIEWED_FIELDS = (
	"employee",
	"document",
	"reference_no",
	"license_type",
	"old_document_no",
	"place_of_issue",
	"appointment_date",
	"issue_date",
	"receiving_date",
	"expiry_date",
	"sponsorship",
	"place_of_work",
	"attachment",
	"previous_attachment",
)


class InvalidReferenceTransitionError(frappe.ValidationError):
	pass


class DuplicatePendingRenewalError(frappe.ValidationError):
	pass


class RenewalApprovalPermissionError(frappe.PermissionError):
	pass


def _pending_own_attachment_cache_key(reference_name):
	return f"employee_reference_pending_own_attachment:{reference_name}"


class EmployeeReference(Document):
	def validate(self):
		if self.is_new():
			self.validate_new_copy()
		else:
			self.validate_status_transition()
			self.validate_approval_fields()
			self.restart_approval_on_change()

		if self.status == "Pending Approval":
			self.validate_single_pending_renewal()
			self.start_approval()

	def before_save(self):
		self.keep_previous_attachment()

	def on_update(self):
		if self.flags.notify_approvers:
			self.notify_approvers()

	def onload(self):
		if self.status == "Pending Approval":
			self.set_onload("can_approve", self.can_approve)
			self.set_onload("waiting_for", self.current_level.title)

	def on_trash(self):
		if frappe.db.exists("Employee Reference", {"previous_reference": self.name}):
			frappe.throw(
				_(
					"Cannot delete {0}: a newer renewal reference links back to it as its previous reference."
				).format(self.name)
			)

	def validate_new_copy(self):
		self.status = self.status or "Draft"
		if self.status not in NEW_COPY_STATUSES:
			frappe.throw(
				_("A new copy must start as Draft or Pending Approval."), exc=InvalidReferenceTransitionError
			)

		# A copy becomes current only through approve().
		if self.is_current:
			frappe.throw(
				_("A new copy cannot be current before it is approved."), exc=InvalidReferenceTransitionError
			)

		for field in ("approval_level", "approved_by", "approved_on", "rejection_reason"):
			self.set(field, None)

	def validate_status_transition(self):
		if not self.has_value_changed("status"):
			return

		old_status = self.get_doc_before_save().status
		if self.status not in ALLOWED_TRANSITIONS.get(old_status, set()):
			frappe.throw(
				_("Status cannot change from {0} to {1}.").format(_(old_status), _(self.status)),
				exc=InvalidReferenceTransitionError,
			)

		if self.status in DECISION_STATUSES and not self.flags.from_approval_action:
			frappe.throw(_("Use Approve or Reject to decide a renewal."), exc=RenewalApprovalPermissionError)

	def validate_approval_fields(self):
		if self.flags.from_approval_action:
			return

		for field in self.get_changed_fields(APPROVAL_FIELDS):
			frappe.throw(
				_("{0} changes only through Approve or Reject.").format(_(self.meta.get_label(field))),
				exc=RenewalApprovalPermissionError,
			)

	def restart_approval_on_change(self):
		"""Every approver approves the copy as it is now: a change while it waits sends it back to level 1."""
		if self.flags.from_approval_action or self.status != "Pending Approval":
			return

		if self.get_changed_fields(REVIEWED_FIELDS):
			self.approval_level = 1
			self.flags.notify_approvers = True

	def get_changed_fields(self, fields) -> list[str]:
		# As text: the form sends a date as "2026-12-02", the saved value is a date.
		before = self.get_doc_before_save()
		return [field for field in fields if cstr(before.get(field)) != cstr(self.get(field))]

	def validate_single_pending_renewal(self):
		pending = frappe.db.exists(
			"Employee Reference",
			{
				"employee": self.employee,
				"document": self.document,
				"status": "Pending Approval",
				"name": ("!=", self.name),
			},
		)
		if pending:
			frappe.throw(
				_("A {0} renewal for this employee already waits for approval: {1}.").format(
					_(self.document), pending
				),
				exc=DuplicatePendingRenewalError,
			)

	@frappe.whitelist()
	def submit_for_approval(self):
		self.check_permission("write")
		self.status = "Pending Approval"
		self.save()

	def start_approval(self):
		if self.is_new() or self.has_value_changed("status"):
			self.approval_level = 1
			self.flags.notify_approvers = True

	@frappe.whitelist()
	def approve(self):
		self.check_can_approve()

		if (self.approval_level or 1) < get_settings().level_count:
			self.approval_level = (self.approval_level or 1) + 1
			self.flags.notify_approvers = True
			save_approval(self)
			return

		current = self.get_current_copy(for_update=True)
		if current:
			current.is_current = 0
			save_approval(current)

		self.status = "Approved"
		self.is_current = 1
		self.approved_by = frappe.session.user
		self.approved_on = now_datetime()
		save_approval(self)

	@frappe.whitelist()
	def reject(self, reason: str):
		self.check_can_approve()
		if not isinstance(reason, str) or not reason.strip():
			frappe.throw(_("Enter a reason to reject the renewal."))

		self.status = "Rejected"
		self.rejection_reason = reason
		save_approval(self)

	@frappe.whitelist()
	def make_renewal(self):
		new_reference = frappe.new_doc("Employee Reference")
		new_reference.employee = self.employee
		new_reference.document = self.document
		new_reference.designation = self.designation
		new_reference.license_type = self.license_type
		new_reference.old_document_no = self.reference_no
		new_reference.place_of_issue = self.place_of_issue
		new_reference.previous_attachment = self.attachment
		new_reference.previous_reference = self.name
		new_reference.insert()

		return new_reference.name

	@property
	def current_level(self) -> ApprovalLevel:
		return ApprovalLevel(get_settings().get_level(self.approval_level or 1))

	@property
	def can_approve(self) -> bool:
		return self.status == "Pending Approval" and self.current_level.is_approver(frappe.session.user)

	def check_can_approve(self):
		# An approver needs only read permission: approving must not let them edit the document.
		self.check_permission("read")
		if self.status != "Pending Approval":
			frappe.throw(_("Only a renewal that waits for approval can be approved or rejected."))

		if not self.can_approve:
			frappe.throw(
				_("This renewal waits for {0}. Only that approver can approve or reject it.").format(
					self.current_level.title
				),
				exc=RenewalApprovalPermissionError,
			)

	def notify_approvers(self):
		users = [user for user in self.current_level.get_users() if user != frappe.session.user]
		if not users:
			return

		enqueue_create_notification(
			users,
			{
				"type": "Alert",
				"document_type": self.doctype,
				"document_name": self.name,
				"from_user": frappe.session.user,
				"subject": _("{0} renewal of {1} waits for your approval").format(
					_(self.document), self.employee_name or self.employee
				),
			},
		)

	def get_current_copy(self, for_update=False):
		name = frappe.db.get_value(
			"Employee Reference",
			{
				"employee": self.employee,
				"document": self.document,
				"is_current": 1,
				"name": ("!=", self.name),
			},
			"name",
			for_update=for_update,
		)
		return frappe.get_doc("Employee Reference", name, for_update=for_update) if name else None

	def keep_previous_attachment(self):
		if self.is_new() or not self.is_current:
			return

		before = self.get_doc_before_save()
		if not before or not self.has_value_changed("attachment"):
			return

		cache_key = _pending_own_attachment_cache_key(self.name)

		if not self.attachment:
			if before.attachment:
				frappe.cache().set_value(cache_key, before.attachment, expires_in_sec=3600)
			return

		stashed = frappe.cache().get_value(cache_key)
		previous = stashed or before.attachment
		frappe.cache().delete_value(cache_key)

		if previous:
			self.previous_attachment = previous


def save_approval(reference):
	"""Save the approval fields that approve() or reject() set.

	check_can_approve has checked that the user approves at the waiting level. Approvers have only read
	permission, so the permission check is skipped for this save.
	"""
	reference.flags.from_approval_action = True
	reference.save(ignore_permissions=True)


@frappe.whitelist()
def renew_reference(reference: str):
	doc = frappe.get_doc("Employee Reference", reference)
	doc.check_permission("write")
	return doc.make_renewal()


def sync_employee_fields(doc, method=None):
	"""Employee on_update: keep the copied name and status on its papers, which the expiry
	notifications read."""
	if not (doc.has_value_changed("employee_name") or doc.has_value_changed("status")):
		return

	frappe.db.set_value(
		"Employee Reference",
		{"employee": doc.name},
		{"employee_name": doc.employee_name, "employee_status": doc.status},
		update_modified=False,
	)
