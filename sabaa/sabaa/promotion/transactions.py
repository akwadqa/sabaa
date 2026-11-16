import frappe
from erpnext.accounts.doctype.pricing_rule.utils import get_applied_pricing_rules

from sabaa.sabaa.promotion.counter import PromotionRow


def get_row_promotion_rules(row, promotion_rules: set[str]) -> list[str]:
	return [rule for rule in get_applied_pricing_rules(row.get("pricing_rules")) if rule in promotion_rules]


def get_promotion_rules(doc) -> list[str]:
	"""Promotion rules the document touches, sorted by (Sales Promotion, rule) for one global lock order."""
	if doc.get("is_return"):
		original_rows = [row.sales_invoice_item for row in doc.items if row.get("sales_invoice_item")]
		rows = frappe.get_all(
			"Sales Invoice Item", filters={"name": ("in", original_rows)}, fields=["pricing_rules"]
		)
	else:
		rows = doc.items

	applied = {rule for row in rows for rule in get_applied_pricing_rules(row.get("pricing_rules"))}
	if not applied:
		return []

	promotion_by_rule = dict(
		frappe.get_all(
			"Pricing Rule",
			filters={"name": ("in", list(applied)), "sales_promotion": ("is", "set")},
			fields=["name", "sales_promotion"],
			as_list=True,
		)
	)
	touched = {rule for row in rows for rule in get_row_promotion_rules(row, set(promotion_by_rule))}
	return sorted(touched, key=lambda rule: (promotion_by_rule[rule], rule))


def update_promotion_counts(doc, method=None) -> None:
	"""on_submit and on_cancel hook of Sales Invoice and Sales Order."""
	for rule in get_promotion_rules(doc):
		PromotionRow(rule, for_update=True).refresh()
