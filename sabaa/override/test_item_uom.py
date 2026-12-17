import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from sabaa.override.item_uom import get_allowed_uoms, item_uom_query, validate_item_uoms

PCS_ONLY = "_Test UOM Pcs Only"  # like MR-MILK-00022: only Pcs
PCS_CTN = "_Test UOM Pcs Ctn"  # Pcs, and 1 Ctn = 24 Pcs
CUSTOMER = "_Test UOM Customer"
DOCTYPES = ("Sales Invoice", "Delivery Note", "Sales Order")


def make_item(item_code, uoms=None, **fields):
	if frappe.db.exists("Item", item_code):
		frappe.delete_doc("Item", item_code, force=True)
	item = frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": item_code,
			"item_group": "All Item Groups",
			"stock_uom": "Pcs",
			"is_stock_item": 0,
			**fields,
		}
	)
	for uom, factor in (uoms or {}).items():
		item.append("uoms", {"uom": uom, "conversion_factor": factor})
	return item.insert()


class TestItemUOM(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company = (
			frappe.defaults.get_global_default("company") or frappe.get_all("Company", pluck="name")[0]
		)
		for uom in ("Pcs", "Ctn"):
			if not frappe.db.exists("UOM", uom):
				frappe.get_doc({"doctype": "UOM", "uom_name": uom}).insert()
		if not frappe.db.exists("Customer", CUSTOMER):
			frappe.get_doc(
				{
					"doctype": "Customer",
					"customer_name": CUSTOMER,
					"customer_group": frappe.get_all(
						"Customer Group", {"is_group": 0}, pluck="name", limit=1
					)[0],
				}
			).insert()

		make_item(PCS_ONLY)
		make_item(PCS_CTN, {"Ctn": 24})

	def make_doc(self, doctype, item_code, uom):
		"""An unsaved draft of doctype with one row of item_code in uom, as typed on the Desk."""
		doc = frappe.get_doc(
			{
				"doctype": doctype,
				"company": self.company,
				"customer": CUSTOMER,
				"delivery_date": add_days(nowdate(), 1),
				"items": [{"item_code": item_code, "uom": uom, "qty": 1, "rate": 10}],
			}
		)
		doc.set_missing_values()
		doc.items[0].uom = uom
		return doc

	def test_unset_uom_blocks_save(self):
		for doctype in DOCTYPES:
			with self.subTest(doctype=doctype):
				doc = self.make_doc(doctype, PCS_ONLY, "Ctn")
				with self.assertRaisesRegex(frappe.ValidationError, "UOM .*Ctn.* is not set for Item"):
					doc.insert()

	def test_unset_uom_blocks_submit(self):
		for doctype in DOCTYPES:
			with self.subTest(doctype=doctype):
				doc = self.make_doc(doctype, PCS_ONLY, "Pcs")
				doc.insert()
				doc.items[0].uom = "Ctn"
				with self.assertRaisesRegex(frappe.ValidationError, "UOM .*Ctn.* is not set for Item"):
					doc.submit()

	def test_item_uoms_are_allowed(self):
		for doctype in DOCTYPES:
			for uom, factor in (("Pcs", 1), ("Ctn", 24)):
				with self.subTest(doctype=doctype, uom=uom):
					doc = self.make_doc(doctype, PCS_CTN, uom)
					doc.insert()
					self.assertEqual(doc.items[0].conversion_factor, factor)

	def test_error_lists_allowed_uoms(self):
		doc = self.make_doc("Sales Invoice", PCS_CTN, "Box" if frappe.db.exists("UOM", "Box") else "Nos")
		with self.assertRaisesRegex(frappe.ValidationError, "Allowed UOMs: Ctn, Pcs"):
			doc.insert()

	def test_return_against_document_is_not_checked(self):
		# A return must mirror the UOMs of the document it returns, even old wrong ones.
		doc = frappe._dict(
			is_return=1,
			return_against="SINV-0001",
			items=[frappe._dict(idx=1, item_code=PCS_ONLY, uom="Ctn")],
		)
		validate_item_uoms(doc)

	def test_variant_inherits_template_uoms(self):
		template = make_item("_Test UOM Template", {"Ctn": 12})
		variant = make_item("_Test UOM Variant")
		frappe.db.set_value("Item", variant.name, "variant_of", template.name)

		self.assertEqual(get_allowed_uoms([variant.name])[variant.name], {"Pcs", "Ctn"})

	def test_uom_query_lists_item_uoms_only(self):
		self.assertEqual(item_uom_query("UOM", "", "name", 0, 20, {"item_code": PCS_CTN}), [["Ctn"], ["Pcs"]])
		self.assertEqual(item_uom_query("UOM", "", "name", 0, 20, {"item_code": PCS_ONLY}), [["Pcs"]])
		self.assertEqual(item_uom_query("UOM", "ct", "name", 0, 20, {"item_code": PCS_CTN}), [["Ctn"]])
		self.assertEqual(item_uom_query("UOM", "", "name", 0, 20, {}), [])
