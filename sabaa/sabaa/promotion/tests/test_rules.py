# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, today

from sabaa.sabaa.promotion import PromotionSetupError
from sabaa.sabaa.promotion.tests.factories import COMPANY, PRICE_LIST, make_sales_promotion, make_test_item


class TestPromotionRules(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_rules")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_rules"))
		self.item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])

	def get_rule_value(self, promo, fieldname, idx=0):
		return frappe.db.get_value("Pricing Rule", promo.items[idx].pricing_rule, fieldname)

	def test_submit_creates_one_rule_per_row(self):
		promo = make_sales_promotion(
			[
				{"item_code": self.item, "rate_or_discount": "Rate", "rate": 8},
				{"item_code": self.item, "uom": "Ctn", "discount_percentage": 5},
			]
		)
		first = frappe.get_doc("Pricing Rule", promo.items[0].pricing_rule)
		self.assertEqual((first.sales_promotion, first.rate_or_discount, first.rate), (promo.name, "Rate", 8))
		self.assertEqual((first.items[0].item_code, first.items[0].uom), (self.item, "Pcs"))
		self.assertEqual(
			(first.valid_from, first.valid_upto), (getdate(promo.valid_from), getdate(promo.valid_upto))
		)
		self.assertEqual(first.disable, 0)
		second = frappe.get_doc("Pricing Rule", promo.items[1].pricing_rule)
		self.assertEqual((second.items[0].uom, second.discount_percentage), ("Ctn", 5))

	def test_cancel_disables_rules(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		promo.cancel()
		self.assertEqual(self.get_rule_value(promo, "disable"), 1)
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), "Cancelled")

	def test_raising_days_moves_rule_end_date(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from=today())
		promo.promotion_days = 10
		promo.save()
		self.assertEqual(str(self.get_rule_value(promo, "valid_upto")), str(add_days(today(), 9)))

	def test_manual_edit_of_owned_rule_is_refused(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		rule = frappe.get_doc("Pricing Rule", promo.items[0].pricing_rule)
		rule.discount_percentage = 50
		with self.assertRaises(PromotionSetupError):
			rule.save()

	def test_clearing_promotion_link_to_edit_rule_is_refused(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		rule = frappe.get_doc("Pricing Rule", promo.items[0].pricing_rule)
		rule.sales_promotion = None
		rule.discount_percentage = 50
		with self.assertRaises(PromotionSetupError):
			rule.save()

	def test_plain_rule_can_still_be_edited(self):
		rule = frappe.get_doc(
			{
				"doctype": "Pricing Rule",
				"title": "Plain",
				"apply_on": "Item Code",
				"items": [{"item_code": self.item}],
				"selling": 1,
				"company": COMPANY,
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 5,
			}
		).insert()
		rule.discount_percentage = 6
		rule.save()

	def test_reached_row_disables_only_its_rule(self):
		promo = make_sales_promotion(
			[{"item_code": self.item, "qty_limit": 10}, {"item_code": self.item, "uom": "Ctn"}]
		)
		frappe.db.set_value("Sales Promotion Item", promo.items[0].name, "qty_sold", 10)
		promo.reload()
		promo.refresh_status()
		disabled = [self.get_rule_value(promo, "disable", idx) for idx in (0, 1)]
		self.assertEqual(disabled, [1, 0])
		self.assertEqual((promo.status, promo.items[0].is_limit_reached), ("Active", 1))

	def test_all_rows_reached_ends_promotion_and_reactivates(self):
		promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 10}])
		frappe.db.set_value("Sales Promotion Item", promo.items[0].name, "qty_sold", 10)
		promo.reload()
		promo.refresh_status()
		self.assertEqual(promo.status, "Ended - Quantity Reached")
		self.assertTrue(promo.ended_on)
		self.assertEqual(self.get_rule_value(promo, "disable"), 1)

		frappe.db.set_value("Sales Promotion Item", promo.items[0].name, "qty_sold", 4)
		promo.reload()
		promo.refresh_status()
		self.assertEqual(promo.status, "Active")
		self.assertFalse(promo.ended_on)
		self.assertEqual(self.get_rule_value(promo, "disable"), 0)

	def test_refresh_without_change_does_not_touch_rules(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		frappe.db.set_value(
			"Pricing Rule",
			promo.items[0].pricing_rule,
			"modified",
			"2020-01-01 00:00:00",
			update_modified=False,
		)
		promo.refresh_status()
		self.assertEqual(str(self.get_rule_value(promo, "modified")), "2020-01-01 00:00:00")

	def test_long_title_is_truncated_to_140(self):
		promo = make_sales_promotion([{"item_code": self.item}], title="T" * 140)
		title = self.get_rule_value(promo, "title")
		self.assertEqual(len(title), 140)
		self.assertTrue(title.endswith(f" - {self.item} Pcs"))

	def test_currency_follows_price_list_or_company(self):
		company_currency = frappe.get_cached_value("Company", COMPANY, "default_currency")
		price_list_currency = frappe.get_cached_value("Price List", PRICE_LIST, "currency")

		promo = make_sales_promotion([{"item_code": self.item}])
		self.assertEqual(self.get_rule_value(promo, "currency"), company_currency)

		promo = make_sales_promotion([{"item_code": self.item}], price_list=PRICE_LIST)
		self.assertEqual(self.get_rule_value(promo, "currency"), price_list_currency)
