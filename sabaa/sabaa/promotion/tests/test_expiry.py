from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from sabaa.sabaa.promotion import STATUS_ACTIVE, STATUS_EXPIRED
from sabaa.sabaa.promotion.expiry import end_expired_promotions
from sabaa.sabaa.promotion.tests.factories import (
	make_invoice,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)


class TestPromotionExpiry(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_expiry")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_expiry"))
		self.item = make_test_item()
		set_item_price(self.item, 10)

	def test_ends_promotion_after_last_day(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from=add_days(today(), -6))
		frappe.db.set_value("Sales Promotion", promo.name, "valid_upto", add_days(today(), -1))
		self.assertIn(promo.name, end_expired_promotions())
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), STATUS_EXPIRED)
		self.assertEqual(frappe.db.get_value("Pricing Rule", promo.items[0].pricing_rule, "disable"), 1)

	def test_processes_promotions_in_name_order(self):
		names = []
		for _ in range(2):
			promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from=add_days(today(), -6))
			frappe.db.set_value("Sales Promotion", promo.name, "valid_upto", add_days(today(), -1))
			names.append(promo.name)

		# the same lock order as the sales: promotion name first
		with patch("sabaa.sabaa.promotion.expiry.refresh_promotion") as refresh:
			end_expired_promotions()
		processed = [call.args[0] for call in refresh.call_args_list if call.args[0] in names]
		self.assertEqual(processed, sorted(names))

	def test_keeps_promotion_on_last_day(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from=add_days(today(), -6))
		self.assertNotIn(promo.name, end_expired_promotions())
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), STATUS_ACTIVE)
		self.assertEqual(frappe.db.get_value("Pricing Rule", promo.items[0].pricing_rule, "disable"), 0)

	def test_raising_days_reactivates_expired_promotion(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from=add_days(today(), -3))
		frappe.db.set_value("Sales Promotion", promo.name, "valid_upto", add_days(today(), -1))
		self.assertIn(promo.name, end_expired_promotions())
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), STATUS_EXPIRED)
		promo.reload()
		promo.promotion_days = 10
		promo.save()
		self.assertEqual(promo.status, STATUS_ACTIVE)
		self.assertIsNone(promo.ended_on)
		self.assertEqual(frappe.db.get_value("Pricing Rule", promo.items[0].pricing_rule, "disable"), 0)

	def test_raising_limit_reactivates_quantity_ended_promotion(self):
		promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 10}])
		make_invoice(self.item, 10)
		promo.reload()
		promo.items[0].qty_limit = 20
		promo.save()
		self.assertEqual(promo.status, STATUS_ACTIVE)

	def test_expired_wins_over_quantity_reached(self):
		promo = make_sales_promotion(
			[{"item_code": self.item, "qty_limit": 10}], days=7, valid_from=add_days(today(), -6)
		)
		make_invoice(self.item, 10)
		frappe.db.set_value("Sales Promotion", promo.name, "valid_upto", add_days(today(), -1))
		end_expired_promotions()
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), STATUS_EXPIRED)

	def test_job_is_registered_daily(self):
		self.assertIn(
			"sabaa.sabaa.promotion.expiry.end_expired_promotions",
			frappe.get_hooks("scheduler_events")["daily"],
		)
