import frappe
from frappe.tests.utils import FrappeTestCase
from van_sales.van_sales.api.orders import _build_doc_items

from sabaa.sabaa.promotion.tests.factories import (
	COMPANY,
	PRICE_LIST,
	get_customer,
	make_invoice,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)


def make_mobile_invoice(item_code: str, paid_qty: float, free_qty: float):
	"""A paid line and a free line, built and saved like van_sales.api.orders._create_sales_invoice."""
	parsed_items = [
		{"item_code": item_code, "qty": paid_qty, "uom": "Pcs", "rate": None, "discount_percentage": 0},
		{"item_code": item_code, "qty": free_qty, "uom": "Pcs", "rate": 0.0, "discount_percentage": 0},
	]
	invoice = frappe.get_doc(
		{
			"doctype": "Sales Invoice",
			"customer": get_customer(),
			"company": COMPANY,
			"selling_price_list": PRICE_LIST,
			"update_stock": 0,
			"items": _build_doc_items(parsed_items, None),
		}
	)
	invoice.run_method("set_missing_values")
	invoice.run_method("calculate_taxes_and_totals")
	invoice.insert()
	invoice.submit()
	invoice.reload()
	return invoice


class TestPromotionFreeLine(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_free_line")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_free_line"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 100}])

	def _qty_sold(self):
		return frappe.db.get_value("Sales Promotion Item", self.promo.items[0].name, "qty_sold")

	def test_free_line_stays_free_and_paid_line_gets_the_promotion_price(self):
		paid, free = make_mobile_invoice(self.item, 3, 3).items

		self.assertEqual(paid.rate, 9)
		self.assertEqual((free.rate, free.amount), (0, 0))
		self.assertFalse(free.pricing_rules)

	def test_free_line_does_not_count_toward_the_limit(self):
		make_mobile_invoice(self.item, 3, 3)

		self.assertEqual(self._qty_sold(), 3)

	def test_free_line_is_not_refused_when_only_the_paid_quantity_is_left(self):
		make_invoice(self.item, 95)

		make_mobile_invoice(self.item, 5, 3)

		self.assertEqual(self._qty_sold(), 100)
