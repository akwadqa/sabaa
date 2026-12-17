# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

"""Employees see and create only their own requests. Staff roles see and work on every request. The
approvers of every level (Employee Workspace Settings) read every request; they act through the approval
flow, not by editing."""

import frappe

from sabaa.sabaa.doctype.employee_request.approval_flow import STAFF_ROLES, has_any_role
from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import get_settings

APPROVER_PERMISSIONS = frozenset({"read", "select", "print"})


def get_user_employees(user: str | None = None) -> list[str]:
	return frappe.get_all("Employee", filters={"user_id": user or frappe.session.user}, pluck="name")


def is_staff(user: str | None = None) -> bool:
	return has_any_role(user or frappe.session.user, STAFF_ROLES)


def can_see_every_request(user: str) -> bool:
	return is_staff(user) or get_settings().is_request_approver(user)


def get_permission_query_conditions(user=None, doctype=None) -> str:
	user = user or frappe.session.user
	if can_see_every_request(user):
		return ""
	employees = get_user_employees(user)
	if not employees:
		return "1=0"
	values = ", ".join(frappe.db.escape(name) for name in employees)
	return f"`tabEmployee Request`.`name_of_employee` in ({values})"


def has_permission(doc, ptype=None, user=None, debug=False) -> bool:
	"""A controller hook can only deny: DocPerm still decides who may read, write or create."""
	user = user or frappe.session.user
	if is_staff(user) or not doc.name_of_employee or doc.name_of_employee in get_user_employees(user):
		return True
	return (ptype or "read") in APPROVER_PERMISSIONS and get_settings().is_request_approver(user)
