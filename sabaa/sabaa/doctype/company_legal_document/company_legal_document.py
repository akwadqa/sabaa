# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from sabaa.sabaa.company_documents.expiry_status import get_expiry_status

STATUS_CURRENT = "Current"
STATUS_RENEWED = "Renewed"
STATUS_CANCELLED = "Cancelled"

# Design decision 3: only these transitions, and only through renew() and cancel_document().
ALLOWED_TRANSITIONS = {STATUS_CURRENT: {STATUS_RENEWED, STATUS_CANCELLED}}

# Set only by the actions; the form and the API cannot change these fields.
PROTECTED_FIELDS = ("status", "previous_document")


class InvalidDocumentTransitionError(frappe.ValidationError):
	pass


class CompanyLegalDocument(Document):
	def validate(self):
		if self.is_new():
			self.start_as_current()
		else:
			self.validate_protected_fields()

		self.validate_dates()
		self.set_title()

	def onload(self):
		expiry_status = get_expiry_status(self.expiry_date)
		self.set_onload("expiry_status", {"label": expiry_status.label, "color": expiry_status.color})

	def start_as_current(self):
		self.status = STATUS_CURRENT
		if not self.flags.is_renewal:
			self.previous_document = None

	def validate_protected_fields(self):
		if self.flags.is_status_action:
			return

		for fieldname in PROTECTED_FIELDS:
			if self.has_value_changed(fieldname):
				frappe.throw(
					_("{0} changes only through Renew or Cancel Document.").format(
						_(self.meta.get_label(fieldname))
					),
					exc=InvalidDocumentTransitionError,
				)

	def set_title(self):
		# Design decision 12: Document is empty for the company's own cards.
		self.title = f"{self.company} - {self.document_title or self.document_type}"

	def validate_dates(self):
		if self.issue_date and getdate(self.issue_date) > getdate(self.expiry_date):
			frappe.throw(_("Issue Date cannot be after Expiry Date."))

	@frappe.whitelist()
	def renew(
		self,
		expiry_date: str,
		reference_no: str | None = None,
		issue_date: str | None = None,
		attachment: str | None = None,
	) -> str:
		"""Make a new Current copy linked to this one and mark this one Renewed, in one transaction."""
		self.check_permission("write")
		self.lock_current_copy()

		new_copy = self.make_new_copy(expiry_date, reference_no, issue_date, attachment)
		new_copy.insert()
		self.change_status(STATUS_RENEWED)
		return new_copy.name

	@frappe.whitelist()
	def cancel_document(self):
		"""Stop the reminders for a document Saba no longer needs, and keep the record."""
		self.check_permission("write")
		self.lock_current_copy()
		self.change_status(STATUS_CANCELLED)

	def lock_current_copy(self):
		# The row lock makes a second Renew or Cancel of the same copy wait, then fail the
		# status check below. reload() also drops unsaved values the form sent with the call.
		frappe.db.get_value(self.doctype, self.name, "name", for_update=True)
		self.reload()
		if self.status != STATUS_CURRENT:
			frappe.throw(
				_("Only a Current document can be renewed or cancelled. This one is {0}.").format(
					_(self.status)
				),
				exc=InvalidDocumentTransitionError,
			)

	def make_new_copy(self, expiry_date, reference_no, issue_date, attachment):
		# The old attachment stays on the old copy (design decision 2).
		new_copy = frappe.new_doc(self.doctype)
		new_copy.update(
			{
				"company": self.company,
				"document_title": self.document_title,
				"document_type": self.document_type,
				"issuing_authority": self.issuing_authority,
				"description": self.description,
				"reference_no": self.reference_no if reference_no is None else reference_no,
				"expiry_date": expiry_date,
				"issue_date": issue_date,
				"attachment": attachment,
				"previous_document": self.name,
			}
		)
		new_copy.flags.is_renewal = True
		return new_copy

	def change_status(self, status):
		if status not in ALLOWED_TRANSITIONS.get(self.status, set()):
			frappe.throw(
				_("Status cannot change from {0} to {1}.").format(_(self.status), _(status)),
				exc=InvalidDocumentTransitionError,
			)

		self.status = status
		self.flags.is_status_action = True
		self.save()
		self.flags.is_status_action = False
