# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from erpnext.accounts.doctype.sales_invoice.test_sales_invoice import create_sales_invoice
from erpnext.stock.doctype.item.test_item import make_item
from frappe.tests.utils import FrappeTestCase
from frappe.utils import today

from sabaa.sabaa.report.saba_sales_register.saba_sales_register import execute

CUSTOMER = "_Test SSR Customer"
CUSTOMER_GROUP = "_Test SSR Customers"


class TestSabaSalesRegister(FrappeTestCase):
	def setUp(self):
		# FrappeTestCase only rolls back at class teardown; each test posts real
		# invoices against the live company, so a savepoint isolates them.
		frappe.db.savepoint("test_saba_sales_register")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_saba_sales_register"))

		self.company = "Saba Trading Group"
		self.posting_date = today()
		frappe.get_doc(
			{
				"doctype": "Customer Group",
				"customer_group_name": CUSTOMER_GROUP,
				"parent_customer_group": "All Customer Groups",
			}
		).insert()
		self.customer = (
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": CUSTOMER,
					"customer_type": "Company",
					"customer_group": CUSTOMER_GROUP,
				}
			)
			.insert()
			.name
		)
		self.warehouse = frappe.get_all(
			"Warehouse", filters={"company": self.company, "is_group": 0}, limit=1
		)[0].name
		self.item = make_item("_Test SSR Item", {"item_group": "Canned Food", "is_stock_item": 0}).name

		self.driver_one = self._make_driver("_Test SSR Driver One")
		self.driver_two = self._make_driver("_Test SSR Driver Two")
		self.driver_three = self._make_driver("_Test SSR Driver Three")

		self.invoice_one = self._make_invoice(rate=100, driver=self.driver_one)
		self.invoice_two = self._make_invoice(rate=200, driver=self.driver_two)
		self.invoice_without_driver = self._make_invoice(rate=300, driver=None)

	def _make_driver(self, full_name):
		return frappe.get_doc({"doctype": "Driver", "full_name": full_name, "status": "Active"}).insert().name

	def _make_invoice(self, rate, driver):
		company = frappe.get_cached_doc("Company", self.company)
		invoice = create_sales_invoice(
			company=self.company,
			customer=self.customer,
			item_code=self.item,
			qty=1,
			rate=rate,
			warehouse=self.warehouse,
			currency=company.default_currency,
			debit_to=company.default_receivable_account,
			income_account=company.default_income_account,
			expense_account=company.default_expense_account,
			cost_center=company.cost_center,
			do_not_save=1,
		)
		# The site default customer_group ("All Customer Groups") is pre-filled on
		# server-created docs; the desk form replaces it with the customer's group.
		invoice.customer_group = CUSTOMER_GROUP
		invoice.driver = driver
		invoice.insert()
		invoice.submit()
		return invoice.name

	def _run(self, **filters):
		_, data, *_ = execute(
			frappe._dict(
				{
					"from_date": self.posting_date,
					"to_date": self.posting_date,
					"company": self.company,
					"customer": self.customer,
					**filters,
				}
			)
		)
		# voucher_no is an HTML link: "<a href='...'>SINV-0001</a>"
		return {row["voucher_no"].split(">")[1].split("<")[0] for row in data}

	def test_without_driver_filter_shows_all_invoices(self):
		self.assertEqual(self._run(), {self.invoice_one, self.invoice_two, self.invoice_without_driver})

	def test_driver_filter_shows_only_invoices_of_that_driver(self):
		self.assertEqual(self._run(driver=[self.driver_one]), {self.invoice_one})

	def test_driver_filter_with_several_drivers(self):
		self.assertEqual(
			self._run(driver=[self.driver_one, self.driver_two]), {self.invoice_one, self.invoice_two}
		)

	def test_driver_filter_with_no_matching_invoices(self):
		self.assertEqual(self._run(driver=[self.driver_three]), set())
