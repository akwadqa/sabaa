# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

"""Steps, roles and actions of the Employee Request approval flow (no Frappe Workflow).

Draft -> Pending HR Review -> Pending Accounts Review -> Pending GM Approval -> Approved -> Paid

The employee or a supervisor sends the request for review; HR approves, the Accounts Manager sends it
for GM approval and the General Manager approves. A rejection sends it back to Draft with a reason.
The General Manager's approval submits it. Paid is set by the Payment Entry handlers.
"""

import frappe

DRAFT = "Draft"
PENDING_HR = "Pending HR Review"
PENDING_ACCOUNTS = "Pending Accounts Review"
PENDING_GM = "Pending GM Approval"
APPROVED = "Approved"
PAID = "Paid"
CANCELLED = "Cancelled"

SEND = "Send for HR Review"
APPROVE = "Approve"
SEND_TO_GM = "Send for GM Approval"
REJECT = "Reject"

CASH_ADVANCE = "Cash Advance"

# The supervisor and General Manager roles are not decided yet (design.md, Q2). Change only these two.
SUPERVISOR_ROLES = frozenset({"Sales Supervisor"})
GM_ROLES = frozenset({"General Manager"})

HR_ROLES = frozenset({"HR Manager", "HR User"})
ACCOUNTS_APPROVER_ROLES = frozenset({"Accounts Manager"})
PAYMENT_ROLES = frozenset({"Accounts Manager", "Accounts User"})

# Roles that see every request. Users with none of them (employees) see only their own.
STAFF_ROLES = SUPERVISOR_ROLES | HR_ROLES | PAYMENT_ROLES | GM_ROLES | {"System Manager"}

# Who acts at each step, the comment they write there, the action that moves the request on
# and where it leads. Accounts does not approve: it sends the request to the General Manager.
STEPS = {
	DRAFT: {"roles": SUPERVISOR_ROLES, "comment": "supervisor_comments", "action": SEND, "next": PENDING_HR},
	PENDING_HR: {"roles": HR_ROLES, "comment": "hr_comments", "action": APPROVE, "next": PENDING_ACCOUNTS},
	PENDING_ACCOUNTS: {
		"roles": ACCOUNTS_APPROVER_ROLES,
		"comment": "finance_manager_comments",
		"action": SEND_TO_GM,
		"next": PENDING_GM,
	},
	PENDING_GM: {
		"roles": GM_ROLES,
		"comment": "general_manager_remarks",
		"action": APPROVE,
		"next": APPROVED,
	},
}

# Who did each step, shown as signatures on the print format.
SIGNATURE_FIELDS = {
	DRAFT: ("sent_by", "sent_on"),
	PENDING_HR: ("hr_approved_by", "hr_approved_on"),
	PENDING_ACCOUNTS: ("accounts_approved_by", "accounts_approved_on"),
	PENDING_GM: ("gm_approved_by", "gm_approved_on"),
}

COMMENT_FIELDS = tuple(step["comment"] for step in STEPS.values())

# Set only by apply_action, and by the Payment Entry handlers with db.set_value. A plain save, from the form
# or the REST API, cannot change them.
FLOW_FIELDS = (
	"rejection_reason",
	"payment_entry",
	*(field for fields in SIGNATURE_FIELDS.values() for field in fields),
)

# Filled by the creator; locked once the request leaves Draft.
REQUEST_FIELDS = ("request_type", "request_date", "name_of_employee", "request_details")


def has_any_role(user: str, roles) -> bool:
	"""Administrator bypasses the role check, as everywhere in Frappe; keep it for maintenance."""
	return user == "Administrator" or bool(set(frappe.get_roles(user)) & set(roles))


def acts_at_step(user: str, status: str) -> bool:
	step = STEPS.get(status)
	return bool(step) and has_any_role(user, step["roles"])


def can_send(user: str, is_own_request: bool) -> bool:
	return is_own_request or has_any_role(user, SUPERVISOR_ROLES | HR_ROLES)


def get_allowed_actions(user: str, status: str, is_own_request: bool) -> list[str]:
	"""The actions the user may take on a saved draft at this status."""
	if status == DRAFT:
		return [SEND] if can_send(user, is_own_request) else []
	if acts_at_step(user, status):
		return [STEPS[status]["action"], REJECT]
	return []


def get_editable_comment_fields(user: str, status: str) -> list[str]:
	"""The comment of the step, for the role that acts at it."""
	return [STEPS[status]["comment"]] if acts_at_step(user, status) else []
