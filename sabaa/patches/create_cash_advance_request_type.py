import frappe

from sabaa.sabaa.doctype.employee_request.approval_flow import CASH_ADVANCE


def execute():
	"""Cash Advance drives the Payment Entry link, so the type must exist. HR adds the others in Desk."""
	if not frappe.db.exists("Request Type", CASH_ADVANCE):
		frappe.get_doc({"doctype": "Request Type", "request_type": CASH_ADVANCE}).insert()
