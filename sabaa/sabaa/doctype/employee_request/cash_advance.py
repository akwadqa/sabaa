# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

"""Cash Advance: the employee's latest advance, and the Payment Entry that pays a request."""

import frappe
from frappe import _
from frappe.query_builder import DocType
from frappe.utils import add_months, flt, getdate, today

from sabaa.sabaa.doctype.employee_request.approval_flow import APPROVED, CASH_ADVANCE, PAID
from sabaa.sabaa.doctype.employee_request.employee_request_notifications import notify_paid

LAST_ADVANCE_MONTHS = 3


def get_last_cash_advance_amount(employee, request_date=None, exclude_request=None) -> float:
	"""Paid amount of the employee's latest Cash Advance paid in the 3 months up to request_date."""
	if not employee:
		return 0

	to_date = getdate(request_date or today())
	from_date = add_months(to_date, -LAST_ADVANCE_MONTHS)
	payment, request = DocType("Payment Entry"), DocType("Employee Request")
	query = (
		frappe.qb.from_(payment)
		.join(request)
		.on(request.name == payment.custom_employee_request)
		.select(payment.paid_amount)
		.where(
			(payment.docstatus == 1)
			& (payment.party_type == "Employee")
			& (payment.party == employee)
			& (request.request_type == CASH_ADVANCE)
			& payment.posting_date.between(from_date, to_date)
		)
		.orderby(payment.posting_date, order=frappe.qb.desc)
		.orderby(payment.creation, order=frappe.qb.desc)
		.limit(1)
	)
	if exclude_request:
		query = query.where(request.name != exclude_request)

	amounts = query.run(pluck=True)
	return flt(amounts[0]) if amounts else 0


@frappe.whitelist(methods=["GET"])
def get_last_cash_advance(employee: str, request_date: str | None = None, exclude_request: str | None = None):
	frappe.has_permission("Employee Request", "read", throw=True)
	frappe.get_doc("Employee", employee).check_permission("read")
	return get_last_cash_advance_amount(employee, request_date, exclude_request)


def update_employee_request_on_payment(doc, method=None):
	"""Payment Entry on_submit: the request it pays becomes Paid."""
	if doc.party_type != "Employee" or not doc.get("custom_employee_request"):
		return

	status = frappe.db.get_value("Employee Request", doc.custom_employee_request, "status")
	if status != APPROVED:
		frappe.throw(
			_("Employee Request {0} must be Approved before it is paid. Its status is {1}.").format(
				doc.custom_employee_request, _(status or "")
			)
		)

	frappe.db.set_value(
		"Employee Request",
		doc.custom_employee_request,
		{
			"status": PAID,
			"payment_entry": doc.name,
			# Once paid, the request's own payment is its latest advance.
			"last_cash_advance": flt(doc.paid_amount),
		},
	)
	# Tell an open Employee Request form to reload, so the link shows without a refresh.
	frappe.get_doc("Employee Request", doc.custom_employee_request).notify_update()
	notify_paid(doc.custom_employee_request)


def reverse_employee_request_on_payment_cancel(doc, method=None):
	"""Payment Entry on_cancel: the request goes back to Approved, waiting for a new payment."""
	if doc.party_type != "Employee" or not doc.get("custom_employee_request"):
		return

	request = frappe.db.get_value(
		"Employee Request",
		doc.custom_employee_request,
		["name", "payment_entry", "name_of_employee", "request_date"],
		as_dict=True,
	)
	if not request or request.payment_entry != doc.name:
		return

	frappe.db.set_value(
		"Employee Request",
		request.name,
		{
			"status": APPROVED,
			"payment_entry": None,
			# Back to the advance paid before this request.
			"last_cash_advance": get_last_cash_advance_amount(
				request.name_of_employee, request.request_date, request.name
			),
		},
	)
	frappe.get_doc("Employee Request", request.name).notify_update()
