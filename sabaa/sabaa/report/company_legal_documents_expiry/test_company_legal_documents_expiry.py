# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, getdate

from sabaa.sabaa.doctype.company_legal_document.test_company_legal_document import (
	CompanyLegalDocumentTestCase,
	make_document,
	make_test_user,
)
from sabaa.sabaa.report.company_legal_documents_expiry.company_legal_documents_expiry import execute

TODAY = getdate("2026-12-14")
TITLE = "_Test CLDE Trading Group"


def make_document_due_in(days, **values):
	return make_document(document_title=TITLE, expiry_date=add_days(TODAY, days), **values)


def run_report(filters=None):
	columns, rows, _message, _chart, summary = execute(
		filters if filters is not None else {"status": "Current"}
	)
	rows = [row for row in rows if row.document_title.startswith("_Test CLDE")]
	counts = {item["label"]: item["value"] for item in summary}
	return columns, rows, counts


class TestCompanyLegalDocumentsExpiry(CompanyLegalDocumentTestCase):
	def setUp(self):
		super().setUp()
		# The local site may hold documents of its own; the tests count only from zero.
		frappe.db.delete("Company Legal Document")

	def test_one_row_per_title_with_each_date_in_its_type_column(self):
		with self.freeze_time(TODAY):
			registration = make_document_due_in(100, document_type="Commercial Registration")
			make_document_due_in(200, document_type="Insurance")
			make_document(
				document_title="_Test CLDE Canter Sticker", document_type="Other", expiry_date=TODAY
			)
			columns, rows, _counts = run_report()

		self.assertEqual(
			[column["fieldname"] for column in columns],
			[
				"document_title",
				"establishment_card",
				"commercial_registration",
				"commercial_license",
				"insurance",
				"other",
			],
		)
		self.assertEqual([row.document_title for row in rows], ["_Test CLDE Canter Sticker", TITLE])
		group_row = rows[1]
		self.assertEqual(getdate(group_row.commercial_registration), add_days(TODAY, 100))
		self.assertEqual(group_row.commercial_registration_name, registration.name)
		self.assertEqual(getdate(group_row.insurance), add_days(TODAY, 200))
		self.assertNotIn("establishment_card", group_row)
		self.assertEqual(getdate(rows[0].other), TODAY)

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
				make_document(document_title=f"_Test CLDE {days:+d}", expiry_date=add_days(TODAY, days))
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
