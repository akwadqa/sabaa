# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import frappe

from sabaa.sabaa.doctype.employee_reference.employee_reference import RenewalApprovalPermissionError
from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import (
	APPROVER_ROLE,
	REMINDER_NOTIFICATIONS,
	SETTINGS,
	InvalidApprovalLevelError,
)
from sabaa.sabaa.employee_workspace.testing_records import (
	EmployeeWorkspaceTestCase,
	make_reference,
	make_test_employee,
	make_test_user,
)


def clear_settings_cache():
	# The savepoint rollback does not clear the cached settings or notification lists.
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	frappe.cache.delete_value("notifications")


class SettingsTestCase(EmployeeWorkspaceTestCase):
	def setUp(self):
		self.addCleanup(clear_settings_cache)
		super().setUp()
		self.hr_manager = make_test_user("lvl_hr", ["HR Manager"])
		self.gm = make_test_user("lvl_gm", [APPROVER_ROLE])
		self.chairman = make_test_user("lvl_chairman", [APPROVER_ROLE])

	def set_levels(self, *levels, recipients=None):
		settings = frappe.get_single(SETTINGS)
		settings.approval_levels = []
		for title, role, user in levels:
			settings.append("approval_levels", {"title": title, "approver_role": role, "approver_user": user})
		if recipients is not None:
			settings.reminder_recipients = []
			for role, user in recipients:
				settings.append("reminder_recipients", {"role": role, "user": user})
		settings.save()

	def set_three_levels(self):
		self.set_levels(
			("HR Manager", "HR Manager", None),
			("General Manager", None, self.gm),
			("Chairman", None, self.chairman),
		)


class TestApprovalLevels(SettingsTestCase):
	def setUp(self):
		super().setUp()
		self.set_three_levels()
		self.employee = make_test_employee("levels")
		self.current = make_reference(self.employee, "QID", "2026-12-10")
		renewal = frappe.get_doc("Employee Reference", self.current.make_renewal())
		renewal.expiry_date = "2028-12-10"
		renewal.submit_for_approval()
		self.renewal_name = renewal.name

	def approve_as(self, user):
		frappe.set_user(user)
		renewal = frappe.get_doc("Employee Reference", self.renewal_name)
		renewal.approve()
		frappe.set_user("Administrator")
		return frappe.get_doc("Employee Reference", self.renewal_name)

	def test_renewal_passes_each_level_in_order(self):
		self.assertEqual(frappe.db.get_value("Employee Reference", self.renewal_name, "approval_level"), 1)

		renewal = self.approve_as(self.hr_manager)
		self.assertEqual(
			(renewal.status, renewal.approval_level, renewal.is_current), ("Pending Approval", 2, 0)
		)

		renewal = self.approve_as(self.gm)
		self.assertEqual((renewal.status, renewal.approval_level), ("Pending Approval", 3))
		self.assertEqual(frappe.db.get_value("Employee Reference", self.current.name, "is_current"), 1)

		renewal = self.approve_as(self.chairman)
		self.assertEqual(
			(renewal.status, renewal.is_current, renewal.approved_by), ("Approved", 1, self.chairman)
		)
		self.assertEqual(frappe.db.get_value("Employee Reference", self.current.name, "is_current"), 0)

	def test_only_the_waiting_level_can_approve(self):
		self.approve_as(self.hr_manager)

		for user in (self.hr_manager, self.chairman):
			frappe.set_user(user)
			renewal = frappe.get_doc("Employee Reference", self.renewal_name)
			self.assertFalse(renewal.can_approve)
			self.assertRaises(RenewalApprovalPermissionError, renewal.approve)

	def test_reject_at_a_later_level_keeps_current_copy(self):
		self.approve_as(self.hr_manager)
		frappe.set_user(self.gm)

		frappe.get_doc("Employee Reference", self.renewal_name).reject("Wrong number")

		self.assertEqual(frappe.db.get_value("Employee Reference", self.renewal_name, "status"), "Rejected")
		self.assertEqual(frappe.db.get_value("Employee Reference", self.current.name, "is_current"), 1)

	def test_next_level_gets_a_message(self):
		filters = {"for_user": self.gm, "document_name": self.renewal_name}
		self.assertFalse(frappe.db.exists("Notification Log", filters))

		self.approve_as(self.hr_manager)

		self.assertTrue(frappe.db.exists("Notification Log", filters))
		self.assertFalse(
			frappe.db.exists(
				"Notification Log", {"for_user": self.chairman, "document_name": self.renewal_name}
			)
		)

	def test_a_change_after_an_approval_sends_the_renewal_back_to_level_one(self):
		self.approve_as(self.hr_manager)
		frappe.set_user(make_test_user("lvl_hr_user", ["HR User"]))
		renewal = frappe.get_doc("Employee Reference", self.renewal_name)
		renewal.expiry_date = "2099-01-01"

		renewal.save()

		self.assertEqual(frappe.db.get_value("Employee Reference", self.renewal_name, "approval_level"), 1)

	def test_saving_without_a_change_keeps_the_level(self):
		self.approve_as(self.hr_manager)
		renewal = frappe.get_doc("Employee Reference", self.renewal_name)
		# As the form sends it: dates as text.
		renewal.expiry_date = str(renewal.expiry_date)

		renewal.save()

		self.assertEqual(frappe.db.get_value("Employee Reference", self.renewal_name, "approval_level"), 2)

	def test_approver_needs_no_write_permission(self):
		self.assertFalse(frappe.has_permission("Employee Reference", "write", user=self.gm))
		self.approve_as(self.hr_manager)

		renewal = self.approve_as(self.gm)

		self.assertEqual(renewal.approval_level, 3)

	def test_approver_cannot_edit_the_renewal(self):
		self.approve_as(self.hr_manager)
		frappe.set_user(self.gm)
		renewal = frappe.get_doc("Employee Reference", self.renewal_name)
		renewal.expiry_date = "2099-01-01"

		self.assertRaises(frappe.PermissionError, renewal.save)

	def test_form_prints_one_signature_box_per_level(self):
		html = frappe.get_print(
			"Employee Reference", self.renewal_name, "Document Renewal Form", no_letterhead=1
		)

		for title in ("HR Manager", "General Manager", "Chairman"):
			self.assertIn(f"<p>{title}</p>", html)


class TestSettingsValidation(SettingsTestCase):
	def test_needs_at_least_one_level(self):
		self.assertRaises(InvalidApprovalLevelError, self.set_levels)

	def test_level_needs_a_role_or_a_user_not_both(self):
		self.assertRaises(InvalidApprovalLevelError, self.set_levels, ("GM", "HR Manager", self.gm))
		self.assertRaises(InvalidApprovalLevelError, self.set_levels, ("GM", None, None))

	def test_approver_must_be_able_to_open_references(self):
		clerk = make_test_user("lvl_clerk", ["Employee"])

		self.assertRaises(InvalidApprovalLevelError, self.set_levels, ("Clerk", None, clerk))
		self.assertRaises(InvalidApprovalLevelError, self.set_levels, ("Clerk", "Employee", None))

	def test_reminder_recipients_go_to_the_expiry_notifications(self):
		self.set_levels(("HR Manager", "HR Manager", None), recipients=[("HR User", None), (None, self.gm)])

		for name in REMINDER_NOTIFICATIONS:
			rows = frappe.get_all(
				"Notification Recipient",
				filters={"parent": name, "parenttype": "Notification"},
				fields=["receiver_by_role", "cc"],
				order_by="idx",
			)
			self.assertEqual([(r.receiver_by_role, r.cc) for r in rows], [("HR User", None), (None, self.gm)])
