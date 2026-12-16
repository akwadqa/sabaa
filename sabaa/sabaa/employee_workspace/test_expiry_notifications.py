# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import frappe
from frappe.utils import add_days, today

from sabaa.sabaa.employee_workspace.testing_records import (
	EmployeeWorkspaceTestCase,
	make_reference,
	make_test_employee,
)


def documents_for_today(notification):
	return {doc.name for doc in frappe.get_doc("Notification", notification).get_documents_for_today()}


class TestPaperExpiryNotifications(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.employee = make_test_employee("notify")

	def test_current_copy_sends_at_60_and_30_days(self):
		in_60 = make_reference(self.employee, "QID", add_days(today(), 60))
		in_30 = make_reference(self.employee, "Passport", add_days(today(), 30))

		self.assertIn(in_60.name, documents_for_today("Employee Paper Expiry 60 Days"))
		self.assertIn(in_30.name, documents_for_today("Employee Paper Expiry 30 Days"))
		self.assertNotIn(in_60.name, documents_for_today("Employee Paper Expiry 30 Days"))

	def test_old_and_pending_copies_do_not_send(self):
		old = make_reference(self.employee, "QID", add_days(today(), 60), is_current=0)
		pending = make_reference(
			self.employee, "Passport", add_days(today(), 60), status="Pending Approval", is_current=0
		)

		sent = documents_for_today("Employee Paper Expiry 60 Days")
		self.assertNotIn(old.name, sent)
		self.assertNotIn(pending.name, sent)

	def test_employee_who_left_does_not_get_reminders(self):
		reference = make_reference(self.employee, "QID", add_days(today(), 60))
		self.assertEqual(reference.employee_status, "Active")

		employee = frappe.get_doc("Employee", self.employee)
		employee.update({"status": "Left", "relieving_date": today()})
		employee.save()

		self.assertEqual(frappe.db.get_value("Employee Reference", reference.name, "employee_status"), "Left")
		self.assertNotIn(reference.name, documents_for_today("Employee Paper Expiry 60 Days"))


class TestIstimaraExpiryNotifications(EmployeeWorkspaceTestCase):
	def test_istimara_sends_at_60_and_30_days(self):
		vehicles = {}
		for days in (60, 30):
			vehicle = frappe.get_doc(
				{
					"doctype": "Vehicle",
					"license_plate": f"_TEST-EWS-IST-{days}",
					"make": "Test",
					"model": "Test",
					"uom": "Litre",
					"custom_istimara_expiry": add_days(today(), days),
				}
			).insert(ignore_mandatory=True)
			vehicles[days] = vehicle.name

		self.assertIn(vehicles[60], documents_for_today("Vehicle Istimara Expiry 60 Days"))
		self.assertIn(vehicles[30], documents_for_today("Vehicle Istimara Expiry 30 Days"))


class TestNotificationTemplates(EmployeeWorkspaceTestCase):
	def test_paper_message_renders(self):
		employee = make_test_employee("notify_template")
		reference = make_reference(employee, "QID", add_days(today(), 60), reference_no="28400000001")

		for name in ("Employee Paper Expiry 60 Days", "Employee Paper Expiry 30 Days"):
			notification = frappe.get_doc("Notification", name)
			subject = frappe.render_template(notification.subject, {"doc": reference})
			message = frappe.render_template(notification.message, {"doc": reference})
			self.assertIn("QID", subject)
			self.assertIn("28400000001", message)
			self.assertIn(f"/app/employee-workspace/{employee}", message)
