# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

from contextlib import contextmanager

import frappe
from frappe import _
from frappe.model.document import Document

from sabaa.sabaa.promotion import STATUS_ACTIVE, PromotionSetupError


@contextmanager
def promotion_rule_write():
	frappe.flags.from_sales_promotion = True
	try:
		yield
	finally:
		frappe.flags.from_sales_promotion = False


class PromotionRules:
	"""Creates and updates the Pricing Rules that a Sales Promotion owns."""

	def __init__(self, promotion: Document):
		self.promotion = promotion

	def create(self) -> None:
		for row in self.promotion.items:
			rule = frappe.get_doc(self.get_rule_values(row))
			with promotion_rule_write():
				# System record owned by the promotion; the user needs no Pricing Rule access.
				rule.insert(ignore_permissions=True)
			row.db_set("pricing_rule", rule.name)

	def get_rule_values(self, row) -> dict:
		promotion = self.promotion
		values = {
			"doctype": "Pricing Rule",
			"title": f"{promotion.title} - {row.item_code} {row.uom}",
			"apply_on": "Item Code",
			"items": [{"item_code": row.item_code, "uom": row.uom}],
			"selling": 1,
			"price_or_product_discount": "Price",
			"company": promotion.company,
			"for_price_list": promotion.price_list,
			"priority": promotion.priority,
			"rate_or_discount": row.rate_or_discount,
			"valid_from": promotion.valid_from,
			"valid_upto": promotion.valid_upto,
			"sales_promotion": promotion.name,
			"disable": 0,
		}
		if row.rate_or_discount == "Rate":
			values["rate"] = row.rate
		else:
			values["discount_percentage"] = row.discount_percentage
		return values

	def sync(self) -> None:
		is_active = self.promotion.status == STATUS_ACTIVE
		for row in self.promotion.items:
			rule = frappe.get_doc("Pricing Rule", row.pricing_rule)
			rule.valid_from = self.promotion.valid_from
			rule.valid_upto = self.promotion.valid_upto
			rule.disable = int(not is_active or bool(row.is_limit_reached))
			with promotion_rule_write():
				# System record owned by the promotion; the user needs no Pricing Rule access.
				rule.save(ignore_permissions=True)


def prevent_manual_edit(doc, method=None) -> None:
	if doc.get("sales_promotion") and not frappe.flags.from_sales_promotion:
		frappe.throw(
			_("This Pricing Rule belongs to Sales Promotion {0}. Change the promotion instead.").format(
				doc.sales_promotion
			),
			exc=PromotionSetupError,
		)
