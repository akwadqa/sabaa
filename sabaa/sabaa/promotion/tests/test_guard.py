import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days

from sabaa.sabaa.promotion import PromotionLimitError
from sabaa.sabaa.promotion.tests.factories import (
	make_invoice,
	make_sales_order,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)


class TestPromotionGuard(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_guard")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_guard"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 10}])

	def test_draft_submitted_after_row_end_uses_normal_price(self):
		draft = make_invoice(self.item, 5, submit=False)
		self.assertEqual(draft.items[0].rate, 9)
		make_invoice(self.item, 10)
		draft.reload()
		draft.submit()
		self.assertEqual((draft.items[0].rate, draft.items[0].discount_percentage), (10, 0))
		self.assertFalse(draft.items[0].pricing_rules)

	def test_draft_dated_after_end_date_uses_normal_price(self):
		draft = make_invoice(self.item, 5, submit=False)
		draft.set_posting_time = 1
		draft.posting_date = add_days(self.promo.valid_upto, 1)
		draft.save()
		self.assertEqual(draft.items[0].rate, 10)

	def test_sales_order_draft_is_guarded(self):
		order = make_sales_order(self.item, 5, submit=False)
		self.promo.cancel()
		order.reload()
		order.save()
		self.assertEqual(order.items[0].rate, 10)

	def test_user_sees_message_with_row(self):
		draft = make_invoice(self.item, 5, submit=False)
		self.promo.cancel()
		draft.reload()
		frappe.clear_messages()
		draft.save()
		self.assertIn(
			f"Row 1 ({self.item}): the promotion has ended for this row.", str(frappe.local.message_log)
		)

	def test_active_row_untouched(self):
		draft = make_invoice(self.item, 5, submit=False)
		draft.save()
		self.assertEqual(draft.items[0].rate, 9)

	def test_plain_rule_untouched(self):
		other = make_test_item()
		set_item_price(other, 10)
		plain = frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "Plain",
				"apply_on": "Item Code",
				"items": [{"item_code": other}],
				"selling": 1,
				"company": "Saba Trading Group",
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 10,
			}
		).insert()
		draft = make_invoice(other, 5, submit=False)
		frappe.db.set_value("Pricing Rule", plain.name, "disable", 1)
		draft.save()
		self.assertIn(plain.name, draft.items[0].pricing_rules)

	def test_invoice_made_from_order_keeps_promotion_rate(self):
		order = make_sales_order(self.item, 5)
		self.assertEqual(order.items[0].rate, 9)
		invoice = make_sales_invoice(order.name)
		invoice.insert()
		self.promo.cancel()
		invoice.reload()
		invoice.save()
		self.assertEqual(invoice.items[0].rate, 9)
		self.assertTrue(invoice.items[0].pricing_rules)

	def test_rate_promotion_row_returns_to_price_list_rate(self):
		item = make_test_item()
		set_item_price(item, 10)
		promo = make_sales_promotion([{"item_code": item, "rate_or_discount": "Rate", "rate": 7}])
		draft = make_invoice(item, 5, submit=False)
		self.assertEqual(draft.items[0].rate, 7)
		promo.cancel()
		draft.reload()
		draft.submit()
		self.assertEqual((draft.items[0].price_list_rate, draft.items[0].rate), (10, 10))
		self.assertFalse(draft.items[0].pricing_rules)
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", promo.items[0].name, "qty_sold"), 0)

	def test_rate_promotion_row_without_item_price_is_refused(self):
		item = make_test_item()
		promo = make_sales_promotion([{"item_code": item, "rate_or_discount": "Rate", "rate": 7}])
		draft = make_invoice(item, 5, submit=False)
		self.assertEqual(draft.items[0].rate, 7)
		promo.cancel()
		draft.reload()
		with self.assertRaisesRegex(PromotionLimitError, "has no price in price list"):
			draft.save()

	def test_rate_refusal_tells_user_to_add_price_or_readd_row(self):
		item = make_test_item()
		promo = make_sales_promotion([{"item_code": item, "rate_or_discount": "Rate", "rate": 7}])
		draft = make_invoice(item, 5, submit=False)
		promo.cancel()
		draft.reload()
		with self.assertRaisesRegex(PromotionLimitError, "remove the row and add it again"):
			draft.save()

	def test_discount_row_with_typed_price_saves_without_item_price(self):
		item = make_test_item()
		promo = make_sales_promotion([{"item_code": item}])
		draft = make_invoice(item, 5, submit=False, selling_price_list="Cash Market")
		draft.items[0].price_list_rate = 12
		draft.save()
		promo.cancel()
		draft.reload()
		draft.save()
		self.assertEqual((draft.items[0].price_list_rate, draft.items[0].rate), (12, 12))
		self.assertFalse(draft.items[0].pricing_rules)

	def test_rate_row_uses_default_price_list_when_fallback_is_on(self):
		item = make_test_item()
		set_item_price(item, 10)
		promo = make_sales_promotion([{"item_code": item, "rate_or_discount": "Rate", "rate": 7}])
		draft = make_invoice(item, 5, submit=False, selling_price_list="Cash Market")
		self.assertEqual(draft.items[0].rate, 7)
		promo.cancel()
		draft.reload()
		frappe.db.set_single_value("Selling Settings", "selling_price_list", "Standard Selling (Ministry)")
		frappe.db.set_single_value("Selling Settings", "fallback_to_default_price_list", 1)
		draft.save()
		self.assertEqual((draft.items[0].price_list_rate, draft.items[0].rate), (10, 10))

	def test_rate_row_without_fallback_ignores_default_price_list(self):
		item = make_test_item()
		set_item_price(item, 10)
		promo = make_sales_promotion([{"item_code": item, "rate_or_discount": "Rate", "rate": 7}])
		draft = make_invoice(item, 5, submit=False, selling_price_list="Cash Market")
		promo.cancel()
		draft.reload()
		frappe.db.set_single_value("Selling Settings", "fallback_to_default_price_list", 0)
		with self.assertRaisesRegex(PromotionLimitError, "Cash Market"):
			draft.save()

	def test_draft_moves_to_amended_promotion(self):
		draft = make_invoice(self.item, 5, submit=False)
		self.assertEqual(draft.items[0].rate, 9)
		self.promo.cancel()
		amended = frappe.copy_doc(self.promo)
		amended.docstatus = 0
		amended.amended_from = self.promo.name
		amended.name = f"{self.promo.name}-1"
		amended.items[0].discount_percentage = 20
		amended.insert()
		amended.submit()
		draft.reload()
		draft.submit()
		rule = amended.items[0].pricing_rule
		self.assertEqual(draft.items[0].rate, 8)
		self.assertIn(rule, draft.items[0].pricing_rules)
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", amended.items[0].name, "qty_sold"), 5)
