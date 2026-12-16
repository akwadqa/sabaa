# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import frappe
from frappe.client import get as client_get
from frappe.tests.utils import FrappeTestCase

from sabaa.sabaa.doctype.company_legal_document.company_legal_document import (
	InvalidDocumentTransitionError,
)

DOCTYPE = "Company Legal Document"
SAVEPOINT = "company_legal_document_test"
# ERPNext's test records make this company on every test site.
TEST_COMPANY = "_Test Company"


def make_document(**values):
	return frappe.get_doc(
		{
			"doctype": DOCTYPE,
			"company": TEST_COMPANY,
			"document_title": "Test Trading Group",
			"document_type": "Commercial Registration",
			"reference_no": "CR-100",
			"expiry_date": "2027-03-01",
			**values,
		}
	).insert()


def make_test_user(key, roles):
	email = f"_test_cld_{key}@example.com"
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": key,
				"send_welcome_email": 0,
				"roles": [{"role": role} for role in roles],
			}
		).insert()
	return email


def make_private_file(file_name):
	return frappe.get_doc(
		{"doctype": "File", "file_name": file_name, "content": b"test document", "is_private": 1}
	).insert()


class CompanyLegalDocumentTestCase(FrappeTestCase):
	"""Each test runs in a savepoint and as Administrator."""

	def setUp(self):
		frappe.db.savepoint(SAVEPOINT)
		self.addCleanup(lambda: frappe.db.rollback(save_point=SAVEPOINT))
		self.addCleanup(frappe.set_user, "Administrator")


class TestCompanyLegalDocument(CompanyLegalDocumentTestCase):
	def test_new_document_starts_current(self):
		other = make_document()
		document = make_document(status="Cancelled", previous_document=other.name)

		self.assertEqual(document.status, "Current")
		self.assertIsNone(document.previous_document)

	def test_required_fields(self):
		self.assertRaises(frappe.MandatoryError, make_document, expiry_date=None)
		# A new document takes the user's default company, so the empty case is checked on the meta.
		self.assertTrue(frappe.get_meta(DOCTYPE).get_field("company").reqd)

	def test_document_is_optional(self):
		document = make_document(document_title=None)
		self.assertEqual(document.status, "Current")

	def test_title_names_company_and_document(self):
		self.assertEqual(make_document().title, f"{TEST_COMPANY} - Test Trading Group")

	def test_title_names_document_type_for_the_company_own_card(self):
		document = make_document(document_title=None, document_type="Establishment Card")
		self.assertEqual(document.title, f"{TEST_COMPANY} - Establishment Card")

	def test_issue_date_after_expiry_date_is_refused(self):
		self.assertRaises(frappe.ValidationError, make_document, issue_date="2027-03-02")

	def test_issue_date_on_expiry_date_is_allowed(self):
		document = make_document(issue_date="2027-03-01")
		self.assertEqual(str(document.issue_date), "2027-03-01")

	def test_direct_status_change_is_refused(self):
		document = make_document()
		document.status = "Cancelled"

		self.assertRaises(InvalidDocumentTransitionError, document.save)

	def test_direct_previous_document_change_is_refused(self):
		document = make_document()
		document.previous_document = make_document().name

		self.assertRaises(InvalidDocumentTransitionError, document.save)

	def test_other_fields_stay_editable(self):
		document = make_document()
		document.reference_no = "CR-101"
		document.save()

		self.assertEqual(frappe.db.get_value(DOCTYPE, document.name, "reference_no"), "CR-101")


