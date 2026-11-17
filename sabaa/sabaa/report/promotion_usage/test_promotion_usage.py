# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion.tests.factories import (
	make_invoice,
	make_return,
	make_sales_promotion,
	make_test_item,
	set_item_price,
)
from sabaa.sabaa.report.promotion_usage.promotion_usage import execute


class TestPromotionUsage(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_usage")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_usage"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 100}])

	def test_rows_match_counter_including_returns(self):
		invoice = make_invoice(self.item, 30)
		make_return(invoice, 5)
		_, data, _, _, summary = execute({"sales_promotion": self.promo.name})
		self.assertEqual(sum(row["qty"] for row in data), 25)
		values = {s["label"]: s["value"] for s in summary}
		self.assertEqual((values["Sold"], values["Quantity Limit"]), (25, 100))

	def test_cancelled_documents_are_excluded(self):
		make_invoice(self.item, 30).cancel()
		_, data, _, _, _ = execute({"sales_promotion": self.promo.name})
		self.assertEqual(data, [])

	def test_promotion_filter_is_required(self):
		with self.assertRaises(frappe.ValidationError):
			execute({})

	def test_user_without_read_permission_is_refused(self):
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": f"promo-usage-{frappe.generate_hash(length=8)}@example.com",
				"first_name": "No Promotion Access",
				"send_welcome_email": 0,
			}
		).insert()
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user(user.name)
		with self.assertRaises(frappe.PermissionError):
			execute({"sales_promotion": self.promo.name})
