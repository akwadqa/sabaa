# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

"""Statuses, actions and roles of the Employee Request approval flow (no Frappe Workflow).

Draft -> Pending HR Review -> Pending Accounts Review -> Pending DGM Submission -> Pending GM Approval
-> Approved -> Paid

The employee or HR sends the request for approval. The HR Manager reviews it, the Accounts Manager does
the final review, the DGM submits it to the GM, and the GM's approval approves and submits it. Each of
the four can reject it, which ends it as Rejected. Paid is set by the Payment Entry handlers.
"""

from typing import NamedTuple

import frappe

DRAFT = "Draft"
PENDING_HR = "Pending HR Review"
PENDING_ACCOUNTS = "Pending Accounts Review"
PENDING_DGM = "Pending DGM Submission"
PENDING_GM = "Pending GM Approval"
APPROVED = "Approved"
REJECTED = "Rejected"
PAID = "Paid"
CANCELLED = "Cancelled"

SEND = "Send for Approval"
APPROVE = "Approve"
SUBMIT_TO_GM = "Submit to GM"
REJECT = "Reject"

DGM_ROLE = "PO Approver - DGM"
GM_ROLE = "PO Approver - GM"


class Step(NamedTuple):
	"""One approval step. The level and title are kept on the request's Approvals row."""

	level: int
	title: str
	role: str
	action: str
	next_status: str


# Keyed by the status in which the request waits for the step.
STEPS = {
	PENDING_HR: Step(1, "HR Manager", "HR Manager", APPROVE, PENDING_ACCOUNTS),
	PENDING_ACCOUNTS: Step(2, "Accounts Manager", "Accounts Manager", APPROVE, PENDING_DGM),
	PENDING_DGM: Step(3, "DGM", DGM_ROLE, SUBMIT_TO_GM, PENDING_GM),
	PENDING_GM: Step(4, "GM", GM_ROLE, APPROVE, APPROVED),
}

CASH_ADVANCE = "Cash Advance"

HR_ROLES = frozenset({"HR Manager", "HR User"})
PAYMENT_ROLES = frozenset({"Accounts Manager", "Accounts User"})

# Roles that see and work on every request. The DGM and GM read every request too
# (permissions.can_see_every_request). Users with none of them (employees) see only their own.
STAFF_ROLES = HR_ROLES | PAYMENT_ROLES | {"System Manager"}

# Set only by apply_action, and by the Payment Entry handlers with db.set_value. A plain save, from the form
# or the REST API, cannot change them, nor the Approvals rows.
FLOW_FIELDS = ("rejection_reason", "payment_entry", "sent_by", "sent_on")

# Filled by the creator; locked once the request leaves Draft.
REQUEST_FIELDS = ("request_type", "request_date", "name_of_employee", "request_details")


def has_any_role(user: str, roles) -> bool:
	"""Administrator bypasses the role check, as everywhere in Frappe; keep it for maintenance."""
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & set(roles))


def can_send(user: str, is_own_request: bool) -> bool:
	return is_own_request or has_any_role(user, HR_ROLES)


def get_allowed_actions(user: str, status: str, is_own_request: bool) -> list[str]:
	"""The actions the user may take on a saved request at this status."""
	if status == DRAFT:
		return [SEND] if can_send(user, is_own_request) else []
	step = STEPS.get(status)
	if step and has_any_role(user, [step.role]):
		return [step.action, REJECT]
	return []
