# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from erpnext.stock.doctype.item.test_item import make_item
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, today

from sabaa.sabaa.report.salesperson_warehouse_stock.salesperson_warehouse_stock import (
	SETTINGS,
	VanSalesWarehouseNotSetError,
	execute,
)


class TestSalespersonWarehouseStock(FrappeTestCase):
	def setUp(self):
		# FrappeTestCase only rolls back at class teardown; the tests post real stock transactions.
		self._savepoint = "test_salesperson_warehouse_stock"
		frappe.db.savepoint(self._savepoint)
		self.addCleanup(lambda: frappe.db.rollback(save_point=self._savepoint))

		self.company = frappe.get_all("Company", pluck="name", limit=1)[0]
		van_group = self.make_warehouse("SWS Van Sales", is_group=1)
		self.van = self.make_warehouse("SWS Van A", parent_warehouse=van_group)
		self.empty_van = self.make_warehouse("SWS Van B", parent_warehouse=van_group)
		self.main_store = self.make_warehouse("SWS Main Store 102")
		frappe.db.set_single_value(SETTINGS, "van_sales_warehouse", van_group)

	def test_only_van_sales_warehouses_with_stock_are_shown(self):
		item = self.make_stock_item(has_batch_no=1)
		expired = self.make_batch(item, add_days(today(), -1))
		self.receive_old_stock(item, self.van, 10, expired)
		self.receive_old_stock(item, self.main_store, 5, expired)
		self.receive_old_stock(item, self.empty_van, 4, expired)
		self.move_stock("Material Issue", item, self.empty_van, 4, expired, add_days(today(), -5))

		rows = self.run_report(item)

		self.assertEqual([(row.salesperson_warehouse, row.qty) for row in rows], [(self.van, 10)])

	def test_only_expired_batches_are_shown(self):
		batch_item = self.make_stock_item(has_batch_no=1)
		expired = self.make_batch(batch_item, add_days(today(), -1))
		current = self.make_batch(batch_item, add_months(today(), 1))
		for batch in (expired, current):
			self.receive_old_stock(batch_item, self.van, 3, batch)
		plain_item = self.make_stock_item()
		self.move_stock("Material Receipt", plain_item, self.van, 3)

		rows = execute({"company": self.company, "item_code": [batch_item, plain_item]})[1]

		self.assertEqual([(row.batch, row.qty, row.is_expired) for row in rows], [(expired, 3, True)])

	def test_batch_filter(self):
		item = self.make_stock_item(has_batch_no=1)
		first = self.make_batch(item, add_days(today(), -1))
		second = self.make_batch(item, add_days(today(), -2))
		for batch in (first, second):
			self.receive_old_stock(item, self.van, 3, batch)

		rows = execute({"company": self.company, "item_code": [item], "batch_no": [second]})[1]

		self.assertEqual([row.batch for row in rows], [second])

	def test_newest_selling_price_is_used(self):
		item = self.make_stock_item(has_batch_no=1)
		expired = self.make_batch(item, add_days(today(), -1))
		self.receive_old_stock(item, self.van, 4, expired)
		self.make_item_price(item, 7, add_days(today(), -60))
		self.make_item_price(item, 9, add_days(today(), -5))

		row = self.run_report(item)[0]

		self.assertEqual((row.selling_rate, row.selling_value), (9, 36))

	def test_report_needs_the_van_sales_warehouse_setting(self):
		frappe.db.set_single_value(SETTINGS, "van_sales_warehouse", None)

		with self.assertRaises(VanSalesWarehouseNotSetError):
			execute({"company": self.company})

	def run_report(self, item: str):
		return execute({"company": self.company, "item_code": [item]})[1]

	def receive_old_stock(self, item: str, warehouse: str, qty: float, batch: str):
		# post before the batch expires, so the receipt is valid
		self.move_stock("Material Receipt", item, warehouse, qty, batch, add_days(today(), -10))

	def make_warehouse(self, warehouse_name: str, is_group: int = 0, parent_warehouse: str | None = None):
		return (
			frappe.get_doc(
				{
					"doctype": "Warehouse",
					"warehouse_name": warehouse_name,
					"company": self.company,
					"is_group": is_group,
					"parent_warehouse": parent_warehouse,
				}
			)
			.insert()
			.name
		)

	def make_stock_item(self, has_batch_no: int = 0) -> str:
		properties = {"is_stock_item": 1, "has_batch_no": has_batch_no, "has_expiry_date": has_batch_no}
		return make_item(properties=properties).name

	def make_batch(self, item: str, expiry_date) -> str:
		batch_id = frappe.generate_hash(length=10)
		batch = {"doctype": "Batch", "batch_id": batch_id, "item": item, "expiry_date": expiry_date}
		return frappe.get_doc(batch).insert().name

	def make_item_price(self, item: str, rate: float, valid_from):
		frappe.get_doc(
			{
				"doctype": "Item Price",
				"item_code": item,
				"price_list": frappe.db.get_single_value("Selling Settings", "selling_price_list"),
				"price_list_rate": rate,
				"valid_from": valid_from,
			}
		).insert()

	def move_stock(self, purpose: str, item: str, warehouse: str, qty: float, batch=None, posting_date=None):
		stock_entry = frappe.new_doc("Stock Entry")
		stock_entry.stock_entry_type = stock_entry.purpose = purpose
		stock_entry.company = self.company
		stock_entry.posting_date = posting_date or today()
		stock_entry.set_posting_time = 1
		warehouse_field = "t_warehouse" if purpose == "Material Receipt" else "s_warehouse"
		stock_entry.append(
			"items",
			{
				"item_code": item,
				warehouse_field: warehouse,
				"qty": qty,
				"basic_rate": 5,
				"batch_no": batch,
				"use_serial_batch_fields": 1 if batch else 0,
			},
		)
		stock_entry.insert()
		stock_entry.submit()
