import frappe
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
