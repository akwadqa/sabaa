from unittest.mock import call, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion import PromotionLimitError
from sabaa.sabaa.promotion.counter import PromotionRow
from sabaa.sabaa.promotion.tests.factories import (
	make_invoice,
	make_return,
	make_sales_order,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)
from sabaa.sabaa.promotion.transactions import block_over_limit


class TestPromotionBlock(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_block")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_block"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 100}])

	def test_sale_over_remaining_is_refused_with_remaining_in_message(self):
		make_invoice(self.item, 95)
		with self.assertRaisesRegex(PromotionLimitError, "Only 5"):
			make_invoice(self.item, 10)

	def test_sale_equal_to_remaining_is_allowed(self):
		make_invoice(self.item, 95)
		make_invoice(self.item, 5)
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", self.promo.items[0].name, "qty_sold"), 100)

	def test_rows_of_same_rule_in_one_document_are_summed(self):
		make_invoice(self.item, 95)
		invoice = make_invoice(self.item, 3, submit=False)
		invoice.append("items", {"item_code": self.item, "qty": 3, "uom": "Pcs"})
		invoice.save()
		with self.assertRaises(PromotionLimitError):
			invoice.submit()

	def test_sales_order_is_blocked_too(self):
		make_invoice(self.item, 95)
		with self.assertRaises(PromotionLimitError):
			make_sales_order(self.item, 10)

	def test_return_is_never_blocked(self):
		invoice = make_invoice(self.item, 100)
		make_return(invoice, 10)

	def test_block_uses_locked_count(self):
		invoice = make_invoice(self.item, 5, submit=False)
		with patch("sabaa.sabaa.promotion.transactions.PromotionRow", wraps=PromotionRow) as row_cls:
			block_over_limit(invoice)
		live_rule = self.promo.items[0].pricing_rule
		self.assertIn(call(live_rule, for_update=True), row_cls.call_args_list)
