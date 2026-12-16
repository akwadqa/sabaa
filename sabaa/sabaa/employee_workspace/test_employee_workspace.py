# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

import frappe
from frappe.permissions import add_user_permission
from frappe.utils import add_days, cstr, today

from sabaa.sabaa.employee_workspace import api
from sabaa.sabaa.employee_workspace.employee_papers import InvalidPaperError
from sabaa.sabaa.employee_workspace.employee_record import EmployeeRecord, InvalidWorkspaceValuesError
from sabaa.sabaa.employee_workspace.testing_records import (
	EmployeeWorkspaceTestCase,
	make_reference,
	make_test_employee,
	make_test_user,
)

NAME_FILTER = "_test_ews_list"


def in_days(days):
	return add_days(today(), days)


class TestEmployeeList(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.expired = make_test_employee("list_expired")
		self.due = make_test_employee("list_due")
		self.clean = make_test_employee("list_clean")
		make_reference(self.expired, "QID", in_days(-1))
		make_reference(self.due, "Passport", in_days(20))
		make_reference(self.clean, "QID", in_days(400))

	def get_names(self, **filters):
		result = api.get_employees({"employee_name": NAME_FILTER, **filters})
		return {row["name"] for row in result["rows"]}, result

	def test_paper_status_filter_and_counts(self):
		names, result = self.get_names(paper_status="expired")

		self.assertEqual(names, {self.expired})
		counts = {row["key"]: row["count"] for row in result["paper_filters"]}
		self.assertEqual(counts, {"expired": 1, "due_30": 1, "due_60": 0})

	def test_row_shows_qid_and_worst_paper(self):
		_names, result = self.get_names()
		rows = {row["name"]: row for row in result["rows"]}

		self.assertEqual(rows[self.expired]["qid_status"]["key"], "expired")
		self.assertEqual(rows[self.due]["papers"]["key"], "due_30")
		self.assertEqual(rows[self.clean]["papers"]["key"], "valid")

	def test_row_shows_arabic_name(self):
		frappe.db.set_value("Employee", self.clean, "custom_full_name_ar", "موظف تجريبي")

		_names, result = self.get_names()
		rows = {row["name"]: row for row in result["rows"]}

		self.assertEqual(rows[self.clean]["custom_full_name_ar"], "موظف تجريبي")

	def test_nearest_expiry_sort(self):
		result = api.get_employees({"employee_name": NAME_FILTER}, sort="nearest_expiry")
		self.assertEqual([row["name"] for row in result["rows"]], [self.expired, self.due, self.clean])

	def test_operator_filter_is_ignored(self):
		result = api.get_employees({"employee_name": NAME_FILTER, "status": ["!=", "Active"]})
		self.assertEqual(result["total"], 3)

	def test_user_permission_limits_rows(self):
		user = make_test_user("limited", ["HR User"])
		add_user_permission("Employee", self.due, user)
		frappe.set_user(user)

		names, _result = self.get_names()

		self.assertEqual(names, {self.due})


class TestEmployeeRecord(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.employee = make_test_employee("record")

	def test_employee_without_papers_shows_six_not_recorded(self):
		view = api.get_employee(self.employee)

		self.assertEqual(len(view["papers"]), 6)
		self.assertEqual({row["status"]["key"] for row in view["papers"]}, {"not_recorded"})

	def test_save_writes_allowed_fields(self):
		view = api.get_employee(self.employee)

		api.save_employee(self.employee, {"cell_number": "+97455123487"}, view["modified"])

		self.assertEqual(frappe.db.get_value("Employee", self.employee, "cell_number"), "+97455123487")

	def test_save_refuses_unknown_field(self):
		view = api.get_employee(self.employee)
		self.assertRaises(
			InvalidWorkspaceValuesError,
			api.save_employee,
			self.employee,
			{"company": "Other"},
			view["modified"],
		)

	def test_save_refuses_stale_record(self):
		stale = cstr(frappe.db.get_value("Employee", self.employee, "modified"))
		frappe.get_doc("Employee", self.employee).save()

		self.assertRaises(
			frappe.TimestampMismatchError, api.save_employee, self.employee, {"relation": "Brother"}, stale
		)

	def test_hr_user_can_change_the_id(self):
		frappe.set_user(make_test_user("renamer", ["HR User"]))
		self.assertTrue(api.get_employee(self.employee)["can_rename"])

	def test_reader_cannot_change_the_id(self):
		reader = make_test_user("id_reader", ["Employee"])
		frappe.share.add_docshare(
			"Employee", self.employee, reader, read=1, flags={"ignore_share_permission": True}
		)

		frappe.set_user(reader)
		self.assertFalse(EmployeeRecord(self.employee).can_rename)

	def test_user_without_employee_access_is_refused(self):
		frappe.set_user(make_test_user("no_hr", ["Employee"]))
		self.assertRaises(frappe.PermissionError, api.get_employee, self.employee)


class TestPaperRenewal(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.employee = make_test_employee("renewal")
		self.current = make_reference(self.employee, "Health Certificate", in_days(10))

	def get_paper(self, paper):
		papers = api.get_employee(self.employee)["papers"]
		return next(row for row in papers if row["paper"] == paper)

	def test_submit_then_approve_makes_paper_valid(self):
		renewal = api.submit_renewal(
			self.employee, "Health Certificate", {"reference_no": "HC-2", "expiry_date": in_days(365)}
		)
		self.assertEqual(self.get_paper("Health Certificate")["status"]["key"], "pending")

		api.approve_renewal(renewal)

		paper = self.get_paper("Health Certificate")
		self.assertEqual(paper["status"]["key"], "valid")
		self.assertEqual(paper["copy"]["reference_no"], "HC-2")
		history = api.get_paper_history(self.employee, "Health Certificate")
		self.assertEqual(history[0]["old_document_no"], self.current.reference_no)

	def test_correct_keeps_status(self):
		api.correct_copy(self.current.name, {"place_of_issue": "Doha"})

		values = frappe.db.get_value(
			"Employee Reference", self.current.name, ["place_of_issue", "status"], as_dict=True
		)
		self.assertEqual(values, {"place_of_issue": "Doha", "status": "Approved"})

	def test_unknown_paper_and_field_are_refused(self):
		self.assertRaises(InvalidPaperError, api.submit_renewal, self.employee, "Visa", {})
		self.assertRaises(InvalidPaperError, api.correct_copy, self.current.name, {"status": "Approved"})

	def test_reference_must_be_a_name(self):
		self.assertRaises(frappe.ValidationError, api.approve_renewal, {"employee": self.employee})


class TestVehicle(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.vehicle = (
			frappe.get_doc(
				{
					"doctype": "Vehicle",
					"license_plate": "_TEST-EWS-2",
					"make": "Test",
					"model": "Test",
					"uom": "Litre",
				}
			)
			.insert(ignore_mandatory=True)
			.name
		)
		frappe.db.set_value("Vehicle", self.vehicle, "fuel_type", "Petrol")
		self.employee = make_test_employee("vehicle", license_plate=self.vehicle)

	def test_old_fuel_type_shows_empty(self):
		vehicle = api.get_employee(self.employee)["vehicle"]
		self.assertIsNone(vehicle["fuel_type"])
		self.assertEqual(vehicle["fuel_types"], ["Normal", "Premium"])

	def test_save_needs_a_new_fuel_type(self):
		self.assertRaises(
			InvalidWorkspaceValuesError, api.update_vehicle, self.vehicle, {"custom_vehicle_owner": "Saba"}
		)

	def test_save_vehicle_fields(self):
		api.update_vehicle(self.vehicle, {"fuel_type": "Premium", "custom_istimara_expiry": in_days(50)})
		vehicle = api.get_employee(self.employee)["vehicle"]
		self.assertEqual(vehicle["fuel_type"], "Premium")
		self.assertEqual(vehicle["istimara_status"]["key"], "due_60")


def make_photo(employee, file_name="_test_ews_photo.png"):
	return frappe.get_doc(
		{
			"doctype": "File",
			"file_name": file_name,
			"content": b"_test_ews_photo",
			"is_private": 1,
			"attached_to_doctype": "Employee",
			"attached_to_name": employee,
			"attached_to_field": "image",
		}
	).insert()


class TestEmployeePhoto(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.employee = make_test_employee("photo")

	def test_change_then_remove_photo(self):
		photo = make_photo(self.employee)

		result = api.set_employee_image(self.employee, photo.file_url)
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "image"), photo.file_url)
		self.assertEqual(result["modified"], cstr(frappe.db.get_value("Employee", self.employee, "modified")))

		api.set_employee_image(self.employee, None)
		self.assertFalse(frappe.db.get_value("Employee", self.employee, "image"))
		self.assertFalse(frappe.db.exists("File", photo.name))

	def test_change_keeps_the_old_photo_file(self):
		old_photo = make_photo(self.employee, "_test_ews_old.png")
		api.set_employee_image(self.employee, old_photo.file_url)

		api.set_employee_image(self.employee, make_photo(self.employee).file_url)

		self.assertTrue(frappe.db.exists("File", old_photo.name))

	def test_photo_of_another_record_is_refused(self):
		other_photo = make_photo(make_test_employee("photo_other"))
		self.assertRaises(
			InvalidWorkspaceValuesError, api.set_employee_image, self.employee, other_photo.file_url
		)
		self.assertRaises(InvalidWorkspaceValuesError, api.set_employee_image, self.employee, {"name": "x"})

	def test_reader_cannot_change_photo(self):
		reader = make_test_user("photo_reader", ["Employee"])
		frappe.share.add_docshare(
			"Employee", self.employee, reader, read=1, flags={"ignore_share_permission": True}
		)
		photo = make_photo(self.employee)

		frappe.set_user(reader)
		self.assertTrue(frappe.has_permission("Employee", "read", self.employee))
		self.assertRaises(frappe.PermissionError, api.set_employee_image, self.employee, photo.file_url)

	def test_view_carries_the_renewal_letter_head(self):
		letter_head = frappe.db.get_single_value("Employee Workspace Settings", "renewal_form_letter_head")
		self.assertEqual(api.get_employee(self.employee)["renewal_letter_head"], letter_head)
