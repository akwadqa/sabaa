# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.promotion import STATUSES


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
