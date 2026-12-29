# Copyright (c) 2026, Akwad Programming and contributors
# See license.txt

import frappe
from frappe.utils import add_months

from sabaa.sabaa.doctype.employee_request import cash_advance
from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVE,
	APPROVED,
	CASH_ADVANCE,
	PAID,
	SEND,
	SUBMIT_TO_GM,
)
from sabaa.sabaa.doctype.employee_request.cash_advance import get_last_cash_advance_amount
from sabaa.sabaa.doctype.employee_request.testing_records import LETTER, EmployeeRequestTestCase

REQUEST_DATE = "2026-12-10"


class CashAdvanceTestCase(EmployeeRequestTestCase):
	def setUp(self):
		super().setUp()
		self.staff = self.make_staff()
		self.user, self.employee = self.make_person("advance")

	def make_paid_request(self, amount, posting_date, request_type=CASH_ADVANCE, employee=None, docstatus=1):
		"""An old request with its Payment Entry. The entry is inserted directly: only its link and
		amount matter here, and a real Payment Entry needs accounts."""
		request = self.make_request(employee or self.employee, self.staff.hr, request_type)
		self.make_payment(request, amount, posting_date, employee, docstatus)
		return request

	def make_payment(self, request, amount, posting_date, employee=None, docstatus=1):
		payment = frappe.get_doc(
			{
				"doctype": "Payment Entry",
				"party_type": "Employee",
				"party": employee or self.employee,
				"paid_amount": amount,
				"posting_date": posting_date,
				"custom_employee_request": request,
				"docstatus": docstatus,
			}
		)
		payment.name = frappe.generate_hash(length=10)
		payment.db_insert()
		return payment

	def get_last_advance(self, **kwargs):
		return get_last_cash_advance_amount(self.employee, REQUEST_DATE, **kwargs)


class TestCashAdvance(CashAdvanceTestCase):
	def test_last_advance_is_the_latest_paid_in_3_months(self):
		self.make_paid_request(300, "2026-10-01")
		self.make_paid_request(500, "2026-11-20")

		self.assertEqual(self.get_last_advance(), 500)

	def test_last_advance_ignores_payments_older_than_3_months(self):
		self.make_paid_request(300, add_months(REQUEST_DATE, -4))

		self.assertEqual(self.get_last_advance(), 0)

	def test_last_advance_includes_the_boundary_day(self):
		self.make_paid_request(300, add_months(REQUEST_DATE, -3))

		self.assertEqual(self.get_last_advance(), 300)

	def test_last_advance_ignores_the_request_itself(self):
		request = self.make_paid_request(300, "2026-11-20")

		self.assertEqual(self.get_last_advance(exclude_request=request), 0)

	def test_last_advance_ignores_other_employees_cancelled_and_future_payments(self):
		_other_user, other_employee = self.make_person("someone")
		self.make_paid_request(100, "2026-11-20", employee=other_employee)
		self.make_paid_request(200, "2026-11-21", docstatus=2)
		self.make_paid_request(400, "2026-12-20")

		self.assertEqual(self.get_last_advance(), 0)

	def test_last_advance_ignores_other_request_types(self):
		self.make_paid_request(300, "2026-11-20", request_type=LETTER)

		self.assertEqual(self.get_last_advance(), 0)

	def test_new_cash_advance_request_gets_the_previous_advance_on_save(self):
		self.make_paid_request(300, "2026-11-20")

		request = self.make_request(self.employee, self.user, CASH_ADVANCE, request_date=REQUEST_DATE)

		self.assertEqual(frappe.db.get_value("Employee Request", request, "last_cash_advance"), 300)

	def test_other_request_types_have_no_last_advance(self):
		self.make_paid_request(300, "2026-11-20")

		request = self.make_request(self.employee, self.user, LETTER, request_date=REQUEST_DATE)

		self.assertEqual(frappe.db.get_value("Employee Request", request, "last_cash_advance"), 0)

	def test_get_last_cash_advance_needs_read_permission(self):
		nobody = "_test_er_nobody@example.com"
		self.users.append(nobody)
		frappe.get_doc(
			{"doctype": "User", "email": nobody, "first_name": "nobody", "send_welcome_email": 0}
		).insert()
		frappe.set_user(nobody)

		self.assertRaises(frappe.PermissionError, cash_advance.get_last_cash_advance, self.employee)


class TestCashAdvancePayment(CashAdvanceTestCase):
	def approve_request(self):
		request = self.make_request(self.employee, self.user, CASH_ADVANCE, request_date=REQUEST_DATE)
		for user, action in (
			(self.user, SEND),
			(self.staff.hr, APPROVE),
			(self.staff.accounts, APPROVE),
			(self.staff.dgm, SUBMIT_TO_GM),
			(self.staff.gm, APPROVE),
		):
			self.act(request, user, action)
		return request

	def make_pending_payment(self, request, amount=250):
		return frappe._dict(
			party_type="Employee", custom_employee_request=request, paid_amount=amount, name="PE-TEST-1"
		)

	def test_only_an_approved_request_can_be_paid(self):
		request = self.make_request(self.employee, self.user, CASH_ADVANCE)

		with self.assertRaises(frappe.ValidationError):
			cash_advance.update_employee_request_on_payment(self.make_pending_payment(request))

	def test_payment_sets_paid_and_its_amount_and_cancel_reverts(self):
		request = self.approve_request()
		payment = self.make_pending_payment(request, 250)

		cash_advance.update_employee_request_on_payment(payment)
		doc = frappe.get_doc("Employee Request", request)
		self.assertEqual((doc.status, doc.payment_entry, doc.last_cash_advance), (PAID, "PE-TEST-1", 250))

		cash_advance.reverse_employee_request_on_payment_cancel(payment)
		doc.reload()
		self.assertEqual((doc.status, doc.payment_entry, doc.last_cash_advance), (APPROVED, None, 0))

	def test_cancelling_another_payment_leaves_the_request_paid(self):
		request = self.approve_request()
		cash_advance.update_employee_request_on_payment(self.make_pending_payment(request))
		other = self.make_pending_payment(request)
		other.name = "PE-OTHER"

		cash_advance.reverse_employee_request_on_payment_cancel(other)

		self.assertEqual(frappe.db.get_value("Employee Request", request, "status"), PAID)

	def test_payment_of_another_party_type_is_ignored(self):
		payment = self.make_pending_payment("EMP-REQ-NONE")
		payment.party_type = "Supplier"

		cash_advance.update_employee_request_on_payment(payment)

	def test_cancel_waits_for_the_submitted_payment(self):
		request = self.approve_request()
		payment = self.make_payment(request, 250, REQUEST_DATE)
		frappe.db.set_value("Employee Request", request, {"status": PAID, "payment_entry": payment.name})

		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc("Employee Request", request).cancel()

		frappe.db.set_value("Payment Entry", payment.name, "docstatus", 2)
		frappe.get_doc("Employee Request", request).cancel()
		self.assertEqual(frappe.db.get_value("Employee Request", request, "status"), "Cancelled")

	def test_hooks_call_the_payment_handlers(self):
		hooks = frappe.get_hooks("doc_events")["Payment Entry"]

		self.assertIn(
			"sabaa.sabaa.doctype.employee_request.cash_advance.update_employee_request_on_payment",
			hooks["on_submit"],
		)
		self.assertIn(
			"sabaa.sabaa.doctype.employee_request.cash_advance.reverse_employee_request_on_payment_cancel",
			hooks["on_cancel"],
		)
