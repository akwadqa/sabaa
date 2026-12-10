# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.query_builder.functions import Coalesce, Sum
from frappe.utils import flt, get_link_to_form, getdate, today
from frappe.utils.nestedset import get_descendants_of

SETTINGS = "Purchase Analysis Settings"


class VanSalesWarehouseNotSetError(frappe.ValidationError):
	pass


@frappe.whitelist()
def get_salesperson_warehouses(txt=None, selected=None):
	"""
	Salesperson warehouses are the leaf warehouses under the Van Sales Warehouse group.
	The Main Store, Expiry and Damage warehouses are outside that group.
	"""
	group = frappe.db.get_single_value(SETTINGS, "van_sales_warehouse")
	if not group:
		frappe.throw(
			_("Set the Van Sales Warehouse in {0}").format(get_link_to_form(SETTINGS, SETTINGS)),
			exc=VanSalesWarehouseNotSetError,
		)

	filters = [["is_group", "=", 0], ["disabled", "=", 0], ["name", "descendants of", group]]
	if txt:
		filters.append(["name", "like", f"%{txt}%"])
	if selected:
		filters.append(["name", "in", selected])

	return frappe.get_list("Warehouse", filters=filters, pluck="name", order_by="name")


def execute(filters=None):
	columns = get_columns()
	data = get_data(filters or {})
	return columns, data


def get_columns():
	return [
		{
			"label": _("Sales Person Warehouse"),
			"fieldname": "salesperson_warehouse",
			"fieldtype": "Link",
			"options": "Warehouse",
		},
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item"},
		{
			"label": _("Item Name"),
			"fieldname": "item_name",
			"fieldtype": "Data",
		},
		{"label": _("Batch"), "fieldname": "batch", "fieldtype": "Link", "options": "Batch"},
		{"label": _("Current Quantity"), "fieldname": "qty", "fieldtype": "Float"},
		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Data"},
		{"label": _("Batch Expiry Date"), "fieldname": "batch_expiry", "fieldtype": "Date"},
		{
			"label": _("Original Selling Rate"),
			"fieldname": "selling_rate",
			"fieldtype": "Currency",
			# a sum of rates has no meaning
			"disable_total": True,
		},
		{"label": _("Total Selling Value"), "fieldname": "selling_value", "fieldtype": "Currency"},
	]


def get_data(filters):
	warehouses = get_salesperson_warehouses(selected=filters.get("warehouse"))
	if not warehouses:
		return []

	qty_map = get_expired_batch_qty(warehouses, filters)
	if not qty_map:
		return []

	item_details = get_item_details({key[0] for key in qty_map})
	batch_details = get_batch_details({key[2] for key in qty_map})

	rows = []
	for (item_code, warehouse, batch_no), qty in qty_map.items():
		qty = flt(qty)
		if qty <= 0:
			continue

		batch = batch_details.get(batch_no, {})
		item = item_details.get(item_code, {})
		rows.append(
			frappe._dict(
				{
					"salesperson_warehouse": warehouse,
					"item_code": item_code,
					"item_name": item.get("item_name"),
					"batch": batch_no,
					"qty": qty,
					"uom": batch.get("stock_uom") or item.get("stock_uom"),
					"batch_expiry": batch.get("expiry_date"),
					"is_expired": True,
				}
			)
		)

	selling_rates = get_selling_rates(rows)
	for row in rows:
		# batch-specific price takes priority over the item's general price
		rate = selling_rates.get((row["item_code"], row["batch"]))
		if rate is None:
			rate = selling_rates.get((row["item_code"], None), 0)
		row["selling_value"] = flt(row["qty"] * rate)
		row["selling_rate"] = flt(rate)

	return rows


