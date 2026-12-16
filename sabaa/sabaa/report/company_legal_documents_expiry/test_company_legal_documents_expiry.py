# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, getdate

from sabaa.sabaa.doctype.company_legal_document.test_company_legal_document import (
	TEST_COMPANY,
	CompanyLegalDocumentTestCase,
	make_document,
	make_test_user,
)
from sabaa.sabaa.report.company_legal_documents_expiry.company_legal_documents_expiry import execute

TODAY = getdate("2026-12-14")
TITLE = "_Test CLDE Trading Group"


def make_document_due_in(days, **values):
	values.setdefault("document_title", TITLE)
	return make_document(expiry_date=add_days(TODAY, days), **values)


def run_report(filters=None):
	columns, rows, _message, _chart, summary = execute(
		filters if filters is not None else {"status": "Current"}
	)
	counts = {item["label"]: item["value"] for item in summary}
	return columns, rows, counts


class TestCompanyLegalDocumentsExpiry(CompanyLegalDocumentTestCase):
	def setUp(self):
		super().setUp()
		# The local site may hold documents of its own; the tests count only from zero.
		frappe.db.delete("Company Legal Document")

	def test_rows_per_company_and_document_with_each_date_in_its_type_column(self):
		other_company = "_Test Company 1"
		with self.freeze_time(TODAY):
			card = make_document_due_in(100, document_title=None, document_type="Establishment Card")
			make_document_due_in(200, document_title=None, document_type="Insurance")
			sticker = make_document_due_in(0, document_title="_Test CLDE Sticker", document_type="Other")
			make_document_due_in(50, company=other_company, document_title=None)
			columns, rows, _counts = run_report()

		self.assertEqual(
			[column["fieldname"] for column in columns],
			[
				"company",
				"document_title",
				"establishment_card",
				"commercial_registration",
				"commercial_license",
				"insurance",
				"other",
			],
		)
		self.assertEqual(
			[(row.company, row.document_title) for row in rows],
			[(TEST_COMPANY, ""), (TEST_COMPANY, "_Test CLDE Sticker"), (other_company, "")],
		)
		own_row = rows[0]
		self.assertEqual(getdate(own_row.establishment_card), add_days(TODAY, 100))
		self.assertEqual(own_row.establishment_card_name, card.name)
		self.assertEqual(getdate(own_row.insurance), add_days(TODAY, 200))
		self.assertNotIn("other", own_row)
		self.assertEqual(rows[1].other_name, sticker.name)
		self.assertEqual(getdate(rows[2].commercial_registration), add_days(TODAY, 50))

	def test_rows_carry_the_description_for_the_print(self):
		make_document_due_in(900, document_title="_Test CLDE Trademark", description="Meat, fish (Class 29)")
		_columns, rows, _counts = run_report()

		self.assertEqual(rows[0].description, "Meat, fish (Class 29)")

	def test_counts_and_colours_on_each_side_of_the_limits(self):
		cases = {
			-1: "Expired",
			0: "Due in 30 Days",
			30: "Due in 30 Days",
			31: "Due in 60 Days",
			60: "Due in 60 Days",
			61: "Valid",
		}
		with self.freeze_time(TODAY):
			for days in cases:
				make_document_due_in(days, document_title=f"_Test CLDE {days:+d}")
			_columns, rows, counts = run_report()

		self.assertEqual(counts, {"Expired": 1, "Due in 30 Days": 2, "Due in 60 Days": 2, "Valid": 1})
		statuses = {row.document_title: row.commercial_registration_status for row in rows}
		self.assertEqual(statuses, {f"_Test CLDE {days:+d}": status for days, status in cases.items()})
		self.assertEqual(rows[0].commercial_registration_color, "red")

	def test_default_filter_leaves_out_renewed_and_cancelled(self):
		with self.freeze_time(TODAY):
			old_copy = make_document_due_in(-5)
			new_name = old_copy.renew(expiry_date=str(add_days(TODAY, 300)))
			make_document_due_in(-3, document_type="Insurance").cancel_document()
			_columns, rows, counts = run_report()

		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].commercial_registration_name, new_name)
		self.assertNotIn("insurance", rows[0])
		self.assertEqual(counts, {"Expired": 0, "Due in 30 Days": 0, "Due in 60 Days": 0, "Valid": 1})

	def test_all_statuses_keep_two_copies_of_one_type_in_separate_rows(self):
		with self.freeze_time(TODAY):
			old_copy = make_document_due_in(-5)
			new_name = old_copy.renew(expiry_date=str(add_days(TODAY, 300)))
			_columns, rows, counts = run_report({"status": ""})

		self.assertEqual([row.commercial_registration_name for row in rows], [old_copy.name, new_name])
		self.assertEqual(counts["Expired"] + counts["Valid"], 2)

	def test_user_without_access_is_refused(self):
		make_document_due_in(10)
		frappe.set_user(make_test_user("no_access", ["Employee"]))
		with self.assertRaises(frappe.PermissionError):
			execute({"status": "Current"})
