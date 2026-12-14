"""The Employee Leave History print format and the figures behind it."""

from unittest.mock import patch

import frappe
from frappe.utils import add_days, today

from sabaa.patches import set_entitled_leave_days_per_year
from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import SETTINGS
from sabaa.sabaa.employee_workspace.leave_history import (
	PRINT_FORMAT,
	get_leave_history,
	get_leave_number,
)
from sabaa.sabaa.employee_workspace.testing_records import (
	EmployeeWorkspaceTestCase,
	make_reference,
	make_test_employee,
	make_test_user,
)
from sabaa.sabaa.payroll_access import PAYROLL_ROLE

SERVICE_DAYS = 730


def insert_submitted(doctype, **values):
	"""Read-side tests need only the stored rows, not the leave or payroll setup behind them."""
	doc = frappe.get_doc({"doctype": doctype, "docstatus": 1, **values})
	doc.name = frappe.generate_hash(length=12)
	doc.db_insert()
	return doc


def make_leave(employee, from_date, to_date, days, leave_type="Casual Leave"):
	return insert_submitted(
		"Leave Application",
		employee=employee,
		leave_type=leave_type,
		from_date=from_date,
		to_date=to_date,
		total_leave_days=days,
		status="Approved",
		posting_date=from_date,
	)


class TestLeaveHistory(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.employee = make_test_employee("leave_history", date_of_joining=add_days(today(), -SERVICE_DAYS))
		frappe.db.set_single_value(SETTINGS, "entitled_leave_days_per_year", 15)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		make_leave(self.employee, add_days(today(), -100), add_days(today(), -91), 10)
		make_leave(self.employee, add_days(today(), -400), add_days(today(), -396), 5)

	def test_leaves_are_numbered_from_the_oldest(self):
		report = get_leave_history(self.employee)

		self.assertEqual([leave.number for leave in report["leaves"]], ["First Leave", "Second Leave"])
		self.assertEqual([leave.days for leave in report["leaves"]], [5, 10])
		self.assertEqual(report["taken"], 15)

	def test_summary_counts_service_and_entitled_days(self):
		summary = get_leave_history(self.employee)["summary"]

		# 730 days are two years of service, at 15 days a year.
		self.assertEqual(summary["stay_days"], SERVICE_DAYS)
		self.assertEqual(summary["entitled"], 30)
		self.assertEqual(summary["difference"], 15)

	def test_relieving_date_ends_the_service(self):
		frappe.db.set_value("Employee", self.employee, "relieving_date", add_days(today(), -365))

		summary = get_leave_history(self.employee)["summary"]

		self.assertEqual(summary["stay_days"], SERVICE_DAYS - 365)

	def test_salary_only_for_payroll_access(self):
		insert_submitted(
			"Salary Structure Assignment", employee=self.employee, from_date=add_days(today(), -30), base=5280
		)
		hr_user = make_test_user("leave_hr", ["HR User"])
		payroll_user = make_test_user("leave_payroll", ["HR User", PAYROLL_ROLE])

		frappe.set_user(hr_user)
		self.assertIsNone(get_leave_history(self.employee)["salary"])

		frappe.set_user(payroll_user)
		salary = get_leave_history(self.employee)["salary"]
		self.assertEqual(salary["base"], 5280)
		self.assertEqual(salary["total"], 5280 + salary["allowances"])

	def test_user_without_employee_access_is_refused(self):
		frappe.set_user(make_test_user("leave_no_hr", ["Employee"]))
		self.assertRaises(frappe.PermissionError, get_leave_history, self.employee)

	def test_print_in_english(self):
		make_reference(self.employee, "QID", add_days(today(), 200), reference_no="28281809686")
		frappe.set_user(make_test_user("leave_printer", ["HR User"]))

		html = frappe.get_print("Employee", self.employee, PRINT_FORMAT, no_letterhead=1)

		self.assertIn('dir="ltr"', html)
		self.assertIn("Employee Leave Report", html)
		self.assertIn("First Leave", html)
		self.assertIn("28281809686", html)
		self.assertIn("Departure Date", html)
		self.assertEqual(html.count("Work Start Date"), 2)
		# The open boxes show the last leave: departure, arrival, and arrival again as the work start.
		departure = frappe.utils.formatdate(add_days(today(), -100), "yyyy-M-d")
		arrival = frappe.utils.formatdate(add_days(today(), -91), "yyyy-M-d")
		self.assertEqual(html.count(departure), 2)
		self.assertEqual(html.count(arrival), 4)
		self.assertNotIn("Basic Salary", html)

	def test_print_in_arabic_uses_the_arabic_fields(self):
		frappe.db.set_value("Employee", self.employee, "custom_full_name_ar", "حسين سعيد")
		arabic = {"First Leave": "الإجازة الأولى", "Employee Leave Report": "تقرير إجازات الموظف"}
		original_lang = frappe.local.lang
		frappe.local.lang = "ar"
		try:
			with patch("frappe.translate.get_all_translations", return_value=arabic):
				html = frappe.get_print("Employee", self.employee, PRINT_FORMAT, no_letterhead=1)
		finally:
			frappe.local.lang = original_lang

		self.assertIn('dir="rtl"', html)
		self.assertIn("حسين سعيد", html)
		self.assertIn("الإجازة الأولى", html)
		self.assertIn("تقرير إجازات الموظف", html)

	def test_leaves_after_the_twentieth_are_numbered(self):
		self.assertEqual(get_leave_number(20), "Twentieth Leave")
		self.assertEqual(get_leave_number(21), "Leave 21")

	def test_patch_sets_fifteen_days_once(self):
		frappe.db.set_single_value(SETTINGS, "entitled_leave_days_per_year", 0)
		set_entitled_leave_days_per_year.execute()
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "entitled_leave_days_per_year"), 15)

		frappe.db.set_single_value(SETTINGS, "entitled_leave_days_per_year", 21)
		set_entitled_leave_days_per_year.execute()
		self.assertEqual(frappe.db.get_single_value(SETTINGS, "entitled_leave_days_per_year"), 21)
