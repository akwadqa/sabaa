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
		promotion = self.promotion
		is_active = promotion.status == STATUS_ACTIVE
		disable_by_rule = {
			row.pricing_rule: int(not is_active or bool(row.is_limit_reached)) for row in promotion.items
		}
		current_rules = frappe.db.get_values(
			"Pricing Rule",
			{"name": ("in", list(disable_by_rule))},
			["name", "disable", "valid_from", "valid_upto"],
			as_dict=True,
			order_by="name",
			for_update=True,
		)
		for current in current_rules:
			disable = disable_by_rule[current.name]
			if (
				getdate(current.valid_from) == getdate(promotion.valid_from)
				and getdate(current.valid_upto) == getdate(promotion.valid_upto)
				and cint(current.disable) == disable
			):
				continue

			rule = frappe.get_doc("Pricing Rule", current.name, for_update=True)
			rule.valid_from = promotion.valid_from
			rule.valid_upto = promotion.valid_upto
			rule.disable = disable
			with promotion_rule_write():
				# System record owned by the promotion; the user needs no Pricing Rule access.
				rule.save(ignore_permissions=True)


def prevent_manual_edit(doc, method=None) -> None:
	"""validate hook of Pricing Rule. The stored value is checked too, so clearing the link does not open
	the rule for edits."""
	if frappe.flags.from_sales_promotion:
		return

	before = doc.get_doc_before_save()
	promotion = doc.get("sales_promotion") or (before and before.get("sales_promotion"))
	if promotion:
		frappe.throw(
			_("This Pricing Rule belongs to Sales Promotion {0}. Change the promotion instead.").format(
				promotion
			),
			exc=PromotionSetupError,
		)
