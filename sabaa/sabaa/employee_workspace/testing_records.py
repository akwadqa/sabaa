"""Records and a base test case shared by the Employee Workspace tests."""

import frappe
from erpnext.setup.doctype.employee.test_employee import make_employee
from frappe.tests.utils import FrappeTestCase

SAVEPOINT = "employee_workspace_test"


class EmployeeWorkspaceTestCase(FrappeTestCase):
	"""Each test runs in a savepoint and as Administrator."""

	def setUp(self):
		frappe.db.savepoint(SAVEPOINT)
		self.addCleanup(lambda: frappe.db.rollback(save_point=SAVEPOINT))
		self.addCleanup(frappe.set_user, "Administrator")


def make_test_employee(key, **values):
	name = make_employee(f"_test_ews_{key}@example.com", **values)
	if values:
		frappe.db.set_value("Employee", name, values)
	return name


def make_test_user(key, roles):
	email = f"_test_ews_user_{key}@example.com"
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": key,
				"send_welcome_email": 0,
				"roles": [{"role": role} for role in roles],
			}
		).insert()
	return email


def make_reference(employee, document, expiry_date, status="Approved", is_current=1, **values):
	"""Insert a copy as Draft, then set the status directly. Tests that check transitions use the controller."""
	reference = frappe.get_doc(
		{
			"doctype": "Employee Reference",
			"employee": employee,
			"document": document,
			"expiry_date": expiry_date,
			"reference_no": values.pop("reference_no", f"REF-{document}"),
			**values,
		}
	).insert()
	frappe.db.set_value("Employee Reference", reference.name, {"status": status, "is_current": is_current})
	return frappe.get_doc("Employee Reference", reference.name)
