import frappe
from erpnext.accounts.doctype.pricing_rule.utils import get_applied_pricing_rules
from frappe.utils import flt

def validate_under_price_list_rate(doc, method=None):

    try:
        doc.under_price_list_rate_detected = 0

        if not doc.get("items"):
            return

        row_rules = {row.name: get_applied_pricing_rules(row.get("pricing_rules")) for row in doc.items}
        applied = {rule for rules in row_rules.values() for rule in rules}
        promotion_rules = set(
            frappe.get_all(
                "Pricing Rule",
                filters={"name": ("in", list(applied)), "sales_promotion": ("is", "set")},
                pluck="name",
            )
            if applied
            else []
        )

        for item in doc.items:
            if not item.item_code or item.get("is_free_item"):
                continue

            if promotion_rules.intersection(row_rules[item.name]):
                continue

            price_list_rate = flt(item.get("base_price_list_rate"))
            rate = flt(item.get("base_rate"))

            if price_list_rate <= 0:
                continue

            if rate < price_list_rate:
                doc.under_price_list_rate_detected = 1
                break

    except Exception as e:
        frappe.log_error(
            title="Error in validate_under_price_list_rate (Sales Invoice)",
            message=frappe.get_traceback(),
        )
