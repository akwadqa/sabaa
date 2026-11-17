from contextlib import contextmanager

import frappe
from erpnext.accounts.doctype.pricing_rule.utils import get_applied_pricing_rules
from erpnext.stock.get_item_details import get_price_list_rate
from frappe import _
from frappe.query_builder import DocType
from frappe.utils import flt, getdate

from sabaa.sabaa.promotion import PromotionLimitError
from sabaa.sabaa.promotion.counter import PromotionRow


def get_row_promotion_rules(row, promotion_rules: set[str]) -> list[str]:
	return [rule for rule in get_applied_pricing_rules(row.get("pricing_rules")) if rule in promotion_rules]


def row_counts(doc, row) -> bool:
	"""Whether a document row counts toward its promotion.

	A Sales Invoice row made from a Sales Order (directly or through a Delivery Note) was counted on the
	order. A return row counts only when it is linked to the sale row it returns.
	"""
	if doc.get("is_return"):
		return bool(row.get("sales_invoice_item"))
	return not (doc.doctype == "Sales Invoice" and row.get("so_detail"))


def get_counted_rows(doc) -> list[tuple[float, list[str]]]:
	"""(qty, applied pricing rules) of every row that counts. A return row has a negative qty and the
	rules of the submitted sale row it returns."""
	rows = [row for row in doc.items if row_counts(doc, row)]
	if not doc.get("is_return"):
		return [(flt(row.qty), get_applied_pricing_rules(row.get("pricing_rules"))) for row in rows]

	if not rows:
		return []

	item, invoice = DocType("Sales Invoice Item"), DocType("Sales Invoice")
	originals = (
		frappe.qb.from_(item)
		.join(invoice)
		.on(invoice.name == item.parent)
		.select(item.name, item.pricing_rules)
		.where(
			item.name.isin(list({row.sales_invoice_item for row in rows}))
			& (invoice.docstatus == 1)
			& (invoice.is_return == 0)
		)
		.run(as_dict=True)
	)
	rules_by_row = {row.name: get_applied_pricing_rules(row.pricing_rules) for row in originals}
	return [
		(flt(row.qty), rules_by_row[row.sales_invoice_item])
		for row in rows
		if row.sales_invoice_item in rules_by_row
	]


class DocumentPromotions:
	"""The promotion rows that one Sales Invoice or Sales Order counts toward, resolved once per hook.

	Every promotion rule on the counted rows maps to the live rule of its amended chain (the rule of the
	last submitted amendment): an amended promotion keeps the count of its originals.
	"""

	def __init__(self, doc):
		self.counted_rows = get_counted_rows(doc)
		self.live_rule_by_rule = {}
		self.live_rules = []

		applied = {rule for qty, rules in self.counted_rows for rule in rules}
		if not applied:
			return

		promotion_rules = frappe.get_all(
			"Pricing Rule",
			filters={"name": ("in", list(applied)), "sales_promotion": ("is", "set")},
			pluck="name",
		)
		live = set()
		for rule in promotion_rules:
			promotion, live_rule = PromotionRow(rule).get_live_rule()
			self.live_rule_by_rule[rule] = live_rule
			live.add((promotion, live_rule))

		# sorted by (live Sales Promotion, rule): one global lock order across documents
		self.live_rules = [rule for promotion, rule in sorted(live)]

	def get_qty(self, live_rule: str) -> float:
		"""Counted qty of the document for a live row. A draft can still carry an older rule of the same
		item and UOM, so every rule that resolves to the live row is summed."""
		return sum(
			qty
			for qty, rules in self.counted_rows
			if any(self.live_rule_by_rule.get(rule) == live_rule for rule in rules)
		)


def get_promotion_rules(doc) -> list[str]:
	"""Live promotion rules the document counts toward, sorted by (Sales Promotion, rule)."""
	return DocumentPromotions(doc).live_rules


def throw_lock_conflict() -> None:
	frappe.throw(
		_("Another sale of this promotion is being saved at the same time. Send the order again."),
		exc=PromotionLimitError,
	)


@contextmanager
def lock_conflict_message():
	"""Show a retry message when the promotion row lock conflicts with another sale.

	Frappe raises QueryDeadlockError for a deadlock and for a snapshot conflict (ER_CHECKREAD).
	"""
	try:
		yield
	except frappe.QueryDeadlockError:
		throw_lock_conflict()


def keep_return_price(doc, method=None) -> None:
	"""before_validate hook of Sales Invoice. A return made against an invoice refunds the original price,
	as ERPNext desk returns do: the Mobile return API copies the rate but leaves pricing rules on."""
	if doc.get("is_return") and doc.get("return_against"):
		doc.ignore_pricing_rule = 1


