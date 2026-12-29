# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

"""Email and system notifications for the Employee Request approval flow.

Each action tells the parties concerned, each in their own language (Arabic or English):
- Send / Approve: the users of the role the request now waits for must act ("Action Required").
  After the GM's approval, that is the Accounts users who pay the request.
- GM's approval: the requester side learns the request is approved.
- Reject: the requester side and the earlier approvers learn it was rejected.
- Payment: the requester side learns the request is paid.

The requester side is the employee's user, the request's creator and the user who sent it.
The user who acted is never notified of their own action. Recipients are looked up when the message is
sent, so a user who lost the role since is not told. A user's language is their User language, else the
System Settings language. Arabic users get the Arabic message, everyone else the English one.
"""

import frappe
from frappe.desk.doctype.notification_log.notification_log import make_notification_logs
from frappe.utils import escape_html, formatdate, get_fullname, get_url_to_form

from sabaa.sabaa.doctype.employee_request.approval_flow import (
	APPROVED,
	DRAFT,
	PAID,
	PAYMENT_ROLES,
	PENDING_ACCOUNTS,
	PENDING_DGM,
	PENDING_GM,
	PENDING_HR,
	REJECT,
	REJECTED,
	STEPS,
)

STATUS_TEXT = {
	"en": {
		DRAFT: "Draft",
		PENDING_HR: "Pending HR Review",
		PENDING_ACCOUNTS: "Pending Accounts Review",
		PENDING_DGM: "Pending DGM Submission",
		PENDING_GM: "Pending GM Approval",
		APPROVED: "Approved - Pending Payment",
		REJECTED: "Rejected",
		PAID: "Paid",
	},
	"ar": {
		DRAFT: "مسودة",
		PENDING_HR: "بانتظار مراجعة الموارد البشرية",
		PENDING_ACCOUNTS: "بانتظار مراجعة الحسابات",
		PENDING_DGM: "بانتظار رفع نائب المدير العام",
		PENDING_GM: "بانتظار موافقة المدير العام",
		APPROVED: "معتمد - بانتظار الدفع",
		REJECTED: "مرفوض",
		PAID: "مدفوع",
	},
}

NOT_NOTIFIED = frozenset({"Administrator", "Guest"})

# Per language: title and text of each kind, table labels and link label. {type}, {name}, {status},
# {actor}, {step} and {reason} are filled in. {status} comes from STATUS_TEXT, {step} is the title of the step
# that rejected it.
TEXTS = {
	"en": {
		"action": (
			"Action Required: {type} Request {name} - {status}",
			"Employee Request has been sent to you by {actor} and is now {status}. "
			"Please review and take action.",
		),
		"approved": (
			"Approved: {type} Request {name}",
			"Employee Request has been approved by {actor} and is now pending payment.",
		),
		"rejected": (
			"Rejected: {type} Request {name}",
			"Employee Request has been rejected by {actor} at {step}. Reason: {reason}",
		),
		"paid": ("Paid: {type} Request {name}", "Employee Request has been paid."),
		"labels": ("Request ID", "Request Type", "Request Date", "Employee Name", "Request Details"),
		"link": "Open Request",
	},
	"ar": {
		"action": (
			"إجراء مطلوب: طلب {type} {name} - {status}",
			"تم إرسال طلب الموظف إليك من قبل {actor} وهو الآن {status}. يرجى المراجعة واتخاذ الإجراء اللازم.",
		),
		"approved": (
			"تمت الموافقة: طلب {type} {name}",
			"تمت الموافقة على طلب الموظف من قبل {actor} وهو الآن بانتظار الدفع.",
		),
		"rejected": (
			"تم الرفض: طلب {type} {name}",
			"تم رفض طلب الموظف من قبل {actor} في مرحلة {step}. السبب: {reason}",
		),
		"paid": ("تم الدفع: طلب {type} {name}", "تم دفع طلب الموظف."),
		"labels": ("رقم الطلب", "نوع الطلب", "تاريخ الطلب", "اسم الموظف", "تفاصيل الطلب"),
		"link": "فتح الطلب",
	},
}


def notify_action(doc, action, step, signers_before=()):
	"""Called by apply_action after the action at step (the title of the step, or the status)."""
	actor = frappe.session.user
	try:
		if action == REJECT:
			users = get_requester_users(doc) | set(signers_before)
			send(doc, "rejected", users, actor, step=step)
			return

		if doc.status == APPROVED:
			send(doc, "action", get_users_with_roles(PAYMENT_ROLES), actor)
			send(doc, "approved", get_requester_users(doc), actor)
		else:
			send(doc, "action", get_users_with_roles({STEPS[doc.status].role}), actor)
	except Exception:
		# A notification problem must not undo the approval.
		log_notification_error(doc.name)


