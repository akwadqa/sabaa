# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

from dataclasses import asdict

import frappe
from frappe import _, _lt
from frappe.model.utils.user_settings import get_user_settings
from frappe.utils import date_diff, today

from sabaa.sabaa.employee_workspace.employee_papers import EmployeePapers
from sabaa.sabaa.employee_workspace.paper_status import PAPERS, PaperStatus

# Lazy labels: the module is imported once per worker, so _() here would fix the first user's language.
EMPLOYEE_COLUMNS = (
	("name", _lt("Employee"), "Link", "Employee", 130),
	("employee_name", _lt("Full Name"), "Data", None, 200),
	("custom_full_name_ar", _lt("Full Name (Arabic)"), "Data", None, 200),
	("status", _lt("Status"), "Data", None, 80),
	("department", _lt("Department"), "Link", "Department", 150),
	("designation", _lt("Designation"), "Link", "Designation", 150),
	("nationality", _lt("Nationality"), "Link", "Nationality", 110),
	("cell_number", _lt("Mobile"), "Data", None, 120),
	("date_of_birth", _lt("Date of Birth"), "Date", None, 110),
	("date_of_joining", _lt("Date of Joining"), "Date", None, 110),
	("custom_last_vacation_entry_date", _lt("Last Vacation Entry Date"), "Date", None, 140),
	("bank_name", _lt("Bank Name"), "Data", None, 120),
	("iban", _lt("IBAN"), "Data", None, 220),
)
EMPLOYEE_FILTERS = ("company", "department", "designation", "status")
REPORT_NAME = "Employee Master Info"
# The user settings key the Pick Columns dialog writes (employee_master_info.js).
HIDDEN_COLUMNS_KEY = "hidden_columns"


def execute(filters=None):
	report = EmployeeMasterInfo(filters or {})
	return report.get_columns(), report.get_data()


class EmployeeMasterInfo:
	"""One row per employee: overview fields, then number and expiry of each official paper."""

	def __init__(self, filters):
		self.filters = frappe._dict(filters)

	def get_columns(self):
		columns = [
			{
				"fieldname": fieldname,
				"label": str(label),
				"fieldtype": fieldtype,
				"options": options,
				"width": width,
			}
			for fieldname, label, fieldtype, options, width in EMPLOYEE_COLUMNS
		]
		for paper in PAPERS:
			key = paper_key(paper)
			columns.append(
				{
					"fieldname": f"{key}_no",
					"label": _("{0} No.").format(_(paper)),
					"fieldtype": "Data",
					"width": 130,
				}
			)
			columns.append(
				{
					"fieldname": f"{key}_expiry",
					"label": _("{0} Expiry").format(_(paper)),
					"fieldtype": "Date",
					"width": 110,
				}
			)
			columns.append(
				{
					"fieldname": f"{key}_days_left",
					"label": _("{0} Days Left").format(_(paper)),
					"fieldtype": "Int",
					"width": 110,
				}
			)
		columns.append({"fieldname": "papers", "label": _("Papers"), "fieldtype": "Data", "width": 130})
		hidden = get_hidden_columns()
		for column in columns:
			column["hidden"] = int(column["fieldname"] in hidden)
		return columns

	def get_data(self):
		employees = frappe.get_list(
			"Employee",
			filters={key: self.filters[key] for key in EMPLOYEE_FILTERS if self.filters.get(key)},
			fields=[column[0] for column in EMPLOYEE_COLUMNS],
			order_by="employee_name asc",
			limit_page_length=0,
		)
		copies = EmployeePapers([employee.name for employee in employees]).get_current_copies()
		rows = [self.make_row(employee, copies.get(employee.name, {})) for employee in employees]

		if self.filters.get("paper_status"):
			rows = [row for row in rows if row["papers_status"]["key"] == self.filters.paper_status]
		return rows

	def make_row(self, employee, copies):
		row = dict(employee)
		statuses = []
		for paper in PAPERS:
			key = paper_key(paper)
			copy = copies.get(paper) or {}
			status = PaperStatus.get(copy.get("expiry_date"))
			statuses.append(status)
			row[f"{key}_no"] = copy.get("reference_no")
			row[f"{key}_expiry"] = copy.get("expiry_date")
			row[f"{key}_days_left"] = get_days_left(copy.get("expiry_date"))
			# The formatter colors the expiry cell from this value. It is not a column.
			row[f"{key}_expiry_status"] = asdict(status)

		worst = PaperStatus.worst(statuses)
		row["papers"] = _(worst.label)
		row["papers_status"] = asdict(worst)
		return row


def paper_key(paper):
	return frappe.scrub(paper)


def get_hidden_columns() -> set[str]:
	"""The columns this user turned off with Pick Columns. Each user has their own."""
	settings = frappe.parse_json(get_user_settings(REPORT_NAME)) or {}
	hidden = settings.get(HIDDEN_COLUMNS_KEY) if isinstance(settings, dict) else None
	return {fieldname for fieldname in hidden or [] if isinstance(fieldname, str)}


def get_days_left(expiry_date):
	"""Days from today to the expiry date: negative once the paper has expired, None without a date."""
	return date_diff(expiry_date, today()) if expiry_date else None
