import frappe
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion.tests.factories import (
	make_invoice,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)


class TestPromotionPriceFlag(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_price_flag")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_price_flag"))
		self.item = make_test_item()
		set_item_price(self.item, 10)

	def test_promotion_row_does_not_set_flag(self):
		make_sales_promotion([{"item_code": self.item}])
		self.assertEqual(make_invoice(self.item, 5, submit=False).under_price_list_rate_detected, 0)

	def test_manual_discount_still_sets_flag(self):
		invoice = make_invoice(self.item, 5, submit=False)
		invoice.items[0].rate = 8
		invoice.save()
		self.assertEqual(invoice.under_price_list_rate_detected, 1)

	def test_manual_discount_on_other_row_sets_flag_next_to_promotion_row(self):
		other = make_test_item()
		set_item_price(other, 10)
		make_sales_promotion([{"item_code": self.item}])
		invoice = make_invoice(self.item, 5, submit=False)
		invoice.append("items", {"item_code": other, "qty": 1, "uom": "Pcs", "rate": 8})
		invoice.save()
		self.assertEqual(invoice.under_price_list_rate_detected, 1)
