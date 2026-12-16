"""Data of the Company Documents page (design decision 11): the list, its counts and the history."""

import frappe
from frappe import _
from frappe.utils import get_fullname

from sabaa.sabaa.company_documents.expiry_status import (
	DUE_IN_30_DAYS,
	DUE_IN_60_DAYS,
	EXPIRED,
	VALID,
	get_expiry_status,
)

DOCTYPE = "Company Legal Document"
COUNT_ORDER = (EXPIRED, DUE_IN_30_DAYS, DUE_IN_60_DAYS, VALID)
LIST_FIELDS = (
	"name",
	"company",
	"document_title",
	"document_type",
	"reference_no",
	"expiry_date",
	"status",
)
DETAIL_FIELDS = (
	*LIST_FIELDS,
	"issuing_authority",
	"issue_date",
	"description",
	"attachment",
	"previous_document",
	"title",
)
MAX_EDITS = 20


def get_document_rows(filters):
	"""Documents the user may read, by company and nearest expiry first, with their expiry status."""
	documents = frappe.get_list(
		DOCTYPE,
		filters=get_list_filters(filters),
		or_filters=get_search_filters(filters.search),
		fields=list(LIST_FIELDS),
		order_by="company asc, expiry_date asc",
		limit_page_length=0,
	)
	for document in documents:
		set_expiry_status(document)
	return documents


def get_list_filters(filters):
	return {
		fieldname: filters[fieldname]
		for fieldname in ("company", "document_type", "status")
		if filters.get(fieldname)
	}


def get_search_filters(search):
	if not search:
		return None
	pattern = f"%{search}%"
	return [["title", "like", pattern], ["reference_no", "like", pattern]]


def set_expiry_status(document):
	expiry_status = get_expiry_status(document.expiry_date)
	# The expiry status matters only while a document is Current (design decision 3).
	document.expiry_status = expiry_status.label if document.status == "Current" else None
	document.expiry_status_label = _(expiry_status.label)
	document.expiry_color = expiry_status.color


def get_counts(documents):
	counts = {expiry_status.label: 0 for expiry_status in COUNT_ORDER}
	for document in documents:
		if document.expiry_status:
			counts[document.expiry_status] += 1

	return [
		{
			"status": status.label,
			"label": _(status.label),
			"color": status.color,
			"count": counts[status.label],
		}
		for status in COUNT_ORDER
	]


def get_document_details(doc):
	details = frappe._dict({fieldname: doc.get(fieldname) for fieldname in DETAIL_FIELDS})
	set_expiry_status(details)
	details.can_write = doc.has_permission("write")
	details.copies = get_copies(doc)
	details.edits = get_edits(doc)
	return details


def get_copies(doc):
	"""Every copy of the document, newest first: this one, the copies it renewed and its renewals."""
	names = [*reversed(get_later_copies(doc.name)), doc.name, *get_earlier_copies(doc)]
	copies = frappe.get_list(
		DOCTYPE,
		filters={"name": ("in", names)},
		fields=["name", "expiry_date", "status", "attachment", "owner", "creation"],
	)
	by_name = {copy.name: copy for copy in copies}
	return [describe_copy(by_name[name]) for name in names if name in by_name]


def get_earlier_copies(doc):
	names, previous = [], doc.previous_document
	while previous and previous not in names:
		names.append(previous)
		previous = frappe.db.get_value(DOCTYPE, previous, "previous_document")
	return names


def get_later_copies(name):
	names, current = [], name
	while renewal := frappe.db.get_value(DOCTYPE, {"previous_document": current}, "name"):
		if renewal in names:
			break
		names.append(renewal)
		current = renewal
	return names


def describe_copy(copy):
	copy.status_label = _(copy.status)
	copy.created_by = get_fullname(copy.owner)
	return copy


def get_edits(doc):
	"""Field changes of this copy, newest first, from its version history (track_changes is on)."""
	# The caller has checked read permission on the document; its versions belong to it.
	versions = frappe.get_all(
		"Version",
		filters={"ref_doctype": DOCTYPE, "docname": doc.name},
		fields=["owner", "creation", "data"],
		order_by="creation desc",
		limit=MAX_EDITS,
	)
	edits = []
	for version in versions:
		changes = get_field_changes(doc.meta, version.data)
		if changes:
			edits.append({"by": get_fullname(version.owner), "on": version.creation, "changes": changes})
	return edits


def get_field_changes(meta, data):
	changed = (frappe.parse_json(data) or {}).get("changed") or []
	return [
		{"label": _(meta.get_label(fieldname)), "old": old, "new": new}
		for fieldname, old, new in changed
		if meta.get_field(fieldname) and not meta.get_field(fieldname).hidden
	]
