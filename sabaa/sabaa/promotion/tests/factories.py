import frappe
from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return
from frappe.utils import today

PRICE_LIST = "Standard Selling (Ministry)"
COMPANY = "Saba Trading Group"
ITEM_GROUP = "Canned Food"

ROW_DEFAULTS = {
	"uom": "Pcs",
	"rate_or_discount": "Discount Percentage",
	"discount_percentage": 10,
	"qty_limit": 100,
}


def make_test_item(stock_uom: str = "Pcs", uoms: list[dict] | None = None) -> str:
	item = frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": f"_Test Promo Item {frappe.generate_hash(length=8)}",
			"item_name": "Test Promo Item",
			"item_group": ITEM_GROUP,
			"stock_uom": stock_uom,
			"is_stock_item": 1,
			"is_sales_item": 1,
			"uoms": [{"uom": stock_uom, "conversion_factor": 1}, *(uoms or [])],
		}
	)
	item.insert()
	return item.name


def set_item_price(item_code: str, rate: float, uom: str = "Pcs") -> None:
	frappe.get_doc(
		{
			"doctype": "Item Price",
			"item_code": item_code,
			"price_list": PRICE_LIST,
			"uom": uom,
			"price_list_rate": rate,
		}
	).insert()


def make_sales_promotion(rows: list[dict] | None = None, days=7, valid_from=None, submit=True, **fields):
	promo = frappe.get_doc(
		{
			"doctype": "Sales Promotion",
			"title": "Test Promotion",
			"company": COMPANY,
			"valid_from": valid_from or today(),
			"promotion_days": days,
			"items": [{**ROW_DEFAULTS, **row} for row in rows or []],
			**fields,
		}
	)
	promo.insert()
	if submit:
		promo.submit()
	return promo


def get_customer() -> str:
	return frappe.db.get_value("Customer", {"disabled": 0}, "name", order_by="name")


def make_transaction(doctype: str, item_code: str, qty: float, uom: str, submit: bool, **fields):
	doc = frappe.get_doc(
		{
			"doctype": doctype,
			"company": COMPANY,
			"customer": get_customer(),
			"selling_price_list": PRICE_LIST,
			"items": [{"item_code": item_code, "qty": qty, "uom": uom}],
			**fields,
		}
	)
	doc.insert()
	if submit:
		doc.submit()
	return doc


def make_invoice(item_code: str, qty: float, uom: str = "Pcs", submit: bool = True, **fields):
	return make_transaction(
		"Sales Invoice", item_code, qty, uom, submit, update_stock=0, set_posting_time=0, **fields
	)


def make_sales_order(item_code: str, qty: float, uom: str = "Pcs", submit: bool = True, **fields):
	warehouse = frappe.db.get_value("Warehouse", {"company": COMPANY, "is_group": 0}, "name")
	return make_transaction(
		"Sales Order", item_code, qty, uom, submit, delivery_date=today(), set_warehouse=warehouse, **fields
	)


def make_return(invoice, qty: float, linked: bool = True):
	"""Submit a credit note for `qty` (positive) of the first row of `invoice`."""
	if linked:
		credit_note = make_sales_return(invoice.name)
	else:
		credit_note = frappe.get_doc(
			{
				"doctype": "Sales Invoice",
				"company": COMPANY,
				"customer": invoice.customer,
				"selling_price_list": PRICE_LIST,
				"is_return": 1,
				"update_stock": 0,
				"items": [{"item_code": invoice.items[0].item_code, "qty": 0, "uom": invoice.items[0].uom}],
			}
		)
	row = credit_note.items[0]
	row.qty = -abs(qty)
	row.stock_qty = row.qty * (row.conversion_factor or 1)
	credit_note.update_stock = 0
	credit_note.insert()
	credit_note.submit()
	return credit_note
