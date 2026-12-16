"""Records and a base test case shared by the Employee Request tests."""

import frappe
from erpnext.setup.doctype.employee.test_employee import make_employee
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.doctype.employee_request.approval_flow import (
	ACCOUNTS_APPROVER_ROLES,
	CASH_ADVANCE,
	GM_ROLES,
	HR_ROLES,
	SUPERVISOR_ROLES,
)

SAVEPOINT = "employee_request_test"
LETTER = "Letter"


class EmployeeRequestTestCase(FrappeTestCase):
	"""Each test runs in a savepoint and as Administrator."""

	def setUp(self):
		frappe.db.savepoint(SAVEPOINT)
		self.users = []
		self.addCleanup(self.clean_up)
		ensure_outgoing_email_account()
		for role in SUPERVISOR_ROLES | GM_ROLES:
			ensure_role(role)
		for request_type in (CASH_ADVANCE, LETTER):
			if not frappe.db.exists("Request Type", request_type):
				frappe.get_doc({"doctype": "Request Type", "request_type": request_type}).insert()

	def clean_up(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point=SAVEPOINT)
		# The roles of a user are cached by user, and the user is gone after the rollback.
		for user in self.users:
			frappe.clear_cache(user=user)

	def make_person(self, key, roles=()):
		"""A user with an Employee record. Returns (user, employee)."""
		user = f"_test_er_{key}@example.com"
		employee = make_employee(user)
		self.users.append(user)
		if roles:
			frappe.get_doc("User", user).add_roles(*roles)
			# ERPNext limits each employee's user to their own Employee record (a User Permission).
			# A staff user must reach the requests of every employee, as on a site that turns it off.
			frappe.db.delete("User Permission", {"user": user})
		return user, employee

	def make_request(self, employee, user, request_type=LETTER, **values) -> str:
		frappe.set_user(user)
		doc = frappe.get_doc(
			{
				"doctype": "Employee Request",
				"request_type": request_type,
				"name_of_employee": employee,
				"request_date": "2026-12-10",
				"request_details": "Please issue the letter.",
				**values,
			}
		).insert()
		frappe.set_user("Administrator")
		return doc.name

	def act(self, request, user, action, reason=None) -> str:
		frappe.set_user(user)
		try:
			return frappe.get_doc("Employee Request", request).apply_action(action, reason)
		finally:
			frappe.set_user("Administrator")

	def make_staff(self):
		"""One user for each step of the flow."""
		return frappe._dict(
			hr=self.make_person("hr", sorted(HR_ROLES)[:1])[0],
			accounts=self.make_person("accounts", sorted(ACCOUNTS_APPROVER_ROLES))[0],
			gm=self.make_person("gm", sorted(GM_ROLES))[0],
			supervisor=self.make_person("supervisor", sorted(SUPERVISOR_ROLES))[0],
		)


def ensure_role(role):
	if not frappe.db.exists("Role", role):
		frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert()


def ensure_outgoing_email_account():
	"""Queueing an email needs a default outgoing account. In tests nothing is sent."""
	if frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}):
		return
	frappe.get_doc(
		{
			"doctype": "Email Account",
			"email_account_name": "Employee Request Test",
			"email_id": "employee_request_test@example.com",
			"enable_outgoing": 1,
			"default_outgoing": 1,
			"smtp_server": "localhost",
		}
	).insert()
