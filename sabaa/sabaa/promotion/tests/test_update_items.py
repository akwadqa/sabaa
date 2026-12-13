import frappe
from erpnext.controllers.accounts_controller import update_child_qty_rate
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion import PromotionLimitError
from sabaa.sabaa.promotion.tests.factories import (
	make_sales_order,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)


class TestUpdateItemsOnPromotionRows(FrappeTestCase):
	"""ERPNext "Update Items" on a submitted Sales Order skips the block and the count."""

	def setUp(self):
		frappe.db.savepoint("test_update_items")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_update_items"))
		self.promo_item = make_test_item()
		self.plain_item = make_test_item()
		for item in (self.promo_item, self.plain_item):
			set_item_price(item, 10)
		self.promo = make_sales_promotion([{"item_code": self.promo_item, "discount_percentage": 10}])
		self.order = make_sales_order(self.promo_item, 5)
		self.order.reload()

	def add_plain_row(self):
		order = make_sales_order(self.promo_item, 5, submit=False)
		order.append("items", {"item_code": self.plain_item, "qty": 3, "uom": "Pcs"})
		order.save()
		order.submit()
		return order

	def update_items(self, order, rows):
		trans_items = [
			{
				"docname": row.name,
				"item_code": row.item_code,
				"qty": qty,
				"rate": row.rate,
				"uom": row.uom,
				"conversion_factor": row.conversion_factor,
				"delivery_date": str(row.delivery_date),
			}
			for row, qty in rows
		]
		update_child_qty_rate("Sales Order", frappe.as_json(trans_items), order.name)

	def test_qty_change_on_promotion_row_is_refused(self):
		row = self.order.items[0]
		self.assertIn(self.promo.items[0].pricing_rule, row.pricing_rules)
		with self.assertRaises(PromotionLimitError):
			self.update_items(self.order, [(row, 8)])

	def test_removing_promotion_row_is_refused(self):
		order = self.add_plain_row()
		with self.assertRaises(PromotionLimitError):
			self.update_items(order, [(order.items[1], 3)])

	def test_qty_change_on_plain_row_works(self):
		order = self.add_plain_row()
		promo_row, plain_row = order.items
		self.assertFalse(plain_row.pricing_rules)
		self.update_items(order, [(promo_row, promo_row.qty), (plain_row, 6)])
		self.assertEqual(frappe.db.get_value("Sales Order Item", plain_row.name, "qty"), 6)
