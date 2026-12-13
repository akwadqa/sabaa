"""The figures of the Employee Leave History print format, from HR's leave report (2026-12-13).

The print format calls get_leave_history() from Jinja. Labels and values follow the print language:
in Arabic, names come from the employee's Arabic fields.
"""

import frappe
from frappe import _, _lt
from frappe.utils import cint, date_diff, flt, getdate, today

from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import get_settings
from sabaa.sabaa.employee_workspace.employee_papers import EmployeePapers
from sabaa.sabaa.payroll_access import PAYROLL_ROLE

PRINT_FORMAT = "Employee Leave History"
DAYS_PER_YEAR = 365
# Each has an Arabic translation; from the 21st on the print shows "Leave 21".
ORDINALS = (
	_lt("First Leave"),
	_lt("Second Leave"),
	_lt("Third Leave"),
	_lt("Fourth Leave"),
	_lt("Fifth Leave"),
	_lt("Sixth Leave"),
	_lt("Seventh Leave"),
	_lt("Eighth Leave"),
	_lt("Ninth Leave"),
	_lt("Tenth Leave"),
	_lt("Eleventh Leave"),
	_lt("Twelfth Leave"),
	_lt("Thirteenth Leave"),
	_lt("Fourteenth Leave"),
	_lt("Fifteenth Leave"),
	_lt("Sixteenth Leave"),
	_lt("Seventeenth Leave"),
	_lt("Eighteenth Leave"),
	_lt("Nineteenth Leave"),
	_lt("Twentieth Leave"),
)
ALLOWANCE_FIELDS = (
	"custom_food_allowance",
	"custom_accommodation_allowance",
	"custom_travel_allowance",
	"custom_other_allowance",
)


def get_leave_history(employee: str) -> dict:
	"""Jinja method for the print format. Reads only what the printing user may read."""
	return LeaveHistory(employee).get_report()


class LeaveHistory:
	def __init__(self, employee: str):
		self.doc = frappe.get_doc("Employee", employee)
		self.doc.check_permission("read")
		self.is_arabic = (frappe.local.lang or "").startswith("ar")

	def get_report(self) -> dict:
		leaves = self.get_leaves()
		taken = flt(sum(flt(leave.days) for leave in leaves))
		return {
			"is_arabic": self.is_arabic,
			"employee": self.get_employee(),
			"leaves": leaves,
			"taken": taken,
			"summary": self.get_summary(taken),
			"salary": self.get_salary(),
		}

	def get_employee(self) -> dict:
		doc = self.doc
		papers = EmployeePapers([doc.name]).get_current_copies().get(doc.name, {})

		def paper(name, field):
			return (papers.get(name) or {}).get(field)

		return {
			"employee_name": self.local(doc.employee_name, doc.get("custom_full_name_ar")),
			"nationality": self.local(doc.nationality, doc.get("nationality_ar")),
			"qid_no": paper("QID", "reference_no"),
			"designation": _(doc.designation) if doc.designation else None,
			"sponsorship": self.local(doc.get("sponsorship"), doc.get("sponsorship_ar")),
			"place_of_work": self.local(doc.get("place_of_work"), doc.get("place_of_work_ar")),
			"passport_no": paper("Passport", "reference_no"),
			"passport_expiry": paper("Passport", "expiry_date"),
			"driving_license_expiry": paper("Driving License", "expiry_date"),
			"date_of_joining": doc.date_of_joining,
			"qid_expiry": paper("QID", "expiry_date"),
			"health_card_expiry": paper("Health Card", "expiry_date"),
			"relieving_date": doc.relieving_date,
		}

	def get_leaves(self) -> list[dict]:
		leaves = frappe.get_list(
			"Leave Application",
			filters={"employee": self.doc.name, "docstatus": 1, "status": "Approved"},
			fields=["name", "leave_type", "from_date", "to_date", "total_leave_days"],
			order_by="from_date asc",
			limit_page_length=0,
		)
		return [
			frappe._dict(
				number=get_leave_number(index),
				# The context keeps this print's leave type names apart from HRMS's own Arabic.
				leave_type=_(leave.leave_type, context=PRINT_FORMAT),
				departure=leave.from_date,
				arrival=leave.to_date,
				days=leave.total_leave_days,
			)
			for index, leave in enumerate(leaves, start=1)
		]

	def get_summary(self, taken: float) -> dict:
		stay_days = self.stay_days
		per_year = cint(get_settings().entitled_leave_days_per_year)
		entitled = round(stay_days / DAYS_PER_YEAR * per_year)
		return {
			"stay_days": stay_days,
			"entitled": entitled,
			"taken": taken,
			"difference": flt(entitled - taken),
		}

	@property
	def stay_days(self) -> int:
		"""Days in service: from joining to today, or to the relieving date once the employee left."""
		if not self.doc.date_of_joining:
			return 0
		end = getdate(today())
		if self.doc.relieving_date and getdate(self.doc.relieving_date) < end:
			end = getdate(self.doc.relieving_date)
		return max(date_diff(end, self.doc.date_of_joining), 0)

	def get_salary(self) -> dict | None:
		"""Salary only for Payroll Access, who alone may read payroll records (Task 13b)."""
		if PAYROLL_ROLE not in frappe.get_roles():
			return None

		meta = frappe.get_meta("Salary Structure Assignment")
		allowances = [field for field in ALLOWANCE_FIELDS if meta.has_field(field)]
		assignment = frappe.get_list(
			"Salary Structure Assignment",
			filters={"employee": self.doc.name, "docstatus": 1, "from_date": ("<=", today())},
			fields=["base", *allowances],
			order_by="from_date desc",
			limit_page_length=1,
		)
		if not assignment:
			return {}
		row = assignment[0]
		allowance_total = flt(sum(flt(row.get(field)) for field in allowances))
		return {
			"base": flt(row.base),
			"allowances": allowance_total,
			"total": flt(row.base) + allowance_total,
		}

	def local(self, english, arabic):
		return arabic if self.is_arabic and arabic else english


def get_leave_number(index: int) -> str:
	if index <= len(ORDINALS):
		return str(ORDINALS[index - 1])
	return _("Leave {0}").format(index)