def get_expired_batch_qty(warehouses, filters):
	"""
	Current qty per item/warehouse/batch, for batches that expired before today.
	Merges both: `batch_no` field, and `Serial and Batch Bundle`.
	Stock without a batch has no expiry date, so the report does not show it.
	"""

	sle = frappe.qb.DocType("Stock Ledger Entry")
	item = frappe.qb.DocType("Item")
	batch = frappe.qb.DocType("Batch")
	sbe = frappe.qb.DocType("Serial and Batch Entry")

	expiry_range = get_expiry_range(filters)
	batch_nos = get_list_filter(filters, "batch_no")
	item_codes = get_list_filter(filters, "item_code")

	def apply_common_filters(query, batch_field):
		query = query.where(
			(sle.docstatus < 2)
			& (sle.is_cancelled == 0)
			& (sle.warehouse.isin(warehouses))
			& (batch.expiry_date < today())
		)

		if expiry_range:
			query = query.where(batch.expiry_date.between(*expiry_range))

		if batch_nos:
			query = query.where(batch_field.isin(batch_nos))

		if item_codes:
			query = query.where(item.name.isin(item_codes))

		if filters.get("item_group"):
			children = get_descendants_of("Item Group", filters.get("item_group"), ignore_permissions=True)
			query = query.where(item.item_group.isin([*children, filters.get("item_group")]))

		if filters.get("company"):
			query = query.where(sle.company == filters.get("company"))

		return query

	qty_map = {}

	def add_rows(rows):
		for row in rows:
			key = (row.item_code, row.warehouse, row.batch_no)
			qty_map[key] = qty_map.get(key, 0) + flt(row.qty)

	# legacy direct batch_no field
	legacy_batch_query = apply_common_filters(
		frappe.qb.from_(sle)
		.inner_join(item)
		.on(sle.item_code == item.name)
		.inner_join(batch)
		.on(batch.name == sle.batch_no)
		.select(sle.item_code, sle.warehouse, sle.batch_no, Sum(sle.actual_qty).as_("qty"))
		# the bundle query below counts these rows
		.where(Coalesce(sle.serial_and_batch_bundle, "") == "")
		.groupby(sle.item_code, sle.warehouse, sle.batch_no),
		sle.batch_no,
	)
	add_rows(legacy_batch_query.run(as_dict=True))

	# modern Serial and Batch Bundle rows
	bundle_query = apply_common_filters(
		frappe.qb.from_(sle)
		.inner_join(item)
		.on(sle.item_code == item.name)
		.inner_join(sbe)
		.on(sbe.parent == sle.serial_and_batch_bundle)
		.inner_join(batch)
		.on(batch.name == sbe.batch_no)
		.select(sle.item_code, sle.warehouse, sbe.batch_no, Sum(sbe.qty).as_("qty"))
		.where(sle.has_batch_no == 1)
		.groupby(sle.item_code, sle.warehouse, sbe.batch_no),
		sbe.batch_no,
	)
	add_rows(bundle_query.run(as_dict=True))

	return qty_map


def get_expiry_range(filters):
	date_range = filters.get("batch_expiry")
	if not date_range:
		return None
	if isinstance(date_range, str):
		date_range = frappe.parse_json(date_range)
	return getdate(date_range[0]), getdate(date_range[1])


def get_list_filter(filters, fieldname):
	values = filters.get(fieldname)
	if isinstance(values, str):
		values = [values]
	return values or []


def get_item_details(item_codes):
	if not item_codes:
		return {}

	item = frappe.qb.DocType("Item")
	rows = (
		frappe.qb.from_(item)
		.select(item.name, item.item_name, item.stock_uom)
		.where(item.name.isin(list(item_codes)))
	).run(as_dict=True)

	return {row.name: row for row in rows}


def get_batch_details(batch_nos):
	if not batch_nos:
		return {}

	batch = frappe.qb.DocType("Batch")
	rows = (
		frappe.qb.from_(batch)
		.select(batch.name, batch.stock_uom, batch.expiry_date)
		.where(batch.name.isin(list(batch_nos)))
	).run(as_dict=True)

	return {row.name: row for row in rows}


def get_selling_rates(rows):
	item_codes = list({row.item_code for row in rows})
	if not item_codes:
		return {}

	price_list = frappe.db.get_single_value("Selling Settings", "selling_price_list")
	if not price_list:
		return {}

	item_price = frappe.qb.DocType("Item Price")
	current_date = today()
	price_rows = (
		frappe.qb.from_(item_price)
		.select(item_price.item_code, item_price.batch_no, item_price.price_list_rate)
		.where(
			(item_price.price_list == price_list)
			& (item_price.selling == 1)
			& (item_price.item_code.isin(item_codes))
			& (Coalesce(item_price.customer, "") == "")
			& (Coalesce(item_price.supplier, "") == "")
			& (Coalesce(item_price.valid_from, "2000-01-01") <= current_date)
			& (Coalesce(item_price.valid_upto, "2500-12-31") >= current_date)
		)
		.orderby(item_price.valid_from, order=frappe.qb.desc)
	).run(as_dict=True)

	# first match wins per (item_code, batch_no); most recent valid_from sorted first above, empty last
	rates = {}
	for row in price_rows:
		key = (row.item_code, row.batch_no or None)
		rates.setdefault(key, flt(row.price_list_rate))

	return rates
