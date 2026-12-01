from dataclasses import asdict

import frappe
from frappe import _

from sabaa.sabaa.employee_workspace.paper_status import PAPERS, PaperStatus

COPY_FIELDS = ("reference_no", "issue_date", "expiry_date", "receiving_date", "place_of_issue", "attachment")
HISTORY_FIELDS = (
	"name",
	*COPY_FIELDS,
	"old_document_no",
	"status",
	"is_current",
	"approved_by",
	"approved_on",
	"rejection_reason",
	"owner",
	"creation",
)


class InvalidPaperError(frappe.ValidationError):
	pass


class EmployeePapers:
	"""The six official papers of employees, read from and written to Employee Reference."""

	def __init__(self, employees: list[str]):
		self.employees = employees

	def get_current_copies(self) -> dict[str, dict[str, dict]]:
		"""{employee: {paper: copy}} for the current copy of each paper, in one query."""
		if not self.employees:
			return {}

		copies = frappe.get_list(
			"Employee Reference",
			filters={"employee": ("in", self.employees), "document": ("in", PAPERS), "is_current": 1},
			fields=["name", "employee", "document", *COPY_FIELDS],
			limit_page_length=0,
		)
		result = {employee: {} for employee in self.employees}
		for copy in copies:
			result[copy.employee][copy.document] = copy
		return result

	def get_pending(self) -> dict[str, dict[str, str]]:
		"""{employee: {paper: pending renewal name}}."""
		if not self.employees:
			return {}

		pending = frappe.get_list(
			"Employee Reference",
			filters={"employee": ("in", self.employees), "status": "Pending Approval"},
			fields=["name", "employee", "document"],
			limit_page_length=0,
		)
		result = {employee: {} for employee in self.employees}
		for row in pending:
			result[row.employee][row.document] = row.name
		return result

	def get_paper_rows(self, employee: str) -> list[dict]:
		"""The Official Documents table of one employee."""
		current = self.get_current_copies().get(employee, {})
		pending = self.get_pending().get(employee, {})
		rows = []
		for paper in PAPERS:
			copy = current.get(paper) or {}
			status = PaperStatus.get(copy.get("expiry_date"), is_pending=paper in pending)
			rows.append(
				{"paper": paper, "copy": copy, "pending": pending.get(paper), "status": asdict(status)}
			)
		return rows


def get_paper_history(employee: str, paper: str) -> list[dict]:
	validate_paper(paper)
	rows = frappe.get_list(
		"Employee Reference",
		filters={"employee": employee, "document": paper},
		fields=list(HISTORY_FIELDS),
		order_by="creation desc",
		limit_page_length=0,
	)
	for row in rows:
		if row.status == "Pending Approval":
			add_approval_state(row)
	return rows


def add_approval_state(row) -> None:
	"""Who the waiting renewal waits for, and whether the current user is that approver."""
	renewal = frappe.get_doc("Employee Reference", row.name)
	row.waiting_for = renewal.current_level.title
	row.can_approve = renewal.can_approve


def submit_renewal(employee: str, paper: str, values: dict) -> str:
	"""Make a new copy that waits for approval. The current copy stays valid."""
	validate_paper(paper)
	frappe.get_doc("Employee", employee).check_permission("read")

	current_name = frappe.db.get_value(
		"Employee Reference", {"employee": employee, "document": paper, "is_current": 1}, "name"
	)
	renewal = frappe.new_doc("Employee Reference")
	renewal.update(get_copy_values(values))
	renewal.update({"employee": employee, "document": paper, "status": "Pending Approval"})

	if current_name:
		current = frappe.get_doc("Employee Reference", current_name)
		renewal.old_document_no = current.reference_no
		renewal.previous_reference = current.name
		renewal.previous_attachment = current.attachment

	renewal.insert()
	return renewal.name


def correct_copy(reference: str, values: dict) -> None:
	"""Fix a typing mistake on a copy. The status does not change."""
	doc = frappe.get_doc("Employee Reference", reference)
	doc.update(get_copy_values(values))
	doc.save()


def validate_paper(paper) -> None:
	if not isinstance(paper, str) or paper not in PAPERS:
		frappe.throw(_("Unknown paper: {0}.").format(paper), exc=InvalidPaperError)


def get_copy_values(values) -> dict:
	values = frappe.parse_json(values) or {}
	if not isinstance(values, dict):
		frappe.throw(_("Paper values must be an object."), exc=InvalidPaperError)

	unknown = set(values) - set(COPY_FIELDS)
	if unknown:
		frappe.throw(
			_("These fields cannot be set on a paper: {0}.").format(", ".join(sorted(unknown))),
			exc=InvalidPaperError,
		)
	return values
