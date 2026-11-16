# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

from contextlib import contextmanager

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate

from sabaa.sabaa.promotion import STATUS_ACTIVE, PromotionSetupError

TITLE_MAX_LENGTH = 140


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
		suffix = f" - {row.item_code} {row.uom}"
		values = {
			"doctype": "Pricing Rule",
			"title": promotion.title[: TITLE_MAX_LENGTH - len(suffix)] + suffix,
			"apply_on": "Item Code",
			"items": [{"item_code": row.item_code, "uom": row.uom}],
			"selling": 1,
			"price_or_product_discount": "Price",
			"company": promotion.company,
			"for_price_list": promotion.price_list,
			"currency": self.get_currency(),
			"priority": promotion.priority or None,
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

	def get_currency(self) -> str:
		if self.promotion.price_list:
			return frappe.get_cached_value("Price List", self.promotion.price_list, "currency")
		return frappe.get_cached_value("Company", self.promotion.company, "default_currency")

	def sync(self) -> None:
		is_active = self.promotion.status == STATUS_ACTIVE
		for row in self.promotion.items:
			rule = frappe.get_doc("Pricing Rule", row.pricing_rule, for_update=True)
			disable = int(not is_active or bool(row.is_limit_reached))
			if (
				getdate(rule.valid_from) == getdate(self.promotion.valid_from)
				and getdate(rule.valid_upto) == getdate(self.promotion.valid_upto)
				and cint(rule.disable) == disable
			):
				continue

			rule.valid_from = self.promotion.valid_from
			rule.valid_upto = self.promotion.valid_upto
			rule.disable = disable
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