class TestRenew(CompanyLegalDocumentTestCase):
	def setUp(self):
		super().setUp()
		self.old_file = make_private_file("_test_cld_old.txt")
		self.document = make_document(
			issuing_authority="Ministry", description="Goods", attachment=self.old_file.file_url
		)

	def test_renew_makes_new_current_copy(self):
		new_name = self.document.renew("2028-03-01", issue_date="2027-02-20")
		new_copy = frappe.get_doc(DOCTYPE, new_name)

		self.assertEqual(new_copy.status, "Current")
		self.assertEqual(new_copy.previous_document, self.document.name)
		self.assertEqual(str(new_copy.expiry_date), "2028-03-01")
		self.assertEqual(str(new_copy.issue_date), "2027-02-20")
		self.assertEqual(
			(new_copy.company, new_copy.document_title, new_copy.document_type, new_copy.issuing_authority),
			(TEST_COMPANY, "Test Trading Group", "Commercial Registration", "Ministry"),
		)
		self.assertEqual(new_copy.description, "Goods")
		self.assertEqual(new_copy.reference_no, "CR-100")
		self.assertEqual(frappe.db.get_value(DOCTYPE, self.document.name, "status"), "Renewed")

	def test_renew_keeps_old_attachment_on_old_copy(self):
		new_file = make_private_file("_test_cld_new.txt")
		new_name = self.document.renew("2028-03-01", reference_no="CR-200", attachment=new_file.file_url)

		self.assertEqual(
			frappe.db.get_value(DOCTYPE, self.document.name, "attachment"), self.old_file.file_url
		)
		self.assertEqual(frappe.db.get_value(DOCTYPE, new_name, "attachment"), new_file.file_url)
		self.assertEqual(frappe.db.get_value(DOCTYPE, new_name, "reference_no"), "CR-200")
		self.assertEqual(
			frappe.db.get_value("File", new_file.name, ["attached_to_doctype", "attached_to_name"]),
			(DOCTYPE, new_name),
		)

	def test_renew_without_attachment_leaves_new_copy_empty(self):
		new_name = self.document.renew("2028-03-01")
		self.assertIsNone(frappe.db.get_value(DOCTYPE, new_name, "attachment"))

	def test_second_renew_of_same_copy_is_refused(self):
		self.document.renew("2028-03-01")

		stale = frappe.get_doc(DOCTYPE, self.document.name)
		stale.status = "Current"
		self.assertRaises(InvalidDocumentTransitionError, stale.renew, "2029-03-01")
		self.assertEqual(frappe.db.count(DOCTYPE, {"previous_document": self.document.name}), 1)

	def test_renew_of_cancelled_document_is_refused(self):
		self.document.cancel_document()
		self.assertRaises(InvalidDocumentTransitionError, self.document.renew, "2028-03-01")

	def test_renew_with_issue_date_after_expiry_date_changes_nothing(self):
		self.assertRaises(frappe.ValidationError, self.document.renew, "2028-03-01", issue_date="2028-03-02")
		self.assertEqual(frappe.db.get_value(DOCTYPE, self.document.name, "status"), "Current")


class TestCancelDocument(CompanyLegalDocumentTestCase):
	def test_cancel_sets_cancelled(self):
		document = make_document()
		document.cancel_document()

		self.assertEqual(frappe.db.get_value(DOCTYPE, document.name, "status"), "Cancelled")

	def test_cancel_of_renewed_document_is_refused(self):
		document = make_document()
		document.renew("2028-03-01")

		self.assertRaises(InvalidDocumentTransitionError, document.cancel_document)

	def test_cancel_keeps_unsaved_form_values_out(self):
		document = make_document()
		document.reference_no = "Typed but not saved"
		document.cancel_document()

		self.assertEqual(frappe.db.get_value(DOCTYPE, document.name, "reference_no"), "CR-100")


class TestPermissions(CompanyLegalDocumentTestCase):
	def test_hr_manager_can_read_create_write_and_renew(self):
		frappe.set_user(make_test_user("hr_manager", ["HR Manager"]))

		document = make_document()
		document.reference_no = "CR-101"
		document.save()
		new_name = document.renew("2028-03-01")

		self.assertEqual(client_get(DOCTYPE, new_name)["previous_document"], document.name)

	def test_hr_manager_cannot_delete(self):
		document = make_document()
		frappe.set_user(make_test_user("hr_manager", ["HR Manager"]))

		self.assertRaises(frappe.PermissionError, frappe.delete_doc, DOCTYPE, document.name)

	def test_user_without_role_cannot_read_renew_or_cancel(self):
		document = make_document()
		frappe.set_user(make_test_user("no_access", ["Employee"]))

		self.assertRaises(frappe.PermissionError, client_get, DOCTYPE, document.name)
		self.assertRaises(frappe.PermissionError, document.renew, "2028-03-01")
		self.assertRaises(frappe.PermissionError, document.cancel_document)
		self.assertEqual(frappe.db.get_value(DOCTYPE, document.name, "status"), "Current")
