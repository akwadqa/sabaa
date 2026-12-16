# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _

from sabaa.sabaa.company_documents.expiry_status import (
	DUE_IN_30_DAYS,
	DUE_IN_60_DAYS,
	EXPIRED,
	VALID,
	get_expiry_status,
)

DOCTYPE = "Company Legal Document"
# The columns of the PDF "Company Legal Documents Expiration Date" (design decision 8).
DOCUMENT_TYPES = (
	"Establishment Card",
	"Commercial Registration",
	"Commercial License",
	"Insurance",
	"Other",
)
SUMMARY_ORDER = (EXPIRED, DUE_IN_30_DAYS, DUE_IN_60_DAYS, VALID)


def execute(filters=None):
	"""One row per Company and Document, one date column per document type."""
	documents = get_documents(frappe._dict(filters or {}))
	return get_columns(), get_rows(documents), None, None, get_summary(documents)


def get_columns():
	columns = [
		{
			"label": _("Company"),
			"fieldname": "company",
			"fieldtype": "Link",
			"options": "Company",
			"width": 200,
		},
		{
			"label": _("Document"),
			"fieldname": "document_title",
			"fieldtype": "Data",
			# The datatable right-aligns a column whose first value is empty.
			"align": "left",
			"width": 220,
		},
	]
	for document_type in DOCUMENT_TYPES:
		columns.append(
			{
				"label": _(document_type),
				"fieldname": frappe.scrub(document_type),
				"fieldtype": "Date",
				"width": 215,
			}
		)
	return columns


def get_documents(filters):
	# get_list applies the user's permissions on the DocType.
	documents = frappe.get_list(
		DOCTYPE,
		filters={"status": filters.status} if filters.status else {},
		fields=["name", "company", "document_title", "document_type", "expiry_date", "description"],
		# The company's own cards (no Document) come first in each company, as in the PDF.
		order_by="company asc, document_title asc, expiry_date asc",
	)
	for document in documents:
		document.expiry_status = get_expiry_status(document.expiry_date)
	return documents


def get_rows(documents):
	rows_by_key = {}
	for document in documents:
		key_rows = rows_by_key.setdefault((document.company, document.document_title or ""), [])
		set_cell(get_free_row(key_rows, document), document)
	return [row for key_rows in rows_by_key.values() for row in key_rows]


def get_free_row(key_rows, document):
	"""The first row of this company and document whose column is still empty; a new row when
	all are taken.

	Two copies of the same type (a Renewed copy and its renewal, or two insurances) each keep
	their date instead of one hiding the other."""
	fieldname = frappe.scrub(document.document_type)
	for row in key_rows:
		if fieldname not in row:
			return row

	row = frappe._dict(company=document.company, document_title=document.document_title or "")
	key_rows.append(row)
	return row


def set_cell(row, document):
	fieldname = frappe.scrub(document.document_type)
	row[fieldname] = document.expiry_date
	# The formatter links the date to its record and colours it with its status.
	row[f"{fieldname}_name"] = document.name
	row[f"{fieldname}_status"] = _(document.expiry_status.label)
	row[f"{fieldname}_color"] = document.expiry_status.color
	# The print shows a trademark's goods under its name, as in the PDF.
	if document.description and not row.get("description"):
		row.description = document.description


def get_summary(documents):
	counts = {expiry_status: 0 for expiry_status in SUMMARY_ORDER}
	for document in documents:
		counts[document.expiry_status] += 1

	return [
		{
			"value": count,
			"label": _(expiry_status.label),
			"indicator": expiry_status.color,
			"datatype": "Int",
		}
		for expiry_status, count in counts.items()
	]