def notify_paid(request_name):
	"""Called when the request's Payment Entry is submitted."""
	try:
		doc = frappe.get_doc("Employee Request", request_name)
		send(doc, "paid", get_requester_users(doc), frappe.session.user)
	except Exception:
		log_notification_error(request_name)


def log_notification_error(request_name):
	frappe.log_error(
		title="Employee Request notification failed",
		message=frappe.get_traceback(),
		reference_doctype="Employee Request",
		reference_name=request_name,
	)


# Recipients


def get_users_with_roles(roles) -> set[str]:
	if not roles:
		return set()
	holders = frappe.get_all(
		"Has Role", filters={"role": ("in", list(roles)), "parenttype": "User"}, pluck="parent"
	)
	return set(
		frappe.get_all(
			"User",
			filters={"name": ("in", holders), "enabled": 1, "user_type": "System User"},
			pluck="name",
		)
	)


def get_requester_users(doc) -> set[str]:
	users = {doc.owner, doc.sent_by}
	if doc.name_of_employee:
		users.add(frappe.db.get_value("Employee", doc.name_of_employee, "user_id"))
	return {user for user in users if user}


# Message


def send(doc, kind, users, actor, step=None):
	users = sorted(set(users) - NOT_NOTIFIED - {actor})
	if not users:
		return

	messages = [
		(emails, *build_message(doc, kind, actor, step, language))
		for language, emails in sorted(get_emails_by_language(users).items())
	]
	# The system notifications go first: a mail server problem must not hide them.
	for emails, subject, body in messages:
		make_system_notification(doc, actor, emails, subject, body)
	for emails, subject, body in messages:
		frappe.sendmail(
			recipients=emails,
			subject=subject,
			message=body,
			reference_doctype=doc.doctype,
			reference_name=doc.name,
		)


def make_system_notification(doc, actor, emails, subject, body):
	"""The bell icon. It finds users by email. The Alert type sends no email of its own."""
	make_notification_logs(
		frappe._dict(
			{
				"type": "Alert",
				"document_type": doc.doctype,
				"document_name": doc.name,
				"from_user": actor,
				"subject": subject,
				"email_content": body,
			}
		),
		emails,
	)


def get_emails_by_language(users) -> dict[str, list[str]]:
	default_language = frappe.db.get_single_value("System Settings", "language") or "en"
	emails_by_language = {}
	for user in frappe.get_all(
		"User", filters={"name": ("in", users), "enabled": 1}, fields=["email", "language"]
	):
		if user.email:
			language = get_message_language(user.language or default_language)
			emails_by_language.setdefault(language, []).append(user.email)
	return emails_by_language


def get_message_language(language) -> str:
	return "ar" if (language or "").lower().startswith("ar") else "en"


def build_message(doc, kind, actor, step=None, language="en"):
	texts = TEXTS[language]
	statuses = STATUS_TEXT[language]
	request_type = doc.request_type or ""
	if language != "en" and request_type:
		request_type = frappe._(request_type, lang=language)
	values = {
		"type": escape_html(request_type),
		"name": doc.name,
		"status": statuses.get(doc.status, doc.status),
		"step": escape_html(frappe._(step, lang=language) if step else ""),
		"actor": escape_html(get_fullname(actor)),
		"reason": escape_html(doc.rejection_reason or ""),
	}
	title, text = (part.format(**values) for part in texts[kind])
	direction = ' dir="rtl" style="text-align: right;"' if language == "ar" else ""
	body = f"""
<div{direction}>
	<p>{text}</p>
	<table>{build_detail_rows(doc, texts["labels"], values["type"])}</table>
	<p><a href="{get_url_to_form(doc.doctype, doc.name)}">{texts["link"]}</a></p>
</div>
"""
	return title, body


def build_detail_rows(doc, labels, request_type) -> str:
	employee_name = doc.employee_name or ""
	cells = (
		doc.name,
		request_type,
		formatdate(doc.request_date) if doc.request_date else "",
		escape_html(employee_name),
		escape_html(doc.request_details or "").replace("\n", "<br>"),
	)
	return "".join(
		f'<tr><td style="padding: 4px 8px;"><b>{label}</b></td><td style="padding: 4px 8px;">{value}</td></tr>'
		for label, value in zip(labels, cells, strict=True)
	)
