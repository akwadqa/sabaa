import frappe
from frappe.utils import add_days, getdate

from sabaa.sabaa.company_documents.api import (
	cancel_document,
	get_document,
	get_documents,
	renew_document,
	save_document,
)
from sabaa.sabaa.doctype.company_legal_document.test_company_legal_document import (
	DOCTYPE,
	TEST_COMPANY,
	CompanyLegalDocumentTestCase,
	make_document,
	make_test_user,
)

TODAY = getdate("2026-12-14")


def make_document_due_in(days, **values):
	return make_document(expiry_date=add_days(TODAY, days), **values)


class TestDocumentList(CompanyLegalDocumentTestCase):
	def setUp(self):
		super().setUp()
		# The local site may hold documents of its own; these tests count from zero.
		frappe.db.delete(DOCTYPE)

	def test_lists_documents_by_company_and_nearest_expiry_with_counts(self):
		with self.freeze_time(TODAY):
			later = make_document_due_in(45)
			expired = make_document_due_in(-1)
			other = make_document_due_in(10, company="_Test Company 1")
			make_document_due_in(100).cancel_document()
			data = get_documents(status="Current")

		self.assertEqual([d.name for d in data["documents"]], [expired.name, later.name, other.name])
		self.assertEqual(data["documents"][0].expiry_status, "Expired")
		counts = {count["status"]: count["count"] for count in data["counts"]}
		self.assertEqual(counts, {"Expired": 1, "Due in 30 Days": 1, "Due in 60 Days": 1, "Valid": 0})
		self.assertTrue(data["can_create"])

	def test_filters_by_company_type_and_search(self):
		sticker = make_document(document_title="Canter Sticker (99434)", document_type="Other")
		make_document(document_title="Warehouse", reference_no="CL-55120")
		make_document(company="_Test Company 1", document_title="Canter Sticker (1)")

		def names(**filters):
			return [d.name for d in get_documents(company=TEST_COMPANY, **filters)["documents"]]

		self.assertEqual(names(search="99434"), [sticker.name])
		self.assertEqual(names(document_type="Other"), [sticker.name])
		self.assertEqual(len(names(search="CL-551")), 1)

	def test_renewed_and_cancelled_have_no_expiry_status(self):
		document = make_document_due_in(-5)
		document.cancel_document()
		row = get_documents(status="Cancelled")["documents"][0]

		self.assertIsNone(row.expiry_status)


class TestDocumentDetails(CompanyLegalDocumentTestCase):
	def test_history_lists_every_copy_newest_first_and_the_edits(self):
		first = make_document(reference_no="CR-1")
		first.reference_no = "CR-2"
		# Frappe saves no version history during tests unless asked to.
		first.save(ignore_version=False)
		second = first.renew("2028-03-01")
		third = frappe.get_doc(DOCTYPE, second).renew("2029-03-01")

		details = get_document(second)

		self.assertEqual([copy.name for copy in details.copies], [third, second, first.name])
		self.assertTrue(details.can_write)
		first_edits = get_document(first.name).edits
		self.assertIn(
			{"label": "Reference Number", "old": "CR-1", "new": "CR-2"},
			[change for edit in first_edits for change in edit["changes"]],
		)


class TestDocumentWrites(CompanyLegalDocumentTestCase):
	def test_add_and_edit_a_document(self):
		values = {
			"company": TEST_COMPANY,
			"document_type": "Other",
			"document_title": "QNB ATM card",
			"expiry_date": "2027-05-01",
		}
		name = save_document(values)
		save_document({"reference_no": "ATM-1", "document_title": ""}, name=name)

		document = frappe.get_doc(DOCTYPE, name)
		self.assertEqual((document.reference_no, document.document_title), ("ATM-1", None))
		self.assertEqual(document.title, f"{TEST_COMPANY} - Other")

	def test_edit_cannot_set_status_or_previous_document(self):
		document = make_document()
		for fieldname in ("status", "previous_document", "title"):
			with self.subTest(fieldname=fieldname):
				self.assertRaises(
					frappe.PermissionError, save_document, {fieldname: "Cancelled"}, name=document.name
				)
		self.assertEqual(frappe.db.get_value(DOCTYPE, document.name, "status"), "Current")

	def test_renew_and_cancel_go_through_the_controller(self):
		document = make_document()
		new_name = renew_document(document.name, "2028-03-01")
		cancel_document(new_name)

		self.assertEqual(frappe.db.get_value(DOCTYPE, document.name, "status"), "Renewed")
		self.assertEqual(frappe.db.get_value(DOCTYPE, new_name, "status"), "Cancelled")
		self.assertRaises(frappe.ValidationError, cancel_document, new_name)


class TestPageAccess(CompanyLegalDocumentTestCase):
	def test_hr_manager_may_use_the_page_but_not_delete(self):
		document = make_document()
		frappe.set_user(make_test_user("page_hr", ["HR Manager"]))

		self.assertEqual(get_document(document.name).name, document.name)
		save_document({"reference_no": "CR-9"}, name=document.name)
		self.assertTrue(frappe.get_doc("Page", "company-documents").is_permitted())

	def test_user_without_access_is_refused_everywhere(self):
		document = make_document()
		frappe.set_user(make_test_user("page_none", ["Employee"]))
		self.assertFalse(frappe.get_doc("Page", "company-documents").is_permitted())

		calls = {
			"list": lambda: get_documents(),
			"read": lambda: get_document(document.name),
			"add": lambda: save_document(
				{"company": TEST_COMPANY, "document_type": "Other", "expiry_date": "2027-01-01"}
			),
			"edit": lambda: save_document({"reference_no": "X"}, name=document.name),
			"renew": lambda: renew_document(document.name, "2028-01-01"),
			"cancel": lambda: cancel_document(document.name),
		}
		for action, call in calls.items():
			with self.subTest(action=action):
				self.assertRaises(frappe.PermissionError, call)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DOCTYPE, document.name, "status"), "Current")
		self.assertEqual(frappe.db.get_value(DOCTYPE, document.name, "reference_no"), "CR-100")
