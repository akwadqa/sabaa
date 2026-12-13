import json

import frappe
from erpnext.controllers.queries import item_query


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_items_by_default_supplier(doctype, txt, searchfield, start, page_len, filters):
	"""Item Code search limited to items whose Item Default (for the company) has the given supplier as Default Supplier."""
	filters = json.loads(filters) if isinstance(filters, str) else dict(filters or {})
	supplier = filters.pop("supplier", None)
	company = filters.pop("company", None)

	item_codes = frappe.get_all(
		"Item Default",
		filters={"parenttype": "Item", "default_supplier": supplier, "company": company},
		pluck="parent",
		distinct=True,
	)
	if not item_codes:
		return []

	filters["name"] = ["in", item_codes]
	return item_query(doctype, txt, searchfield, start, page_len, filters)
