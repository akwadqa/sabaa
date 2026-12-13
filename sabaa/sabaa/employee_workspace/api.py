"""Whitelisted methods of the Employee Workspace page. Every method checks permissions on the records it touches."""

import frappe
from frappe import _

from sabaa.sabaa.employee_workspace import employee_papers
from sabaa.sabaa.employee_workspace.employee_list import EmployeeList
from sabaa.sabaa.employee_workspace.employee_record import EmployeeRecord, save_vehicle


@frappe.whitelist()
def get_employees(filters=None, sort="employee_name", page_length=20, start=0):
	return EmployeeList(filters, sort, page_length, start).get_result()


@frappe.whitelist()
def get_employee(name):
	return EmployeeRecord(name).get_view()


@frappe.whitelist(methods=["POST"])
def save_employee(name, values, modified):
	return EmployeeRecord(name).save(values, modified)


@frappe.whitelist(methods=["POST"])
def set_employee_image(name, file_url=None):
	"""Returns the new image and modified, so unsaved edits on the page can still be saved.

	previous_modified lets the page see whether someone else saved the employee meanwhile."""
	return EmployeeRecord(name).set_image(file_url)


@frappe.whitelist(methods=["POST"])
def update_vehicle(vehicle, values):
	save_vehicle(_name(vehicle), values)


@frappe.whitelist()
def get_paper_history(employee, paper):
	EmployeeRecord(employee)
	return employee_papers.get_paper_history(_name(employee), paper)


@frappe.whitelist(methods=["POST"])
def submit_renewal(employee, paper, values):
	return employee_papers.submit_renewal(_name(employee), paper, values)


@frappe.whitelist(methods=["POST"])
def correct_copy(reference, values):
	employee_papers.correct_copy(_name(reference), values)


@frappe.whitelist(methods=["POST"])
def approve_renewal(reference):
	"""Returns the title of the next level when the renewal still waits, else None."""
	renewal = frappe.get_doc("Employee Reference", _name(reference))
	renewal.approve()
	return renewal.current_level.title if renewal.status == "Pending Approval" else None


@frappe.whitelist(methods=["POST"])
def reject_renewal(reference, reason):
	frappe.get_doc("Employee Reference", _name(reference)).reject(reason)


def _name(value):
	# A dict or list here would act as filters in get_doc.
	if not isinstance(value, str) or not value:
		frappe.throw(_("Expected a document name."), exc=frappe.ValidationError)
	return value
