# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import frappe

from sabaa.patches.add_employee_workspace_fields import execute as add_fields
from sabaa.sabaa.employee_workspace.testing_records import EmployeeWorkspaceTestCase


class TestEmployeeWorkspaceFields(EmployeeWorkspaceTestCase):
	def test_employee_fields(self):
		meta = frappe.get_meta("Employee")
		self.assertEqual(meta.get_field("custom_full_name_ar").fieldtype, "Data")
		self.assertEqual(meta.get_field("custom_last_vacation_entry_date").fieldtype, "Date")

	def test_vehicle_fields_and_fuel_options(self):
		meta = frappe.get_meta("Vehicle")
		self.assertEqual(meta.get_field("custom_istimara_expiry").fieldtype, "Date")
		self.assertEqual(meta.get_field("fuel_type").options.split("\n"), ["Normal", "Premium"])

	def test_patch_keeps_old_fuel_type_values(self):
		vehicle = frappe.get_doc(
			{
				"doctype": "Vehicle",
				"license_plate": "_TEST-EWS-1",
				"make": "Test",
				"model": "Test",
				"uom": "Litre",
			}
		).insert(ignore_mandatory=True)
		frappe.db.set_value("Vehicle", vehicle.name, "fuel_type", "Petrol")

		add_fields()
		add_fields()

		self.assertEqual(frappe.db.get_value("Vehicle", vehicle.name, "fuel_type"), "Petrol")

	def test_work_accident_leave_type(self):
		from sabaa.patches.create_work_accident_leave_type import execute as create_leave_type

		create_leave_type()
		leave_type = frappe.get_doc("Leave Type", "Work Accident Leave")
		self.assertEqual(leave_type.is_lwp, 0)
		self.assertEqual(leave_type.max_continuous_days_allowed, 180)
