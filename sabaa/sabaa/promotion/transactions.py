import frappe
from erpnext.accounts.doctype.pricing_rule.utils import get_applied_pricing_rules
from frappe import _
from frappe.utils import flt

from sabaa.sabaa.promotion import PromotionLimitError
from sabaa.sabaa.promotion.counter import PromotionRow


def get_row_promotion_rules(row, promotion_rules: set[str]) -> list[str]:
	return [rule for rule in get_applied_pricing_rules(row.get("pricing_rules")) if rule in promotion_rules]


def get_document_rows(doc) -> list:
	"""Rows that carry the pricing rules of the document. A return reads the rows it returns."""
	if not doc.get("is_return"):
		return doc.items

	original_rows = [row.sales_invoice_item for row in doc.items if row.get("sales_invoice_item")]
	return frappe.get_all(
		"Sales Invoice Item", filters={"name": ("in", original_rows)}, fields=["pricing_rules"]
	)


def get_live_rule_by_rule(rows) -> dict[str, str]:
	"""Maps every promotion rule on the rows to the live rule of its amended chain (the rule of the
	last submitted amendment). An amended promotion keeps the count of its originals, so the live row counts."""
	applied = {rule for row in rows for rule in get_applied_pricing_rules(row.get("pricing_rules"))}
	if not applied:
		return {}

	promotion_rules = frappe.get_all(
		"Pricing Rule",
		filters={"name": ("in", list(applied)), "sales_promotion": ("is", "set")},
		pluck="name",
	)
	return {rule: PromotionRow(rule).get_live_rule()[1] for rule in promotion_rules}


def get_promotion_rules(doc) -> list[str]:
	"""Live promotion rules the document touches, sorted by (Sales Promotion, rule) for one global lock order."""
	live_rule_by_rule = get_live_rule_by_rule(get_document_rows(doc))
	live = {PromotionRow(rule).get_live_rule() for rule in set(live_rule_by_rule.values())}
	return [rule for promotion, rule in sorted(live)]


def block_over_limit(doc, method=None) -> None:
	"""before_submit hook of Sales Invoice and Sales Order. The row lock holds until on_submit counts."""
	if doc.get("is_return"):
		return

	live_rule_by_rule = get_live_rule_by_rule(doc.items)
	for live_rule in get_promotion_rules(doc):
		row = PromotionRow(live_rule, for_update=True)
		# a draft can still carry an older rule of the same item and UOM, so sum every rule of the live row
		qty = sum(
			flt(item.qty)
			for item in doc.items
			if any(
				live_rule_by_rule.get(rule) == live_rule
				for rule in get_applied_pricing_rules(item.get("pricing_rules"))
			)
		)
		if qty > row.remaining:
			remaining = frappe.format(row.remaining, {"fieldtype": "Float"})
			frappe.throw(
				_(
					"Only {0} {1} of {2} are left at the promotion price in {3}. "
					"Lower the quantity to {0} or less."
				).format(remaining, row.uom, row.item_code, row.title),
				exc=PromotionLimitError,
			)


def update_promotion_counts(doc, method=None) -> None:
	"""on_submit and on_cancel hook of Sales Invoice and Sales Order."""
	for rule in get_promotion_rules(doc):
		PromotionRow(rule, for_update=True).refresh()
