# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion import (
	STATUS_ACTIVE,
	STATUS_CANCELLED,
	STATUS_DRAFT,
	STATUS_EXPIRED,
	STATUS_QTY_REACHED,
	STATUSES,
	PromotionSetupError,
)
from sabaa.sabaa.promotion.tests.factories import make_sales_promotion, make_test_item


class TestSalesPromotionSchema(FrappeTestCase):
	def test_status_options_match_constants(self):
		options = frappe.get_meta("Sales Promotion").get_field("status").options.split("\n")
		self.assertEqual(tuple(o for o in options if o), STATUSES)

	def test_extension_fields_allow_on_submit(self):
		self.assertTrue(frappe.get_meta("Sales Promotion").get_field("promotion_days").allow_on_submit)
		self.assertTrue(frappe.get_meta("Sales Promotion Item").get_field("qty_limit").allow_on_submit)

	def test_permissions_are_system_manager_only(self):
		roles = {p.role for p in frappe.get_meta("Sales Promotion").permissions}
		self.assertEqual(roles, {"System Manager"})

	def test_pricing_rule_has_promotion_link(self):
		field = frappe.get_meta("Pricing Rule").get_field("sales_promotion")
		self.assertEqual((field.fieldtype, field.options, field.read_only), ("Link", "Sales Promotion", 1))


class TestSalesPromotionSetup(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_sales_promotion_setup")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_sales_promotion_setup"))
		self.item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])

	def test_days_set_end_date(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from="2026-12-01", submit=False)
		self.assertEqual(str(promo.valid_upto), "2026-12-07")

	def test_submit_sets_active_and_cancel_sets_cancelled(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		self.assertEqual(promo.status, STATUS_ACTIVE)
		promo.cancel()
		self.assertEqual(promo.status, STATUS_CANCELLED)

	def test_same_item_and_uom_twice_is_refused(self):
		with self.assertRaises(PromotionSetupError):
			make_sales_promotion([{"item_code": self.item}, {"item_code": self.item}], submit=False)

	def test_same_item_in_two_uoms_is_allowed(self):
		promo = make_sales_promotion([{"item_code": self.item}, {"item_code": self.item, "uom": "Ctn"}])
		self.assertEqual(len(promo.items), 2)

	def test_uom_not_on_item_is_refused(self):
		with self.assertRaises(PromotionSetupError):
			make_sales_promotion([{"item_code": self.item, "uom": "Box"}], submit=False)

	def test_rate_row_needs_rate(self):
		with self.assertRaises(frappe.ValidationError):
			make_sales_promotion(
				[{"item_code": self.item, "rate_or_discount": "Rate", "rate": 0}], submit=False
			)

	def test_limit_cannot_go_below_sold(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		frappe.db.set_value("Sales Promotion Item", promo.items[0].name, "qty_sold", 60)
		promo.reload()
		promo.items[0].qty_limit = 50
		with self.assertRaises(PromotionSetupError):
			promo.save()

	def test_status_and_sold_cannot_be_set_by_hand(self):
		promo = make_sales_promotion([{"item_code": self.item}], submit=False)
		promo.status = STATUS_EXPIRED
		promo.items[0].qty_sold = 99
		promo.save()
		promo.reload()
		self.assertEqual((promo.status, promo.items[0].qty_sold), (STATUS_DRAFT, 0))

	def test_submitted_status_cannot_be_changed(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		promo.status = STATUS_EXPIRED
		promo.save()
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), STATUS_ACTIVE)

	def test_rows_cannot_be_added_after_submit(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		promo.append(
			"items",
			{
				"item_code": self.item,
				"uom": "Ctn",
				"rate_or_discount": "Discount Percentage",
				"discount_percentage": 10,
				"qty_limit": 5,
			},
		)
		with self.assertRaises(PromotionSetupError):
			promo.save()


class TestSalesPromotionGetStatus(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_sales_promotion_get_status")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_sales_promotion_get_status"))
		self.item = make_test_item()

	def make_promo(self, **kwargs):
		return make_sales_promotion([{"item_code": self.item, "qty_limit": 10}], **kwargs)

	def sell_all(self, promo):
		frappe.db.set_value("Sales Promotion Item", promo.items[0].name, "qty_sold", 10)
		promo.reload()

	def test_draft(self):
		self.assertEqual(self.make_promo(submit=False).get_status(), STATUS_DRAFT)

	def test_cancelled(self):
		promo = self.make_promo()
		promo.cancel()
		self.assertEqual(promo.get_status(), STATUS_CANCELLED)

	def test_active(self):
		promo = self.make_promo()
		promo.reload()
		self.assertEqual(promo.get_status(), STATUS_ACTIVE)

	def test_quantity_reached(self):
		promo = self.make_promo()
		self.sell_all(promo)
		self.assertEqual(promo.get_status(), STATUS_QTY_REACHED)

	def test_expired_from_loaded_document(self):
		promo = self.make_promo(valid_from="2020-01-01")
		promo.reload()
		self.assertEqual(promo.get_status(), STATUS_EXPIRED)

	def test_expired_wins_over_quantity_reached(self):
		promo = self.make_promo(valid_from="2020-01-01")
		self.sell_all(promo)
		self.assertEqual(promo.get_status(), STATUS_EXPIRED)
