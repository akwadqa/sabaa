"""Weekly email of the Current company documents that are expired or due within 30 days.

"Days Before" notifications never fire for a date in the past, so without this list an
expired document is never mentioned again (design decision 6).
"""

import frappe
from frappe import _
from frappe.email.doctype.notification.notification import get_emails_from_template
from frappe.utils import add_days, formatdate, getdate

from sabaa.sabaa.company_documents.expiry_status import DUE_SOON_DAYS, get_expiry_status
from sabaa.sabaa.company_documents.links import get_page_url

DOCTYPE = "Company Legal Document"
# The recipients live in one place: the CC row of this notification (design decision 6).
RECIPIENTS_NOTIFICATION = "Company Document Expiry 30 Days"
EMAIL_TEMPLATE = "company_documents_digest"


def send_weekly_digest():
	"""Scheduled every Monday from hooks.py. Sends nothing when no document needs action."""
	documents = get_due_documents()
	if not documents:
		return

	frappe.sendmail(
		recipients=get_recipients(),
		subject=_("Company documents: {0} expired or due within {1} days").format(
			len(documents), DUE_SOON_DAYS
		),
		template=EMAIL_TEMPLATE,
		args={"documents": documents, "due_soon_days": DUE_SOON_DAYS},
	)


def get_due_documents(today=None):
	"""Current documents whose expiry date is at most DUE_SOON_DAYS ahead, nearest first."""
	today = getdate(today)
	documents = frappe.get_all(
		DOCTYPE,
		filters={"status": "Current", "expiry_date": ("<=", add_days(today, DUE_SOON_DAYS))},
		fields=["name", "title", "document_type", "reference_no", "expiry_date"],
		order_by="expiry_date asc, title asc",
	)
	for document in documents:
		expiry_status = get_expiry_status(document.expiry_date, today)
		document.update(
			{
				"expiry_date_text": formatdate(document.expiry_date),
				"status_label": _(expiry_status.label),
				"status_color": expiry_status.color,
				"url": get_page_url(document.name),
			}
		)
	return documents


def get_recipients():
	notification = frappe.get_doc("Notification", RECIPIENTS_NOTIFICATION)
	recipients = sorted(
		{email for row in notification.recipients for email in get_emails_from_template(row.cc, {})}
	)
	if not recipients:
		frappe.throw(
			_("Notification {0} has no CC addresses for the weekly list.").format(RECIPIENTS_NOTIFICATION)
		)
	return recipients
