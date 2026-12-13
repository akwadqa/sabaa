# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

from sabaa.sabaa.promotion import (
	STATUS_ACTIVE,
	STATUS_CANCELLED,
	STATUS_DRAFT,
	STATUS_EXPIRED,
	STATUS_QTY_REACHED,
	PromotionSetupError,
)
from sabaa.sabaa.promotion.rules import PromotionRules

SYSTEM_ROW_FIELDS = ("qty_sold", "is_limit_reached", "pricing_rule")


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def get_item_uoms(doctype, txt, searchfield, start, page_len, filters):
	"""Link query: the stock UOM and the UOM Conversion Detail rows of the item."""
	if isinstance(filters, str):
		try:
			filters = frappe.parse_json(filters)
		except ValueError:
			return []

	item_code = filters.get("item_code") if isinstance(filters, dict) else None
	if not item_code or not isinstance(item_code, str) or not frappe.has_permission("Item", doc=item_code):
		return []

	uoms = frappe.get_all(
		"UOM Conversion Detail",
		filters={"parent": item_code, "parenttype": "Item", "uom": ("like", f"%{txt}%")},
		pluck="uom",
		order_by="idx",
		limit_start=start,
		limit_page_length=page_len,
	)
	return [[uom] for uom in uoms]


def refresh_promotion(name: str) -> None:
	"""Refresh the status and Pricing Rules of a Sales Promotion from current database values.

	Callers that change a row's qty_sold must lock through this function (parent first), so the
	promotion and its rows are read with locking reads and not from a stale snapshot.
	"""
	frappe.get_doc("Sales Promotion", name, for_update=True).refresh_status()


class SalesPromotion(Document):
	def validate(self):
		self.run_setup_checks()

	def before_update_after_submit(self):
		self.validate_row_set_unchanged()
		self.run_setup_checks()

	def before_submit(self):
		self.status = STATUS_ACTIVE

	def on_submit(self):
		PromotionRules(self).create()
		if not self.amended_from:
			self.refresh_status()
			return

		# imported here: counter imports this module. Every refresh() reloads the promotion from the
		# database, so the last one leaves the status and rules final and self.items is not used after it.
		from sabaa.sabaa.promotion.counter import PromotionRow

		for row in self.items:
			PromotionRow(row.pricing_rule, for_update=True).refresh()

	def on_update_after_submit(self):
		self.refresh_status()

	def on_cancel(self):
		self.refresh_status()

	def refresh_status(self) -> None:
		"""Apply the status rules to rows, status and rules. Every status change goes through here."""
		for row in self.items:
			is_limit_reached = int(flt(row.qty_sold) >= flt(row.qty_limit))
			if cint(row.is_limit_reached) != is_limit_reached:
				row.db_set("is_limit_reached", is_limit_reached)

		status = self.get_status()
		if self.status != status:
			self.db_set("status", status)

		if status == STATUS_ACTIVE and self.ended_on:
			self.db_set("ended_on", None)
		elif status in (STATUS_EXPIRED, STATUS_QTY_REACHED) and not self.ended_on:
			self.db_set("ended_on", now_datetime())

		PromotionRules(self).sync()

	def run_setup_checks(self):
		self.keep_system_fields()
		self.set_valid_upto()
		self.validate_priority()
		self.validate_items()

	def get_status(self) -> str:
		"""Target status from the current rows and dates. Does not write."""
		if self.docstatus == 2:
			return STATUS_CANCELLED
		if self.docstatus == 0:
			return STATUS_DRAFT
		if self.valid_upto and getdate(self.valid_upto) < getdate(today()):
			return STATUS_EXPIRED
		if all(flt(row.qty_sold) >= flt(row.qty_limit) for row in self.items):
			return STATUS_QTY_REACHED
		return STATUS_ACTIVE

	def keep_system_fields(self):
		before = self.get_doc_before_save()
		if not before:
			self.status = STATUS_DRAFT
			self.ended_on = None
			for row in self.items:
				row.qty_sold = 0
				row.is_limit_reached = 0
				row.pricing_rule = None
			return

		self.status = before.status
		self.ended_on = before.ended_on

		saved_rows = {row.name: row for row in before.items}
		for row in self.items:
			saved = saved_rows.get(row.name)
			for fieldname in SYSTEM_ROW_FIELDS:
				row.set(fieldname, saved.get(fieldname) if saved else None)

	def set_valid_upto(self):
		if cint(self.promotion_days) < 1:
			frappe.throw(_("Promotion Days must be at least 1."), exc=PromotionSetupError)

		self.valid_upto = add_days(self.valid_from, self.promotion_days - 1)

	def validate_priority(self):
		if cint(self.priority) and not 1 <= cint(self.priority) <= 20:
			frappe.throw(_("Priority must be empty or between 1 and 20."), exc=PromotionSetupError)

	def validate_row_set_unchanged(self):
		before = self.get_doc_before_save()
		if before and {row.name for row in before.items} != {row.name for row in self.items}:
			frappe.throw(
				_(
					"Rows cannot be added to or removed from a submitted Sales Promotion."
					" Cancel and amend it instead. Sales already made keep counting toward the amended promotion."
				),
				exc=PromotionSetupError,
			)

	def validate_items(self):
		seen = set()
		for row in self.items:
			key = (row.item_code, row.uom)
			if key in seen:
				frappe.throw(
					_("Row {0}: {1} with UOM {2} is already in this promotion.").format(
						row.idx, row.item_code, row.uom
					),
					exc=PromotionSetupError,
				)
			seen.add(key)

			self.validate_row_uom(row)
			self.validate_row_price(row)
			self.validate_row_limit(row)

	def validate_row_uom(self, row):
		item = frappe.get_cached_doc("Item", row.item_code)
		if row.uom != item.stock_uom and row.uom not in {d.uom for d in item.uoms}:
			frappe.throw(
				_("Row {0}: UOM {1} is not a UOM of item {2}.").format(row.idx, row.uom, row.item_code),
				exc=PromotionSetupError,
			)

	def validate_row_price(self, row):
		if row.rate_or_discount == "Rate" and flt(row.rate) <= 0:
			frappe.throw(_("Row {0}: Rate must be greater than 0.").format(row.idx), exc=PromotionSetupError)

		if row.rate_or_discount == "Discount Percentage" and not 0 < flt(row.discount_percentage) <= 100:
			frappe.throw(
				_("Row {0}: Discount Percentage must be greater than 0 and at most 100.").format(row.idx),
				exc=PromotionSetupError,
			)

	def validate_row_limit(self, row):
		if flt(row.qty_limit) <= 0:
			frappe.throw(
				_("Row {0}: Quantity Limit must be greater than 0.").format(row.idx), exc=PromotionSetupError
			)

		if flt(row.qty_limit) < flt(row.qty_sold):
			frappe.throw(
				_("Row {0}: Quantity Limit cannot be below the quantity already sold ({1}).").format(
					row.idx, flt(row.qty_sold)
				),
				exc=PromotionSetupError,
			)
