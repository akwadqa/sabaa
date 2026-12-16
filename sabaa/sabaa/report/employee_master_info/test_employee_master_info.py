# Copyright (c) 2026, Akwad Programming and Contributors
# See license.txt

from unittest.mock import patch

import frappe
from frappe.model.utils.user_settings import save as save_user_settings
from frappe.utils import add_days, getdate, today

from sabaa.sabaa.employee_workspace.testing_records import (
	EmployeeWorkspaceTestCase,
	make_reference,
	make_test_employee,
	make_test_user,
)
from sabaa.sabaa.report.employee_master_info.employee_master_info import REPORT_NAME, execute


class TestEmployeeMasterInfo(EmployeeWorkspaceTestCase):
	def setUp(self):
		super().setUp()
		self.expired = make_test_employee("report_expired")
		self.valid = make_test_employee("report_valid")
		make_reference(self.expired, "Health Card", add_days(today(), -5), reference_no="HC-1")
		make_reference(self.valid, "Health Card", add_days(today(), 300), reference_no="HC-2")

	def get_rows(self, **filters):
		_columns, rows = execute(frappe._dict(filters))
		return {row["name"]: row for row in rows if row["name"] in (self.expired, self.valid)}

	def test_paper_columns(self):
		columns, _rows = execute(frappe._dict())
		fieldnames = {column["fieldname"] for column in columns}
		self.assertTrue({"qid_no", "qid_expiry", "driving_license_expiry", "papers"} <= fieldnames)

		row = self.get_rows()[self.expired]
		self.assertEqual(row["health_card_no"], "HC-1")
		self.assertEqual(getdate(row["health_card_expiry"]), getdate(add_days(today(), -5)))
		self.assertEqual(row["health_card_expiry_status"]["key"], "expired")

	def test_days_left_beside_each_expiry(self):
		columns, _rows = execute(frappe._dict())
		fieldnames = [column["fieldname"] for column in columns]
		for expiry in ("qid_expiry", "health_card_expiry", "driving_license_expiry"):
			self.assertEqual(
				fieldnames[fieldnames.index(expiry) + 1], expiry.replace("_expiry", "_days_left")
			)

		rows = self.get_rows()
		self.assertEqual(rows[self.expired]["health_card_days_left"], -5)
		self.assertEqual(rows[self.valid]["health_card_days_left"], 300)
		self.assertIsNone(rows[self.valid]["qid_days_left"])

	def test_labels_follow_the_current_language(self):
		arabic = {"Full Name": "الاسم الكامل", "{0} Expiry": "انتهاء {0}", "QID": "البطاقة الشخصية"}
		original_lang = frappe.local.lang
		frappe.local.lang = "ar"
		try:
			with patch("frappe.translate.get_all_translations", return_value=arabic):
				columns, _rows = execute(frappe._dict())
		finally:
			frappe.local.lang = original_lang

		labels = {column["fieldname"]: column["label"] for column in columns}
		self.assertEqual(labels["employee_name"], "الاسم الكامل")
		self.assertEqual(labels["qid_expiry"], "انتهاء البطاقة الشخصية")

	def test_picked_columns_are_hidden_for_that_user_only(self):
		picker = make_test_user("report_picker", ["HR User"])
		other = make_test_user("report_other", ["HR User"])
		self.addCleanup(frappe.cache.hdel, "_user_settings", f"{REPORT_NAME}::{picker}")
		frappe.set_user(picker)
		save_user_settings(REPORT_NAME, frappe.as_json({"hidden_columns": ["iban", "qid_no", 3]}))

		columns, _rows = execute(frappe._dict())
		hidden = {column["fieldname"] for column in columns if column["hidden"]}
		self.assertEqual(hidden, {"iban", "qid_no"})

		frappe.set_user(other)
		columns, _rows = execute(frappe._dict())
		self.assertFalse(any(column["hidden"] for column in columns))

	def test_paper_status_filter(self):
		self.assertEqual(set(self.get_rows(paper_status="expired")), {self.expired})

	def test_status_filter(self):
		frappe.db.set_value("Employee", self.valid, "status", "Inactive")
		self.assertEqual(set(self.get_rows(status="Active")), {self.expired})
