from collections import Counter
from dataclasses import asdict

import frappe
from frappe import _
from frappe.utils import cint, getdate

from sabaa.sabaa.employee_workspace.employee_papers import EmployeePapers
from sabaa.sabaa.employee_workspace.paper_status import PAPERS, STATUSES, PaperStatus

LIST_FIELDS = (
	"name",
	"employee_name",
	"custom_full_name_ar",
	"status",
	"department",
	"designation",
	"nationality",
	"image",
)
TEXT_FILTERS = ("name", "employee_name", "designation")
PAPER_FILTERS = ("expired", "due_30", "due_60")
PAGE_LENGTHS = (20, 100, 500)
SORTS = ("employee_name", "nearest_expiry")


class EmployeeList:
	"""Rows and filter counts for the Employee Workspace list view.

	The department and paper filters and the Nearest Expiry sort need the paper status of each
	employee, so they run in Python over the employees that match the text and status filters.
	Saba has under a hundred employees, so this stays fast.
	"""

	def __init__(self, filters=None, sort="employee_name", page_length=20, start=0):
		self.filters = self.parse_filters(filters)
		self.sort = sort if sort in SORTS else "employee_name"
		self.page_length = cint(page_length) if cint(page_length) in PAGE_LENGTHS else PAGE_LENGTHS[0]
		self.start = max(cint(start), 0)

	def get_result(self) -> dict:
		rows = self.get_rows()
		visible = [row for row in rows if self.matches_side_filters(row)]
		visible.sort(key=self.sort_key)

		return {
			"rows": visible[self.start : self.start + self.page_length],
			"total": len(visible),
			"all_count": len(rows),
			"paper_filters": self.get_paper_filters(rows),
			"department_counts": Counter(row["department"] for row in rows if row["department"]),
		}

	def get_rows(self) -> list[dict]:
		employees = frappe.get_list(
			"Employee",
			filters=self.get_query_filters(),
			fields=list(LIST_FIELDS),
			order_by="employee_name asc",
			limit_page_length=0,
		)
		copies = EmployeePapers([employee.name for employee in employees]).get_current_copies()
		return [self.make_row(employee, copies.get(employee.name, {})) for employee in employees]

	def make_row(self, employee, copies: dict) -> dict:
		expiries = {paper: (copies.get(paper) or {}).get("expiry_date") for paper in PAPERS}
		statuses = [PaperStatus.get(expiry) for expiry in expiries.values()]
		known = [getdate(expiry) for expiry in expiries.values() if expiry]

		return {
			**employee,
			"qid_expiry": expiries["QID"],
			"qid_status": asdict(PaperStatus.get(expiries["QID"])),
			"passport_expiry": expiries["Passport"],
			"passport_status": asdict(PaperStatus.get(expiries["Passport"])),
			"papers": asdict(PaperStatus.worst(statuses)),
			"nearest_expiry": min(known) if known else None,
		}

	@staticmethod
	def get_paper_filters(rows: list[dict]) -> list[dict]:
		counts = Counter(row["papers"]["key"] for row in rows)
		return [{**asdict(STATUSES[key]), "count": counts[key]} for key in PAPER_FILTERS]

	def get_query_filters(self) -> dict:
		query = {"status": self.filters.get("status") or "Active"}
		for fieldname in TEXT_FILTERS:
			if self.filters.get(fieldname):
				query[fieldname] = ("like", f"%{self.filters[fieldname]}%")
		return query

	def matches_side_filters(self, row: dict) -> bool:
		department = self.filters.get("department")
		paper_status = self.filters.get("paper_status")
		if department and row["department"] != department:
			return False
		return not paper_status or row["papers"]["key"] == paper_status

	def sort_key(self, row: dict):
		if self.sort == "nearest_expiry":
			# Employees without any paper date go last.
			return (row["nearest_expiry"] is None, row["nearest_expiry"] or getdate("9999-12-31"))
		return (row["employee_name"] or "").lower()

	@staticmethod
	def parse_filters(filters) -> dict:
		filters = frappe.parse_json(filters) or {}
		if not isinstance(filters, dict):
			frappe.throw(_("Filters must be an object."))

		# Only plain text reaches the query, so a filter cannot carry an operator list.
		return {key: value for key, value in filters.items() if isinstance(value, str) and value.strip()}
