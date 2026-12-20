# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt

from sabaa.sabaa.promotion.counter import PromotionRow

DOCUMENT_TYPES = ("Sales Invoice", "Sales Order")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.sales_promotion:
		frappe.throw(_("Sales Promotion is required."), exc=frappe.MandatoryError)
	# empty Document Type: both, so an order and the invoice made from it each show
	document_types = [filters.document_type] if filters.document_type else DOCUMENT_TYPES
	if not set(document_types) <= set(DOCUMENT_TYPES):
		frappe.throw(_("Document Type must be Sales Invoice, Sales Order or empty."))

	promotion = frappe.get_doc("Sales Promotion", filters.sales_promotion)
	promotion.check_permission("read")
	rows = [row for row in promotion.items if row.pricing_rule]
	if filters.item_code:
		rows = [row for row in rows if row.item_code == filters.item_code]

	precision = frappe.get_precision("Sales Invoice Item", "amount")
	data = []
	for row in rows:
		promotion_row = PromotionRow(row.pricing_rule)
		for document_type in document_types:
			data += promotion_row.get_document_rows(document_type)
	for row in data:
		row.value = flt(flt(row.qty) * flt(row.rate), precision)
	data.sort(key=lambda row: (row.date, row.document))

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
		{
			"label": _("Rate"),
			"fieldname": "rate",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 110,
			# a sum of rates means nothing
			"disable_total": True,
		},
		{
			"label": _("Value"),
			"fieldname": "value",
			"fieldtype": "Currency",
			"options": "currency",
			"width": 130,
		},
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
