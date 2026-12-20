"""Keep transaction rows on UOMs the item actually defines.

ERPNext lets a user type any UOM on an item row. When the item has no conversion
factor for it, ERPNext silently falls back to 1, so e.g. "1 Ctn" of an item that is
only sold in Pcs is saved as 1 Pcs. These helpers allow only the item's stock UOM and
the UOMs in its "UOMs" (conversion factors) table, or its template's for a variant.
"""

import json

import frappe
from frappe import _


def get_allowed_uoms(item_codes):
	"""Return {item_code: set of allowed UOMs} for the given items."""
	item_codes = list({code for code in item_codes if code})
	if not item_codes:
		return {}

	items = frappe.get_all(
		"Item",
		filters={"name": ["in", item_codes]},
		fields=["name", "stock_uom", "variant_of"],
	)
	allowed = {item.name: {item.stock_uom} if item.stock_uom else set() for item in items}

	# ERPNext reads a variant's conversion factors from its template when it has none.
	templates = {item.name: item.variant_of for item in items if item.variant_of}
	parents = set(allowed) | set(templates.values())

	uoms_by_parent = {}
	for row in frappe.get_all(
		"UOM Conversion Detail",
		filters={"parenttype": "Item", "parent": ["in", list(parents)]},
		fields=["parent", "uom"],
	):
		uoms_by_parent.setdefault(row.parent, set()).add(row.uom)

	for item_code, uoms in allowed.items():
		uoms |= uoms_by_parent.get(item_code, set())
		uoms |= uoms_by_parent.get(templates.get(item_code), set())

	return allowed


def validate_item_uoms(doc, method=None):
	"""Refuse to save item rows whose UOM has no conversion factor on the item."""
	# A return has to mirror the UOMs of the document it returns.
	if doc.get("is_return") and doc.get("return_against"):
		return

	rows = [row for row in doc.get("items") or [] if row.get("item_code") and row.get("uom")]
	if not rows:
		return

	allowed = get_allowed_uoms(row.item_code for row in rows)
	invalid = [row for row in rows if row.uom not in allowed.get(row.item_code, set())]
	if not invalid:
		return

	lines = [
		_("Row #{0}: UOM {1} is not set for Item {2}. Allowed UOMs: {3}").format(
			row.idx,
			frappe.bold(row.uom),
			frappe.bold(row.item_code),
			", ".join(sorted(allowed.get(row.item_code, set()))) or _("none"),
		)
		for row in invalid
	]
	frappe.throw(
		"<br>".join(lines)
		+ "<br><br>"
		+ _("Pick one of the allowed UOMs, or add the UOM with its conversion factor to the Item first."),
		title=_("Invalid UOM"),
	)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def item_uom_query(doctype, txt, searchfield, start, page_len, filters):
	"""UOM link search limited to the UOMs allowed for filters["item_code"]."""
	filters = json.loads(filters) if isinstance(filters, str) else dict(filters or {})
	item_code = filters.get("item_code")
	if not item_code:
		return []

	uoms = sorted(get_allowed_uoms([item_code]).get(item_code, set()))
	txt = (txt or "").lower()
	matches = [uom for uom in uoms if txt in uom.lower()]
	start, page_len = int(start or 0), int(page_len or 20)
	return [[uom] for uom in matches[start : start + page_len]]
