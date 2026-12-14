"""Endpoints of the Company Documents page (design decision 11).

Each checks access first. Writes go through the DocType's controller, so its checks apply.
"""

import frappe
from frappe import _

from sabaa.sabaa.company_documents.page_data import (
	DOCTYPE,
	get_counts,
	get_document_details,
	get_document_rows,
)

# Status and Previous Document change only through Renew and Cancel Document (design decision 3).
EDITABLE_FIELDS = (
	"company",
	"document_title",
	"document_type",
	"reference_no",
	"issuing_authority",
	"issue_date",
	"expiry_date",
	"description",
	"attachment",
)


@frappe.whitelist(methods=["GET"])
def get_documents(
	company: str | None = None,
	document_type: str | None = None,
	status: str | None = None,
	search: str | None = None,
) -> dict:
	frappe.has_permission(DOCTYPE, "read", throw=True)
	filters = frappe._dict(company=company, document_type=document_type, status=status, search=search)
	documents = get_document_rows(filters)
	return {
		"documents": documents,
		"counts": get_counts(documents),
		"can_create": frappe.has_permission(DOCTYPE, "create"),
	}


@frappe.whitelist(methods=["GET"])
def get_document(name: str) -> dict:
	frappe.has_permission(DOCTYPE, "read", throw=True)
	doc = frappe.get_doc(DOCTYPE, name)
	doc.check_permission("read")
	return get_document_details(doc)


@frappe.whitelist(methods=["POST"])
def save_document(values: dict | str, name: str | None = None) -> str:
	"""Add a document, or edit one when name is given."""
	values = get_editable_values(values)
	if name:
		doc = frappe.get_doc(DOCTYPE, name)
		doc.check_permission("write")
		doc.update(values)
		doc.save()
	else:
		doc = frappe.new_doc(DOCTYPE)
		doc.update(values)
		doc.insert()
	return doc.name


@frappe.whitelist(methods=["POST"])
def renew_document(
	name: str,
	expiry_date: str,
	reference_no: str | None = None,
	issue_date: str | None = None,
	attachment: str | None = None,
) -> str:
	frappe.has_permission(DOCTYPE, "write", throw=True)
	doc = frappe.get_doc(DOCTYPE, name)
	return doc.renew(expiry_date, reference_no=reference_no, issue_date=issue_date, attachment=attachment)


@frappe.whitelist(methods=["POST"])
def cancel_document(name: str) -> None:
	frappe.has_permission(DOCTYPE, "write", throw=True)
	frappe.get_doc(DOCTYPE, name).cancel_document()


def get_editable_values(values):
	values = frappe.parse_json(values) or {}
	unknown = set(values) - set(EDITABLE_FIELDS)
	if unknown:
		frappe.throw(
			_("These fields cannot be set here: {0}").format(", ".join(sorted(unknown))),
			exc=frappe.PermissionError,
		)
	return {fieldname: values[fieldname] or None for fieldname in values}
