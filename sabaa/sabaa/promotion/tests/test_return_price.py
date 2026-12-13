import frappe
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion.tests.factories import (
	make_invoice,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)


def make_mobile_return(invoice, qty: float):
	"""A linked return built like the van_sales Mobile API: rate copied, no pricing rules."""
	original = invoice.items[0]
	credit_note = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"is_return": 1,
			"return_against": invoice.name,
			"company": invoice.company,
			"customer": invoice.customer,
			"currency": invoice.currency,
			"selling_price_list": invoice.selling_price_list,
			"update_stock": 0,
			"items": [
				{
					"item_code": original.item_code,
					"qty": -qty,
					"rate": original.rate,
					"uom": original.uom,
					"sales_invoice_item": original.name,
				}
			],
		}
	)
	credit_note.insert()
	credit_note.submit()
	return credit_note


class TestReturnKeepsOriginalPrice(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_return_price")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_return_price"))
		self.item = make_test_item()
		set_item_price(self.item, 10)

	def test_promotion_started_after_sale_does_not_reprice_refund(self):
		invoice = make_invoice(self.item, 5)
		make_sales_promotion([{"item_code": self.item, "discount_percentage": 10}])
		credit_note = make_mobile_return(invoice, 2)
		self.assertTrue(credit_note.ignore_pricing_rule)
		self.assertEqual(credit_note.items[0].rate, 10)
		self.assertFalse(credit_note.items[0].pricing_rules)

	def test_return_of_promotion_sale_keeps_rate_and_lowers_count(self):
		promo = make_sales_promotion([{"item_code": self.item, "discount_percentage": 10}])
		invoice = make_invoice(self.item, 5)
		self.assertEqual(invoice.items[0].rate, 9)
		credit_note = make_mobile_return(invoice, 2)
		self.assertTrue(credit_note.ignore_pricing_rule)
		self.assertEqual(credit_note.items[0].rate, 9)
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", promo.items[0].name, "qty_sold"), 3)
