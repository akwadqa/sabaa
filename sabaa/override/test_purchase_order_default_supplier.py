import frappe
from frappe.tests.utils import FrappeTestCase

from sabaa.override.purchase_order_default_supplier import get_items_by_default_supplier

FILTERS = {"is_purchase_item": 1, "has_variants": 0}


class TestPurchaseOrderDefaultSupplier(FrappeTestCase):
	def setUp(self):
		self.company = frappe.defaults.get_global_default("company") or frappe.get_all("Company", pluck="name")[0]
		self.supplier_a = self.make_supplier("_Test DS Supplier A")
		self.supplier_b = self.make_supplier("_Test DS Supplier B")
		self.item_a = self.make_item("_Test DS Item A", self.supplier_a)
		self.item_b = self.make_item("_Test DS Item B", self.supplier_b)
		self.item_none = self.make_item("_Test DS Item None", None)

	def make_supplier(self, name):
		if frappe.db.exists("Supplier", name):
			return name
		return frappe.get_doc(
			{"doctype": "Supplier", "supplier_name": name, "supplier_group": "All Supplier Groups"}
		).insert().name

	def make_item(self, code, supplier):
		if frappe.db.exists("Item", code):
			frappe.delete_doc("Item", code, force=True)
		item = frappe.get_doc(
			{"doctype": "Item", "item_code": code, "item_group": "All Item Groups", "is_purchase_item": 1,
			 "stock_uom": "Nos"}
		)
		if supplier:
			item.append("item_defaults", {"company": self.company, "default_supplier": supplier})
		return item.insert().name

	def search(self, supplier, company=None):
		rows = get_items_by_default_supplier(
			"Item", "", "name", 0, 10000, {"supplier": supplier, "company": company or self.company, **FILTERS}
		)
		return [r[0] for r in rows]

	def test_only_items_with_matching_default_supplier(self):
		self.assertEqual(self.search(self.supplier_a), [self.item_a])
		self.assertEqual(self.search(self.supplier_b), [self.item_b])
		self.assertNotIn(self.item_none, self.search(self.supplier_a) + self.search(self.supplier_b))

	def test_supplier_without_items_returns_nothing(self):
		self.assertEqual(self.search(self.make_supplier("_Test DS Supplier C")), [])

	def test_other_company_returns_nothing(self):
		self.assertEqual(self.search(self.supplier_a, company="_No Such Company"), [])
