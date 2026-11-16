import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days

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
		self.assertIn("Row 1", str(frappe.local.message_log))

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
