# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion.tests.factories import (
	make_invoice,
	make_return,
	make_sales_order,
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

	def test_empty_document_type_shows_invoices_and_orders(self):
		order = make_sales_order(self.item, 20)
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		invoice.submit()
		direct = make_invoice(self.item, 30)
		for filters in ({}, {"document_type": ""}):
			_, data, _, _, _ = execute({"sales_promotion": self.promo.name, **filters})
			self.assertEqual(
				sorted((row["document_type"], row["document"]) for row in data),
				sorted(
					[
						("Sales Order", order.name),
						("Sales Invoice", invoice.name),
						("Sales Invoice", direct.name),
					]
				),
			)

	def test_invoice_made_from_order_shows_in_invoice_view_only(self):
		order = make_sales_order(self.item, 20)
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		invoice.submit()

		_, invoices, _, _, invoice_summary = execute(
			{"sales_promotion": self.promo.name, "document_type": "Sales Invoice"}
		)
		_, orders, _, _, order_summary = execute(
			{"sales_promotion": self.promo.name, "document_type": "Sales Order"}
		)
		self.assertEqual([row["document"] for row in invoices], [invoice.name])
		self.assertEqual([row["document"] for row in orders], [order.name])
		# the summary is the counter's figure, whichever view
		sold = lambda summary: {s["label"]: s["value"] for s in summary}["Sold"]  # noqa: E731
		self.assertEqual((sold(invoice_summary), sold(order_summary)), (20, 20))

	def test_value_is_qty_times_rate_and_negative_for_returns(self):
		invoice = make_invoice(self.item, 30)
		make_return(invoice, 5)
		columns, data, _, _, _ = execute(
			{"sales_promotion": self.promo.name, "document_type": "Sales Invoice"}
		)
		self.assertIn("value", [column["fieldname"] for column in columns])
		# price 10 less the promotion's 10% discount
		self.assertEqual(
			[(row["qty"], row["rate"], row["value"]) for row in data], [(30, 9, 270), (-5, 9, -45)]
		)
		self.assertEqual(sum(row["value"] for row in data), 225)

	def test_unknown_document_type_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			execute({"sales_promotion": self.promo.name, "document_type": "Delivery Note"})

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