def block_over_limit(doc, method=None) -> None:
	"""before_submit hook of Sales Invoice and Sales Order. The row lock holds until on_submit counts."""
	if doc.get("is_return"):
		return

	promotions = DocumentPromotions(doc)
	for live_rule in promotions.live_rules:
		with lock_conflict_message():
			row = PromotionRow(live_rule, for_update=True)

		if not row.is_active:
			# the promotion was cancelled or ended after the guard ran
			throw_lock_conflict()

		if promotions.get_qty(live_rule) > row.remaining:
			remaining = frappe.format(row.remaining, {"fieldtype": "Float"})
			frappe.throw(
				_(
					"Only {0} {1} of {2} are left at the promotion price in {3}. "
					"Lower the quantity to {0} or less."
				).format(remaining, row.uom, row.item_code, row.title),
				exc=PromotionLimitError,
			)


def update_promotion_counts(doc, method=None) -> None:
	"""on_submit and on_cancel hook of Sales Invoice and Sales Order.

	Adds the document's counted qty to the locked qty_sold (subtracts it on cancel). A recount would read
	a snapshot and miss sales that other transactions committed after it.
	"""
	sign = -1 if doc.docstatus == 2 else 1
	promotions = DocumentPromotions(doc)
	for live_rule in promotions.live_rules:
		with lock_conflict_message():
			PromotionRow(live_rule, for_update=True).add_sold_qty(sign * promotions.get_qty(live_rule))


def keep_ordered_promotion_price(doc, method=None) -> None:
	"""before_validate hook of Sales Invoice and Delivery Note.

	ERPNext prices a row made from a Sales Order again with the rules active now. A row keeps the Sales
	Promotion rules and the price of its Sales Order row: a promotion that ended after the order is put back,
	and a promotion the order did not have is removed (the row is not counted, so it must not sell at a
	promotion price). Plain Pricing Rules stay with ERPNext. A document with "Ignore Pricing Rule" ticked is
	left alone: that is how a user sets another price, because ERPNext applies the rules of a row again on
	every save.
	"""
	if doc.get("is_return") or doc.get("ignore_pricing_rule"):
		return

	rows = [row for row in doc.items if row.get("so_detail")]
	if not rows:
		return

	order_rows = {
		order_row.name: order_row
		for order_row in frappe.get_all(
			"Sales Order Item",
			filters={"name": ("in", [row.so_detail for row in rows])},
			fields=[
				"name",
				"item_code",
				"uom",
				"pricing_rules",
				"price_list_rate",
				"rate",
				"discount_percentage",
				"discount_amount",
			],
		)
	}
	applied = {
		name: get_applied_pricing_rules(order_row.pricing_rules) for name, order_row in order_rows.items()
	}
	all_rules = {rule for rules in applied.values() for rule in rules}
	all_rules.update(rule for row in rows for rule in get_applied_pricing_rules(row.get("pricing_rules")))
	if not all_rules:
		return

	promotion_rules = set(
		frappe.get_all(
			"Pricing Rule",
			filters={
				"name": ("in", list(all_rules)),
				"sales_promotion": ("is", "set"),
			},
			pluck="name",
		)
	)

	for row in rows:
		order_row = order_rows.get(row.so_detail)
		if not order_row or (row.item_code, row.uom) != (order_row.item_code, order_row.uom):
			continue

		ordered_rules = [rule for rule in applied[row.so_detail] if rule in promotion_rules]
		keep_order_row_promotions(doc, row, order_row, ordered_rules, promotion_rules)


def keep_order_row_promotions(
	doc, row, order_row, ordered_rules: list[str], promotion_rules: set[str]
) -> None:
	"""Give the row the promotion rules and the price of its Sales Order row when its promotion rules
	differ."""
	current_rules = get_applied_pricing_rules(row.get("pricing_rules"))
	missing = [rule for rule in ordered_rules if rule not in current_rules]
	extra = [rule for rule in current_rules if rule in promotion_rules and rule not in ordered_rules]
	if not missing and not extra:
		return

	for field in ("price_list_rate", "rate", "discount_percentage", "discount_amount"):
		row.set(field, order_row[field])

	# "[]" when no rule is left: ERPNext then keeps the copied price instead of looking for rules again
	row.pricing_rules = frappe.as_json([rule for rule in current_rules if rule not in extra] + missing)

	if doc.meta.has_field("pricing_rules"):
		update_pricing_rule_details(doc, row, missing, extra)


def update_pricing_rule_details(doc, row, added: list[str], removed: list[str]) -> None:
	details = [
		detail
		for detail in doc.get("pricing_rules") or []
		if not (detail.child_docname == row.name and detail.pricing_rule in removed)
	]
	existing = {detail.pricing_rule for detail in details if detail.child_docname == row.name}
	doc.set("pricing_rules", details)
	for rule in added:
		if rule not in existing:
			doc.append(
				"pricing_rules",
				{
					"pricing_rule": rule,
					"item_code": row.item_code,
					"child_docname": row.name,
					"rule_applied": 1,
				},
			)


