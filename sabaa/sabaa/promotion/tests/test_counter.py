from unittest.mock import patch

import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion import STATUS_ACTIVE, STATUS_QTY_REACHED, PromotionLimitError
from sabaa.sabaa.promotion.counter import PromotionRow
from sabaa.sabaa.promotion.tests.factories import (
	make_invoice,
	make_return,
	make_sales_order,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)
from sabaa.sabaa.promotion.transactions import update_promotion_counts


class TestPromotionCounter(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_counter")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_counter"))
		self.item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])
		set_item_price(self.item, 10)
		set_item_price(self.item, 240, uom="Ctn")
		self.promo = make_sales_promotion(
			[
				{"item_code": self.item, "qty_limit": 100},
				{"item_code": self.item, "uom": "Ctn", "qty_limit": 10},
			]
		)

	def _row(self, idx=0):
		return frappe.db.get_value(
			"Sales Promotion Item",
			self.promo.items[idx].name,
			["qty_sold", "is_limit_reached"],
			as_dict=True,
		)

	def _status(self):
		return frappe.db.get_value("Sales Promotion", self.promo.name, "status")

	def _is_rule_disabled(self, idx):
		return frappe.db.get_value("Pricing Rule", self.promo.items[idx].pricing_rule, "disable")

	def test_submit_counts_on_matching_uom_row_only(self):
		make_invoice(self.item, 30)
		make_invoice(self.item, 2, uom="Ctn")
		self.assertEqual((self._row(0).qty_sold, self._row(1).qty_sold), (30, 2))

	def test_cancel_subtracts(self):
		make_invoice(self.item, 30).cancel()
		self.assertEqual(self._row(0).qty_sold, 0)

	def test_row_reaching_limit_disables_its_rule_only(self):
		make_invoice(self.item, 100)
		self.assertEqual(self._row(0).is_limit_reached, 1)
		self.assertEqual(self._is_rule_disabled(0), 1)
		self.assertEqual(self._is_rule_disabled(1), 0)
		self.assertEqual(self._status(), STATUS_ACTIVE)

	def test_all_rows_reached_ends_promotion(self):
		make_invoice(self.item, 100)
		make_invoice(self.item, 10, uom="Ctn")
		self.assertEqual(self._status(), STATUS_QTY_REACHED)
		self.assertIsNotNone(frappe.db.get_value("Sales Promotion", self.promo.name, "ended_on"))

	def test_next_sale_after_row_end_has_normal_price(self):
		make_invoice(self.item, 100)
		self.assertFalse(make_invoice(self.item, 5).items[0].pricing_rules)

	def test_sales_order_counts(self):
		make_sales_order(self.item, 20)
		self.assertEqual(self._row(0).qty_sold, 20)

	def test_invoice_from_sales_order_is_not_counted_again(self):
		order = make_sales_order(self.item, 20)
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		invoice.submit()
		self.assertEqual(self._row(0).qty_sold, 20)

	def test_linked_return_lowers_count(self):
		invoice = make_invoice(self.item, 30)
		make_return(invoice, 10)
		self.assertEqual(self._row(0).qty_sold, 20)

	def test_return_of_invoice_made_from_order_lowers_count(self):
		order = make_sales_order(self.item, 20)
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		invoice.submit()
		make_return(invoice, 5)
		self.assertEqual(self._row(0).qty_sold, 15)

	def _amend(self, promo=None, suffix=1):
		promo = promo or self.promo
		promo.reload()
		if promo.docstatus == 1:
			promo.cancel()
		amended = frappe.copy_doc(promo)
		amended.docstatus = 0
		amended.amended_from = promo.name
		amended.name = f"{self.promo.name}-{suffix}"
		amended.insert()
		amended.submit()
		return amended

	def test_cancel_under_original_recounts_amended_row(self):
		invoice = make_invoice(self.item, 30)
		amended = self._amend()
		invoice.cancel()
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", amended.items[0].name, "qty_sold"), 0)

	def test_cancel_under_original_recounts_row_of_second_amendment(self):
		invoice = make_invoice(self.item, 30)
		first = self._amend()
		second = self._amend(first, suffix=2)
		invoice.cancel()
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", second.items[0].name, "qty_sold"), 0)

	def test_cancel_under_original_reopens_amended_promotion(self):
		old_invoice = make_invoice(self.item, 60)
		amended = self._amend()
		make_invoice(self.item, 40)
		make_invoice(self.item, 10, uom="Ctn")
		self.assertEqual(frappe.db.get_value("Sales Promotion", amended.name, "status"), STATUS_QTY_REACHED)
		old_invoice.cancel()
		self.assertEqual(frappe.db.get_value("Sales Promotion", amended.name, "status"), STATUS_ACTIVE)
		rule = amended.items[0].pricing_rule
		self.assertEqual(frappe.db.get_value("Pricing Rule", rule, "disable"), 0)

	def test_linked_return_reopens_promotion(self):
		invoice = make_invoice(self.item, 100)
		make_invoice(self.item, 10, uom="Ctn")
		make_return(invoice, 5)
		self.assertEqual(self._status(), STATUS_ACTIVE)
		self.assertEqual(self._is_rule_disabled(0), 0)

	def test_standalone_return_is_ignored(self):
		make_invoice(self.item, 30)
		make_return(make_invoice(self.item, 1), 1, linked=False)
		self.assertEqual(self._row(0).qty_sold, 31)

	def test_draft_does_not_count(self):
		make_invoice(self.item, 30, submit=False)
		self.assertEqual(self._row(0).qty_sold, 0)

	def test_submit_and_cancel_change_locked_count_by_document_qty(self):
		invoice = make_invoice(self.item, 30)
		# stands in for a sale that another transaction committed: a snapshot recount would not see it
		frappe.db.set_value("Sales Promotion Item", self.promo.items[0].name, "qty_sold", 50)
		make_invoice(self.item, 5)
		self.assertEqual(self._row(0).qty_sold, 55)
		invoice.cancel()
		self.assertEqual(self._row(0).qty_sold, 25)

	def test_amended_promotion_submit_recounts_from_rows(self):
		make_invoice(self.item, 30)
		frappe.db.set_value("Sales Promotion Item", self.promo.items[0].name, "qty_sold", 90)
		amended = self._amend()
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", amended.items[0].name, "qty_sold"), 30)

	def test_cancel_of_first_of_two_invoices_keeps_second(self):
		first = make_invoice(self.item, 30)
		make_invoice(self.item, 20)
		first.cancel()
		self.assertEqual(self._row(0).qty_sold, 20)

	def test_cancel_of_linked_return_restores_count(self):
		invoice = make_invoice(self.item, 30)
		make_return(invoice, 10).cancel()
		self.assertEqual(self._row(0).qty_sold, 30)

	def test_lock_conflict_while_counting_asks_to_send_again(self):
		invoice = make_invoice(self.item, 5, submit=False)
		with patch.object(PromotionRow, "add_sold_qty", side_effect=frappe.QueryDeadlockError):
			with self.assertRaisesRegex(PromotionLimitError, "Another sale of this promotion is being saved"):
				update_promotion_counts(invoice)

	def test_amended_promotion_keeps_counting(self):
		make_invoice(self.item, 30)
		amended = self._amend()
		first_row = amended.items[0].name
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", first_row, "qty_sold"), 30)
		make_invoice(self.item, 5)
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", first_row, "qty_sold"), 35)

	def test_plain_rule_is_ignored(self):
		other = make_test_item()
		set_item_price(other, 10)
		frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "Plain",
				"apply_on": "Item Code",
				"items": [{"item_code": other}],
				"selling": 1,
				"company": "Saba Trading Group",
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 5,
			}
		).insert()
		make_invoice(other, 500)
		self.assertEqual(self._row(0).qty_sold, 0)
