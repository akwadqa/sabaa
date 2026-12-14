from unittest.mock import patch

import frappe
from frappe.email.doctype.notification.notification import evaluate_alert
from frappe.utils import add_days, getdate

from sabaa.sabaa.company_documents.weekly_digest import get_due_documents, send_weekly_digest
from sabaa.sabaa.doctype.company_legal_document.test_company_legal_document import (
	CompanyLegalDocumentTestCase,
	make_document,
)

TODAY = getdate("2026-12-14")
RECIPIENTS = ["a.hassan@sabagroup.net", "hr@sabagroup.net", "hussien@sabagroup.net", "msaad@sabagroup.net"]
NOTIFICATIONS = {60: "Company Document Expiry 60 Days", 30: "Company Document Expiry 30 Days"}


def make_document_due_in(days, **values):
	return make_document(document_title=f"Due in {days}", expiry_date=add_days(TODAY, days), **values)


def make_outgoing_email_account():
	"""The test site may have no outgoing account; tests never send mail (frappe.flags.in_test)."""
	if not frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}):
		frappe.get_doc(
			{
				"doctype": "Email Account",
				"email_account_name": "_Test Company Documents Outgoing",
				"email_id": "_test_cld_outgoing@example.com",
				"smtp_server": "smtp.example.com",
				"enable_outgoing": 1,
				"default_outgoing": 1,
			}
		).insert()


def make_renewed_and_cancelled(days):
	renewed = make_document_due_in(days)
	renewed.renew(str(add_days(TODAY, 400)))
	cancelled = make_document_due_in(days)
	cancelled.cancel_document()
	return {renewed.name, cancelled.name}


class TestExpiryNotifications(CompanyLegalDocumentTestCase):
	def test_notifications_have_the_four_cc_addresses_and_current_condition(self):
		for days, name in NOTIFICATIONS.items():
			with self.subTest(notification=name):
				notification = frappe.get_doc("Notification", name)
				self.assertEqual(len(notification.recipients), 1)
				self.assertEqual(sorted(notification.recipients[0].cc.split()), RECIPIENTS)
				self.assertEqual(notification.condition, 'doc.status == "Current"')
				self.assertEqual((notification.event, notification.days_in_advance), ("Days Before", days))
				self.assertTrue(notification.enabled and notification.send_system_notification)

	def test_daily_alert_selects_current_documents_exactly_n_days_ahead(self):
		for days, name in NOTIFICATIONS.items():
			with self.subTest(notification=name):
				due = make_document_due_in(days)
				day_before = make_document_due_in(days - 1)
				skipped = make_renewed_and_cancelled(days)

				with self.freeze_time(TODAY):
					selected = {
						d.name for d in frappe.get_doc("Notification", name).get_documents_for_today()
					}

				self.assertIn(due.name, selected)
				self.assertNotIn(day_before.name, selected)
				self.assertFalse(skipped & selected)

	def test_alert_emails_cc_addresses_with_document_details(self):
		make_outgoing_email_account()
		document = make_document_due_in(30, reference_no="CR-777")
		notification = frappe.get_doc("Notification", NOTIFICATIONS[30])

		evaluate_alert(document, notification, notification.event)

		email = frappe.get_last_doc("Email Queue", {"reference_name": document.name})
		message = email.message
		self.assertEqual(sorted(r.recipient for r in email.recipients), RECIPIENTS)
		for text in (
			"Due in 30",
			"Commercial Registration",
			"CR-777",
			# The email is quoted-printable, so "=" reads "=3D".
			f"/app/company-documents?document=3D{document.name}",
			"_Test Company - Due in 30",
		):
			self.assertIn(text, message)


class TestWeeklyDigest(CompanyLegalDocumentTestCase):
	def test_lists_only_current_documents_expired_or_due_within_30_days(self):
		expired = make_document_due_in(-5)
		due = make_document_due_in(30)
		later = make_document_due_in(31)
		skipped = make_renewed_and_cancelled(-5)

		names = [d.name for d in get_due_documents(TODAY)]

		self.assertLess(names.index(expired.name), names.index(due.name))
		self.assertNotIn(later.name, names)
		self.assertFalse(skipped & set(names))

	def test_rows_carry_expiry_status(self):
		expired = make_document_due_in(-5)
		row = next(d for d in get_due_documents(TODAY) if d.name == expired.name)

		self.assertEqual((row.status_label, row.status_color), ("Expired", "red"))
		self.assertIn(f"/app/company-documents?document={expired.name}", row.url)

	def test_sends_one_email_to_the_cc_addresses_of_the_30_day_notification(self):
		make_document_due_in(-5)

		with patch("frappe.sendmail") as sendmail:
			send_weekly_digest()

		sendmail.assert_called_once()
		self.assertEqual(sendmail.call_args.kwargs["recipients"], RECIPIENTS)

	def test_email_template_renders(self):
		document = make_document_due_in(-5, reference_no="CR-555")
		documents = [d for d in get_due_documents(TODAY) if d.name == document.name]

		html = frappe.get_template("templates/emails/company_documents_digest.html").render(
			{"documents": documents, "due_soon_days": 30, "_": frappe._}
		)

		for text in ("Due in -5", "CR-555", "Expired", document.name):
			self.assertIn(text, html)

	def test_sends_nothing_when_no_document_needs_action(self):
		with (
			patch("sabaa.sabaa.company_documents.weekly_digest.get_due_documents", return_value=[]),
			patch("frappe.sendmail") as sendmail,
		):
			send_weekly_digest()

		sendmail.assert_not_called()

	def test_missing_cc_addresses_fail_clearly(self):
		make_document_due_in(-5)
		frappe.db.set_value(
			"Notification Recipient", {"parent": NOTIFICATIONS[30]}, "cc", "", update_modified=False
		)

		with patch("frappe.sendmail") as sendmail:
			self.assertRaises(frappe.ValidationError, send_weekly_digest)
		sendmail.assert_not_called()
