# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

"""Statuses, actions and roles of the Employee Request approval flow (no Frappe Workflow).

The flow is the employee documents (renewal) approval: HR sets the approval levels in Employee Workspace
Settings, section Employee Request Approval, one row per level with a role or a user.

Draft -> Pending Approval (level 1 ... last level) -> Approved -> Paid

The employee or HR sends the request for approval. The approver of the waiting level approves it, which
moves it to the next level; Approve at the last level approves and submits it. Reject at any level ends
it as Rejected, as for renewals. Paid is set by the Payment Entry handlers.
"""

import frappe

DRAFT = "Draft"
PENDING = "Pending Approval"
APPROVED = "Approved"
REJECTED = "Rejected"
PAID = "Paid"
CANCELLED = "Cancelled"

SEND = "Send for Approval"
APPROVE = "Approve"
REJECT = "Reject"

CASH_ADVANCE = "Cash Advance"

HR_ROLES = frozenset({"HR Manager", "HR User"})
PAYMENT_ROLES = frozenset({"Accounts Manager", "Accounts User"})

# Roles that see and work on every request. The approvers of every level read every request too
# (permissions.can_see_every_request). Users with none of them (employees) see only their own.
STAFF_ROLES = HR_ROLES | PAYMENT_ROLES | {"System Manager"}

# Set only by apply_action, and by the Payment Entry handlers with db.set_value. A plain save, from the form
# or the REST API, cannot change them, nor the Approvals rows.
FLOW_FIELDS = ("approval_level", "rejection_reason", "payment_entry", "sent_by", "sent_on")

# Filled by the creator; locked once the request leaves Draft.
REQUEST_FIELDS = ("request_type", "request_date", "name_of_employee", "request_details")


def has_any_role(user: str, roles) -> bool:
	"""Administrator bypasses the role check, as everywhere in Frappe; keep it for maintenance."""
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & set(roles))


def can_send(user: str, is_own_request: bool) -> bool:
	return is_own_request or has_any_role(user, HR_ROLES)


def get_allowed_actions(user: str, status: str, is_own_request: bool, is_level_approver: bool) -> list[str]:
	"""The actions the user may take on a saved request at this status."""
	if status == DRAFT:
		return [SEND] if can_send(user, is_own_request) else []
	if status == PENDING and is_level_approver:
		return [APPROVE, REJECT]
	return []
