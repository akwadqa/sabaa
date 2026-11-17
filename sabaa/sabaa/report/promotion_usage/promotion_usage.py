# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from sabaa.sabaa.promotion.counter import PromotionRow


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.sales_promotion:
		frappe.throw(_("Sales Promotion is required."), exc=frappe.MandatoryError)

	promotion = frappe.get_doc("Sales Promotion", filters.sales_promotion)
	promotion.check_permission("read")
	rows = [row for row in promotion.items if row.pricing_rule]
	if filters.item_code:
		rows = [row for row in rows if row.item_code == filters.item_code]

	data = []
	for row in rows:
		data += PromotionRow(row.pricing_rule).get_counted_rows()

	return get_columns(), data, None, None, get_summary(promotion)


def get_columns() -> list[dict]:
	return [
		{"label": _("Item"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 160},
		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 80},
		{"label": _("Document Type"), "fieldname": "document_type", "fieldtype": "Data", "width": 120},
		{
			"label": _("Document"),
			"fieldname": "document",
			"fieldtype": "Dynamic Link",
			"options": "document_type",
			"width": 170,
		},
		{"label": _("Date"), "fieldname": "date", "fieldtype": "Date", "width": 100},
		{
			"label": _("Customer"),
			"fieldname": "customer",
			"fieldtype": "Link",
			"options": "Customer",
			"width": 180,
		},
		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 90},
	]


def get_summary(promotion) -> list[dict]:
	"""Sold is the stored qty_sold total, the live count that the limit check uses."""
	return [
		{
			"label": _("Quantity Limit"),
			"value": sum(row.qty_limit for row in promotion.items),
			"datatype": "Float",
		},
		{"label": _("Sold"), "value": sum(row.qty_sold for row in promotion.items), "datatype": "Float"},
		{"label": _("Status"), "value": promotion.status, "datatype": "Data"},
		{"label": _("End Date"), "value": promotion.valid_upto, "datatype": "Date"},
		{"label": _("Ended On"), "value": promotion.ended_on, "datatype": "Date"},
	]
