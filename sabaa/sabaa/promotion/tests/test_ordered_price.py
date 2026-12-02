import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note, make_sales_invoice
from erpnext.stock.doctype.delivery_note.delivery_note import make_sales_invoice as make_dn_invoice
from erpnext.stock.doctype.stock_entry.stock_entry_utils import make_stock_entry
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion.tests.factories import (
	COMPANY,
	make_sales_order,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)
from sabaa.sabaa.promotion.transactions import keep_ordered_promotion_price


class TestOrderedPromotionPrice(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_ordered_price")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_ordered_price"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "discount_percentage": 10}])

	def make_ended_order(self):
		order = make_sales_order(self.item, 5)
		self.promo.reload()
		self.promo.cancel()
		return order

	def test_invoice_made_after_end_keeps_ordered_price(self):
		order = self.make_ended_order()
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		invoice.submit()
		row = invoice.items[0]
		self.assertEqual(row.rate, 9)
		self.assertIn(self.promo.items[0].pricing_rule, row.pricing_rules)
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", self.promo.items[0].name, "qty_sold"), 5)

	def test_delivery_note_and_its_invoice_keep_ordered_price(self):
		order = self.make_ended_order()
		# stock must exist before the note takes its posting time
		make_stock_entry(item_code=self.item, target=order.set_warehouse, qty=10, rate=5)
		note = frappe.get_doc(make_delivery_note(order.name))
		# van_sales requires a driver on a Delivery Note
		note.driver = frappe.db.get_value("Driver", {}, "name", order_by="name")
		note.insert()
		self.assertEqual(note.items[0].rate, 9)
		self.assertIn(self.promo.items[0].pricing_rule, note.items[0].pricing_rules)

		note.submit()
		invoice = frappe.get_doc(make_dn_invoice(note.name))
		invoice.insert()
		self.assertEqual(invoice.items[0].rate, 9)

	def test_user_edit_after_restore_is_kept(self):
		order = self.make_ended_order()
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		# ERPNext applies the rules of a row again on every save: ignoring them is how a user sets a price
		invoice.ignore_pricing_rule = 1
		invoice.save()
		invoice.items[0].rate = 9.5
		invoice.save()
		self.assertEqual(invoice.items[0].rate, 9.5)

	def test_plain_rule_is_left_to_erpnext(self):
		other = make_test_item()
		set_item_price(other, 10)
		plain = frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "Plain",
				"apply_on": "Item Code",
				"items": [{"item_code": other}],
				"selling": 1,
				"company": COMPANY,
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 10,
			}
		).insert()
		order = make_sales_order(other, 5)
		frappe.db.set_value("Pricing Rule", plain.name, "disable", 1)
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		self.assertNotIn(plain.name, invoice.items[0].pricing_rules or "")

	def test_changed_uom_is_not_restored(self):
		item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])
		set_item_price(item, 10)
		set_item_price(item, 200, uom="Ctn")
		promo = make_sales_promotion([{"item_code": item, "discount_percentage": 10}])
		order = make_sales_order(item, 5)
		promo.reload()
		promo.cancel()
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		self.assertEqual(invoice.items[0].rate, 9)

		# ERPNext refuses to save this change later (validate_with_previous_doc), so call the hook alone
		row = invoice.items[0]
		row.update({"uom": "Ctn", "conversion_factor": 24, "pricing_rules": "", "rate": 200})
		row.price_list_rate = 200
		keep_ordered_promotion_price(invoice)
		self.assertFalse(row.pricing_rules)
		self.assertEqual(row.rate, 200)

	def test_plain_rule_of_the_order_row_is_not_restored(self):
		order = make_sales_order(self.item, 5)
		plain = frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "Plain",
				"apply_on": "Item Code",
				"items": [{"item_code": self.item}],
				"selling": 1,
				"company": COMPANY,
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 5,
				"disable": 1,
			}
		).insert()
		promotion_rule = self.promo.items[0].pricing_rule
		frappe.db.set_value(
			"Sales Order Item",
			order.items[0].name,
			"pricing_rules",
			frappe.as_json([promotion_rule, plain.name]),
		)
		self.promo.reload()
		self.promo.cancel()
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		rules = invoice.items[0].pricing_rules or ""
		self.assertIn(promotion_rule, rules)
		self.assertNotIn(plain.name, rules)


class TestOrderedNormalPrice(FrappeTestCase):
	"""An order placed at the normal price keeps it when a promotion starts before it is invoiced."""

	def setUp(self):
		frappe.db.savepoint("test_ordered_normal_price")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_ordered_normal_price"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.order = make_sales_order(self.item, 5)
		self.promo = make_sales_promotion([{"item_code": self.item, "discount_percentage": 10}])

	def assert_normal_price(self, row):
		self.assertEqual(row.rate, 10)
		self.assertNotIn(self.promo.items[0].pricing_rule, row.pricing_rules or "")

	def get_qty_sold(self):
		return frappe.db.get_value("Sales Promotion Item", self.promo.items[0].name, "qty_sold")

	def test_invoice_made_during_promotion_keeps_order_price(self):
		invoice = frappe.get_doc(make_sales_invoice(self.order.name))
		invoice.insert()
		self.assert_normal_price(invoice.items[0])
		self.assertFalse(
			[d for d in invoice.pricing_rules if d.pricing_rule == self.promo.items[0].pricing_rule]
		)

		invoice.save()
		self.assert_normal_price(invoice.items[0])
		invoice.submit()
		self.assert_normal_price(invoice.items[0])
		self.assertEqual(self.get_qty_sold(), 0)

	def test_delivery_note_made_during_promotion_keeps_order_price(self):
		make_stock_entry(item_code=self.item, target=self.order.set_warehouse, qty=10, rate=5)
		note = frappe.get_doc(make_delivery_note(self.order.name))
		note.driver = frappe.db.get_value("Driver", {}, "name", order_by="name")
		note.insert()
		self.assert_normal_price(note.items[0])
		self.assertEqual(note.items[0].rate, 10)
