import frappe
from frappe.query_builder import DocType
from frappe.query_builder.functions import Coalesce, Sum
from frappe.utils import flt

from sabaa.sabaa.doctype.sales_promotion.sales_promotion import refresh_promotion


class PromotionRow:
	"""One Sales Promotion Item row, found by its Pricing Rule, with its sold quantity."""

	def __init__(self, pricing_rule: str, for_update: bool = False):
		self.pricing_rule = pricing_rule
		parent = frappe.db.get_value("Sales Promotion Item", {"pricing_rule": pricing_rule}, "parent")
		if not parent:
			frappe.throw(f"Pricing Rule {pricing_rule} does not belong to a Sales Promotion row.")

		if for_update:
			# parent first, then the row: one lock order for every writer
			frappe.db.get_value("Sales Promotion", parent, "name", for_update=True)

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
		self.title = frappe.db.get_value("Sales Promotion", self.parent, "title")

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

		def total(query):
			return flt(query.run()[0][0])

		sold = total(
			frappe.qb.from_(invoice_item)
			.join(invoice)
			.on(invoice.name == invoice_item.parent)
			.select(Sum(invoice_item.qty))
			.where(
				(invoice.docstatus == 1)
				& (invoice.is_return == 0)
				& (Coalesce(invoice_item.so_detail, "") == "")
				& has_rule(invoice_item.pricing_rules)
			)
		)
		ordered = total(
			frappe.qb.from_(order_item)
			.join(order)
			.on(order.name == order_item.parent)
			.select(Sum(order_item.qty))
			.where((order.docstatus == 1) & has_rule(order_item.pricing_rules))
		)
		returned = total(
			frappe.qb.from_(invoice_item)
			.join(invoice)
			.on(invoice.name == invoice_item.parent)
			.join(original)
			.on(original.name == invoice_item.sales_invoice_item)
			.join(original_invoice)
			.on(original_invoice.name == original.parent)
			.select(Sum(invoice_item.qty))
			.where(
				(invoice.docstatus == 1)
				& (invoice.is_return == 1)
				& (original_invoice.docstatus == 1)
				& (original_invoice.is_return == 0)
				& (Coalesce(original.so_detail, "") == "")
				& has_rule(original.pricing_rules)
			)
		)
		return sold + ordered + returned

	def refresh(self) -> None:
		self.qty_sold = self.get_sold_qty()
		# system counter, user does not edit
		frappe.db.set_value("Sales Promotion Item", self.name, "qty_sold", self.qty_sold)
		refresh_promotion(self.parent)
