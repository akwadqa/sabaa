import frappe
from frappe import _
from frappe.query_builder import DocType
from frappe.query_builder.custom import ConstantColumn
from frappe.query_builder.functions import Coalesce, Sum
from frappe.utils import flt

from sabaa.sabaa.doctype.sales_promotion.sales_promotion import refresh_promotion
from sabaa.sabaa.promotion import STATUS_ACTIVE, PromotionSetupError


class PromotionRow:
	"""One Sales Promotion Item row, found by its Pricing Rule, with its sold quantity."""

	def __init__(self, pricing_rule: str, for_update: bool = False):
		self.pricing_rule = pricing_rule
		parent = frappe.db.get_value("Sales Promotion Item", {"pricing_rule": pricing_rule}, "parent")
		if not parent:
			frappe.throw(
				_("Pricing Rule {0} does not belong to a Sales Promotion row.").format(pricing_rule),
				exc=PromotionSetupError,
			)

		# parent first, then the row: one lock order for every writer
		self.title, self.status = frappe.db.get_value(
			"Sales Promotion", parent, ["title", "status"], for_update=for_update
		)

		row = frappe.db.get_value(
			"Sales Promotion Item",
			{"pricing_rule": pricing_rule},
			["name", "parent", "item_code", "uom", "qty_limit", "qty_sold"],
			as_dict=True,
			for_update=for_update,
		)
		self.name = row.name
		self.parent = row.parent
		self.item_code = row.item_code
		self.uom = row.uom
		self.qty_limit = flt(row.qty_limit)
		self.qty_sold = flt(row.qty_sold)

	@property
	def is_active(self) -> bool:
		return self.status == STATUS_ACTIVE

	@property
	def remaining(self) -> float:
		return max(self.qty_limit - self.qty_sold, 0)

	def get_rule_names(self) -> list[str]:
		"""Rules of this item and UOM in this promotion and in every promotion it was amended from."""
		rules = []
		promotion = self.parent
		seen = set()
		while promotion and promotion not in seen:
			seen.add(promotion)
			rules += frappe.get_all(
				"Sales Promotion Item",
				filters={"parent": promotion, "item_code": self.item_code, "uom": self.uom},
				pluck="pricing_rule",
			)
			promotion = frappe.db.get_value("Sales Promotion", promotion, "amended_from")
		return [rule for rule in rules if rule]

	def get_sold_qty(self) -> float:
		queries = self._get_queries()
		return sum(flt(query.select(Sum(item.qty)).run()[0][0]) for _doctype, query, _header, item in queries)

	def get_document_rows(self, document_type: str) -> list[dict]:
		"""Rows of submitted documents of one type that used this row's rules, for the usage report.

		Sales Invoice: sales, also those made from a Sales Order, and their linked credit notes.
		Sales Order: orders. Unlike get_sold_qty, an order and its invoice both show, each in its own view.
		"""
		rows = []
		for doctype, query, header, item in self._get_queries(invoices_from_orders=True):
			if doctype != document_type:
				continue
			date = header.transaction_date if doctype == "Sales Order" else header.posting_date
			rows += query.select(
				ConstantColumn(doctype).as_("document_type"),
				header.name.as_("document"),
				date.as_("date"),
				header.customer,
				header.currency,
				item.item_code,
				item.uom,
				item.qty,
				item.rate,
			).run(as_dict=True)
		return rows

	def _get_queries(self, invoices_from_orders: bool = False) -> list[tuple]:
		"""(document type, query without select, header table, item table) for sales, orders and returns.

		The count leaves out invoices made from a Sales Order, because the order counted them.
		invoices_from_orders=True keeps them, for listing invoices only.
		"""
		rules = self.get_rule_names()
		invoice, invoice_item = DocType("Sales Invoice"), DocType("Sales Invoice Item")
		order, order_item = DocType("Sales Order"), DocType("Sales Order Item")
		original = DocType("Sales Invoice Item").as_("original")
		original_invoice = DocType("Sales Invoice").as_("original_invoice")

		def has_rule(field):
			condition = field.like(f'%"{rules[0]}"%')
			for rule in rules[1:]:
				condition = condition | field.like(f'%"{rule}"%')
			return condition

		sold = (
			frappe.qb.from_(invoice_item)
			.join(invoice)
			.on(invoice.name == invoice_item.parent)
			.where(
				(invoice.docstatus == 1)
				& (invoice.is_return == 0)
				& (invoice_item.item_code == self.item_code)
				& (invoice_item.uom == self.uom)
				& has_rule(invoice_item.pricing_rules)
			)
		)
		if not invoices_from_orders:
			sold = sold.where(Coalesce(invoice_item.so_detail, "") == "")
		ordered = (
			frappe.qb.from_(order_item)
			.join(order)
			.on(order.name == order_item.parent)
			.where(
				(order.docstatus == 1)
				& (order_item.item_code == self.item_code)
				& (order_item.uom == self.uom)
				& has_rule(order_item.pricing_rules)
			)
		)
		returned = (
			frappe.qb.from_(invoice_item)
			.join(invoice)
			.on(invoice.name == invoice_item.parent)
			.join(original)
			.on(original.name == invoice_item.sales_invoice_item)
			.join(original_invoice)
			.on(original_invoice.name == original.parent)
			.where(
				(invoice.docstatus == 1)
				& (invoice.is_return == 1)
				& (invoice_item.item_code == self.item_code)
				& (invoice_item.uom == self.uom)
				& (original_invoice.docstatus == 1)
				& (original_invoice.is_return == 0)
				& (original.item_code == self.item_code)
				& (original.uom == self.uom)
				& has_rule(original.pricing_rules)
			)
		)
		return [
			("Sales Invoice", sold, invoice, invoice_item),
			("Sales Order", ordered, order, order_item),
			("Sales Invoice", returned, invoice, invoice_item),
		]

	def get_live_rule(self) -> tuple[str, str]:
		"""(promotion, rule) of the matching row in the last submitted promotion of the amended chain.

		The chain is followed through cancelled amendments too. It stays on this row when no submitted
		promotion that has the row is found, for example when the chain ends in a draft.
		"""
		live = (self.parent, self.pricing_rule)
		promotion = self.parent
		seen = {promotion}
		while True:
			amended = frappe.db.get_value(
				"Sales Promotion",
				{"amended_from": promotion, "docstatus": ("in", (1, 2))},
				["name", "docstatus"],
				order_by="creation desc",
			)
			if not amended or amended[0] in seen:
				return live
			promotion = amended[0]
			seen.add(promotion)
			if amended[1] != 1:
				continue
			rule = frappe.db.get_value(
				"Sales Promotion Item",
				{"parent": promotion, "item_code": self.item_code, "uom": self.uom},
				"pricing_rule",
			)
			if rule:
				live = (promotion, rule)

	def refresh(self) -> None:
		"""Recount qty_sold from the submitted documents. Only for a promotion that is being submitted:
		the sums are snapshot reads and miss sales that other transactions commit at the same time."""
		self.set_sold_qty(self.get_sold_qty())

	def add_sold_qty(self, qty: float) -> None:
		"""Add qty (negative to subtract) to qty_sold. Open the row with for_update=True first."""
		self.set_sold_qty(self.qty_sold + qty)

	def set_sold_qty(self, qty: float) -> None:
		self.qty_sold = flt(qty)
		# system counter, user does not edit
		frappe.db.set_value("Sales Promotion Item", self.name, "qty_sold", self.qty_sold)
		refresh_promotion(self.parent)