def drop_ended_promotions(doc, method=None) -> None:
	"""before_validate hook of Sales Invoice and Sales Order.

	A draft row that still carries a promotion rule that is disabled or past its end date goes back to the
	normal price. A Sales Invoice row made from a Sales Order keeps the price it was ordered at.
	"""
	if doc.get("is_return"):
		return

	rows = [row for row in doc.items if row_counts(doc, row) and row.get("pricing_rules")]
	ended_rules = get_ended_promotion_rules(doc, rows)
	if not ended_rules:
		return

	stripped_rows = set()
	messages = []
	for row in rows:
		applied = get_applied_pricing_rules(row.pricing_rules)
		remaining = [rule for rule in applied if rule not in ended_rules]
		if len(remaining) == len(applied):
			continue

		# a Rate rule wrote its rate into price_list_rate: fetch the normal price again.
		# A Discount rule leaves price_list_rate as it is.
		if any(is_rate_rule(rule) for rule in applied if rule in ended_rules):
			row.price_list_rate = get_normal_price_list_rate(doc, row)
		row.pricing_rules = frappe.as_json(remaining) if remaining else ""
		row.discount_percentage = 0
		row.discount_amount = 0
		row.rate = 0
		stripped_rows.add(row.name)
		messages.append(
			_("Row {0} ({1}): the promotion has ended for this row.").format(row.idx, row.item_code)
		)

	if not messages:
		return

	doc.set(
		"pricing_rules",
		[
			detail
			for detail in doc.get("pricing_rules") or []
			if not (detail.child_docname in stripped_rows and detail.pricing_rule in ended_rules)
		],
	)
	frappe.msgprint("<br>".join(messages))


def get_ended_promotion_rules(doc, rows) -> set[str]:
	"""Promotion rules on the rows that are disabled or end before the document date."""
	applied = {rule for row in rows for rule in get_applied_pricing_rules(row.pricing_rules)}
	if not applied:
		return set()

	document_date = getdate(doc.get("posting_date") or doc.get("transaction_date"))
	return {
		rule.name
		for rule in frappe.get_all(
			"Pricing Rule",
			filters={"name": ("in", list(applied)), "sales_promotion": ("is", "set")},
			fields=["name", "disable", "valid_upto"],
		)
		if rule.disable or (rule.valid_upto and getdate(rule.valid_upto) < document_date)
	}


def is_rate_rule(rule: str) -> bool:
	return frappe.get_cached_value("Pricing Rule", rule, "rate_or_discount") == "Rate"


def get_normal_price_list_rate(doc, row) -> float:
	"""Price list rate of the row without pricing rules, fetched as ERPNext does when it removes a Rate
	rule: the document price list first, then the Selling Settings default when the fallback is on.
	Refuses the save when the item has no price, so the row is not sold at rate 0."""
	price_list = doc.get("selling_price_list")
	args = frappe._dict(
		doctype=doc.doctype,
		parenttype=doc.doctype,
		company=doc.company,
		customer=doc.get("customer"),
		currency=doc.get("currency"),
		conversion_rate=doc.get("conversion_rate"),
		price_list=price_list,
		price_list_currency=doc.get("price_list_currency"),
		plc_conversion_rate=doc.get("plc_conversion_rate"),
		transaction_date=doc.get("posting_date") or doc.get("transaction_date"),
		transaction_type="selling",
		item_code=row.item_code,
		uom=row.uom,
		stock_uom=row.get("stock_uom"),
		conversion_factor=flt(row.conversion_factor) or 1,
		qty=row.qty,
		batch_no=row.get("batch_no"),
		price_list_rate=0,
		rate=0,
	)
	item = frappe.get_cached_doc("Item", row.item_code)
	price = get_price_list_rate(args, item)
	if price.get("price_list_rate") is None and frappe.get_single_value(
		"Selling Settings", "fallback_to_default_price_list"
	):
		price_list = args.price_list = frappe.get_single_value("Selling Settings", "selling_price_list")
		args.price_list_uom_dependant = None
		price = get_price_list_rate(args, item)

	if not flt(price.get("price_list_rate")):
		frappe.throw(
			_(
				"Row {0} ({1}): the promotion has ended and the item has no price in price list {2}. "
				"Add an Item Price for this item, or remove the row and add it again."
			).format(row.idx, row.item_code, price_list),
			exc=PromotionLimitError,
		)
	return flt(price.price_list_rate)


def refuse_promotion_row_update(row, method=None) -> None:
	"""before_update_after_submit and before_cancel hook of Sales Order Item.

	ERPNext "Update Items" saves and deletes the rows of a submitted Sales Order one by one before it saves
	the order as an update after submit, so the block and the count do not run. A Sales Order hook would
	compare rows that are already saved; only these row events see the change. ERPNext saves or cancels a
	submitted Sales Order Item on its own only on this path.
	"""
	before = row.get_doc_before_save()
	rules = get_applied_pricing_rules(row.get("pricing_rules"))
	if before:
		rules += get_applied_pricing_rules(before.get("pricing_rules"))

	is_qty_changed = row.docstatus == 2 or not before or flt(before.qty) != flt(row.qty)
	if not rules or not is_qty_changed:
		return

	if frappe.get_all(
		"Pricing Rule", filters={"name": ("in", rules), "sales_promotion": ("is", "set")}, limit=1
	):
		frappe.throw(
			_(
				"Row {0} ({1}) has a promotion price. Quantities on promotion rows cannot be changed with "
				"Update Items. Cancel and amend the order instead."
			).format(row.idx, row.item_code),
			exc=PromotionLimitError,
		)
