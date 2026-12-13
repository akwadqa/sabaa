from unittest.mock import call, patch

import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion import STATUS_CANCELLED, PromotionLimitError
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

LOCK_CONFLICT_MESSAGE = (
	"Another sale of this promotion is being saved at the same time. Send the order again."
)


class TestPromotionBlock(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_block")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_block"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 100}])

	def _qty_sold(self, row_name=None):
		return frappe.db.get_value("Sales Promotion Item", row_name or self.promo.items[0].name, "qty_sold")

	def test_sale_over_remaining_is_refused_with_remaining_in_message(self):
		make_invoice(self.item, 95)
		with self.assertRaisesRegex(PromotionLimitError, "Only 5"):
			make_invoice(self.item, 10)

	def test_sale_equal_to_remaining_is_allowed(self):
		make_invoice(self.item, 95)
		make_invoice(self.item, 5)
		self.assertEqual(self._qty_sold(), 100)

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

	def test_invoice_from_counted_sales_order_is_not_blocked(self):
		order = make_sales_order(self.item, 60)
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		invoice.submit()
		self.assertEqual(self._qty_sold(), 60)

	def _make_draft_under_original_and_amended_rule(self, qty):
		make_invoice(self.item, 90)
		original_rule = self.promo.items[0].pricing_rule
		self.promo.reload()
		self.promo.cancel()
		amended = frappe.copy_doc(self.promo)
		amended.docstatus = 0
		amended.amended_from = self.promo.name
		amended.name = f"{self.promo.name}-1"
		amended.insert()
		amended.submit()
		self.assertEqual(self._qty_sold(amended.items[0].name), 90)

		invoice = make_invoice(self.item, qty, submit=False)
		invoice.append("items", {"item_code": self.item, "qty": qty, "uom": "Pcs"})
		invoice.items[0].pricing_rules = frappe.as_json([original_rule])
		invoice.items[1].pricing_rules = frappe.as_json([amended.items[0].pricing_rule])
		return invoice

	def test_rows_under_original_and_amended_rule_are_summed(self):
		invoice = self._make_draft_under_original_and_amended_rule(6)
		with self.assertRaisesRegex(PromotionLimitError, "Only 10"):
			block_over_limit(invoice)

	def test_rows_under_original_and_amended_rule_within_remaining_are_allowed(self):
		block_over_limit(self._make_draft_under_original_and_amended_rule(5))

	def test_lock_conflict_asks_to_send_again(self):
		def open_row(rule, for_update=False):
			if for_update:
				raise frappe.QueryDeadlockError
			return PromotionRow(rule)

		invoice = make_invoice(self.item, 5, submit=False)
		with patch("sabaa.sabaa.promotion.transactions.PromotionRow", side_effect=open_row):
			with self.assertRaisesRegex(PromotionLimitError, LOCK_CONFLICT_MESSAGE):
				block_over_limit(invoice)

	def test_promotion_ended_after_guard_asks_to_send_again(self):
		invoice = make_invoice(self.item, 5, submit=False)
		self.assertTrue(invoice.items[0].pricing_rules)
		frappe.db.set_value("Sales Promotion", self.promo.name, "status", STATUS_CANCELLED)
		with self.assertRaisesRegex(PromotionLimitError, LOCK_CONFLICT_MESSAGE):
			block_over_limit(invoice)
