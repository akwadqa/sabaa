from dataclasses import asdict

import frappe
from frappe import _
from frappe.utils import cstr, today
from hrms.hr.doctype.leave_application.leave_application import get_leave_details

from sabaa.sabaa.doctype.employee_workspace_settings.employee_workspace_settings import get_settings
from sabaa.sabaa.employee_workspace.employee_papers import EmployeePapers
from sabaa.sabaa.employee_workspace.paper_status import PaperStatus

# Section layout of the employee view. The editable Employee fields come from here only.
# Titles and labels go to the page in English; the browser translates them (workspace.js, translate).
SECTIONS = (
	(
		"overview",
		"Overview",
		(
			("first_name", "middle_name", "last_name", "custom_full_name_ar", "status"),
			("department", "designation", "nationality", "cell_number"),
			("date_of_birth", "date_of_joining", "custom_last_vacation_entry_date", "bank_name", "iban"),
		),
	),
	(
		"contact",
		"Address and Contact",
		(
			("current_address",),
			("person_to_be_contacted", "relation"),
			("emergency_phone_number", "company_email"),
		),
	),
	(
		"attendance",
		"Attendance and Shift",
		(("attendance_device_id", "custom_hfdevice"), ("holiday_list", "default_shift"), ("reports_to",)),
	),
	("approvers", "Approvers", (("leave_approver",), ("expense_approver",), ("shift_request_approver",))),
	("salary", "Salary", (("salary_mode",), ("bank_ac_no",), ("payroll_cost_center",))),
)
EDITABLE_EMPLOYEE_FIELDS = frozenset(
	fieldname for _key, _title, columns in SECTIONS for column in columns for fieldname in column
)
VEHICLE_READ_ONLY_FIELDS = ("license_plate", "make", "model")
EDITABLE_VEHICLE_FIELDS = frozenset(
	("custom_vehicle_owner", "fuel_type", "custom_istimara_no", "custom_istimara_expiry")
)
VEHICLE_FIELDS = (*VEHICLE_READ_ONLY_FIELDS, *sorted(EDITABLE_VEHICLE_FIELDS))
LEAVE_HISTORY_LIMIT = 20


class InvalidWorkspaceValuesError(frappe.ValidationError):
	pass


class EmployeeRecord:
	"""One employee as the Employee Workspace shows and saves it."""

	def __init__(self, name: str):
		if not isinstance(name, str):
			frappe.throw(_("Employee must be a name."), exc=InvalidWorkspaceValuesError)
		self.doc = frappe.get_doc("Employee", name)
		self.doc.check_permission("read")

	def get_view(self) -> dict:
		return {
			"name": self.doc.name,
			"employee_name": self.doc.employee_name,
			"image": self.doc.image,
			"modified": cstr(self.doc.modified),
			"can_write": self.doc.has_permission("write"),
			"can_rename": self.can_rename,
			"sections": self.get_sections(),
			"papers": EmployeePapers([self.doc.name]).get_paper_rows(self.doc.name),
			"vehicle": self.get_vehicle(),
			"leave": self.get_leave(),
			"renewal_letter_head": get_settings().renewal_form_letter_head,
		}

	@property
	def can_rename(self) -> bool:
		"""The same check as the Employee form's Rename; Frappe's rename checks write again on the server."""
		return bool(self.doc.meta.allow_rename and self.doc.has_permission("write"))

	def save(self, values, modified: str) -> dict:
		values = parse_values(values, EDITABLE_EMPLOYEE_FIELDS, _("Employee"))
		if cstr(self.doc.modified) != cstr(modified):
			frappe.throw(
				_("Someone saved this employee after you opened it. Reload the employee and try again."),
				exc=frappe.TimestampMismatchError,
			)

		self.doc.update(values)
		self.doc.save()
		return self.get_view()

	def set_image(self, file_url: str | None) -> dict:
		"""Change or remove the photo, as the Employee form sidebar does."""
		self.doc.check_permission("write")
		if file_url and not isinstance(file_url, str):
			frappe.throw(_("The photo must be a file link."), exc=InvalidWorkspaceValuesError)
		# Only a file uploaded to this employee, so the photo cannot point at another record's file.
		if file_url and not frappe.db.exists("File", self.get_file_filters(file_url)):
			frappe.throw(_("Upload the photo to this employee first."), exc=InvalidWorkspaceValuesError)

		old_image, previous_modified = self.doc.image, cstr(self.doc.modified)
		self.doc.image = file_url or None
		self.doc.save()
		# Remove deletes the photo's attachment, as the Employee form does. Change keeps the old one.
		if old_image and not file_url:
			self.delete_image_file(old_image)
		return {
			"image": self.doc.image,
			"modified": cstr(self.doc.modified),
			"previous_modified": previous_modified,
		}

	def get_file_filters(self, file_url: str) -> dict:
		return {"file_url": file_url, "attached_to_doctype": "Employee", "attached_to_name": self.doc.name}

	def delete_image_file(self, file_url: str) -> None:
		# delete_doc checks the File permission, which follows write access to the employee.
		for file_name in frappe.get_all("File", filters=self.get_file_filters(file_url), pluck="name"):
			frappe.delete_doc("File", file_name)

	def get_sections(self) -> list[dict]:
		meta = frappe.get_meta("Employee")
		return [
			{
				"key": key,
				"title": title,
				"columns": [
					[self.describe_field(meta, fieldname) for fieldname in column] for column in columns
				],
			}
			for key, title, columns in SECTIONS
		]

	def describe_field(self, meta, fieldname: str) -> dict:
		field = meta.get_field(fieldname)
		return {
			"fieldname": fieldname,
			"label": field.label,
			"fieldtype": field.fieldtype,
			"options": field.options,
			"reqd": field.reqd,
			"value": self.doc.get(fieldname),
		}

	def get_vehicle(self) -> dict | None:
		plate = self.doc.get("license_plate")
		if not plate or not frappe.has_permission("Vehicle", "read", plate):
			return None

		vehicle = frappe.db.get_value("Vehicle", plate, list(VEHICLE_FIELDS), as_dict=True)
		if not vehicle:
			return None

		meta = frappe.get_meta("Vehicle")
		fuel_types = meta.get_field("fuel_type").options.split("\n")
		vehicle.fuel_types = fuel_types
		# An old value such as Petrol shows as empty, so HR must pick a new one.
		vehicle.fuel_type = vehicle.fuel_type if vehicle.fuel_type in fuel_types else None
		vehicle.istimara_status = asdict(PaperStatus.get(vehicle.custom_istimara_expiry))
		vehicle.can_write = frappe.has_permission("Vehicle", "write", plate)
		return vehicle

	def get_leave(self) -> dict:
		allocations = get_leave_details(self.doc.name, today()).get("leave_allocation", {})
		history = frappe.get_list(
			"Leave Application",
			filters={"employee": self.doc.name, "docstatus": 1, "status": "Approved"},
			fields=["name", "leave_type", "from_date", "to_date", "total_leave_days", "status"],
			order_by="from_date desc",
			limit_page_length=LEAVE_HISTORY_LIMIT,
		)
		return {
			"balances": [{"leave_type": leave_type, **values} for leave_type, values in allocations.items()],
			"history": history,
		}


def save_vehicle(vehicle: str, values) -> None:
	values = parse_values(values, EDITABLE_VEHICLE_FIELDS, _("Vehicle"))
	doc = frappe.get_doc("Vehicle", vehicle)
	doc.update(values)

	fuel_types = doc.meta.get_field("fuel_type").options.split("\n")
	if doc.fuel_type and doc.fuel_type not in fuel_types:
		frappe.throw(
			_("Pick a fuel type ({0}) before you save the vehicle.").format(_(" or ").join(fuel_types)),
			exc=InvalidWorkspaceValuesError,
		)

	doc.save()


def parse_values(values, allowed: frozenset, label: str) -> dict:
	values = frappe.parse_json(values) or {}
	if not isinstance(values, dict):
		frappe.throw(_("{0} values must be an object.").format(label), exc=InvalidWorkspaceValuesError)

	unknown = set(values) - allowed
	if unknown:
		frappe.throw(
			_("These {0} fields cannot be changed here: {1}.").format(label, ", ".join(sorted(unknown))),
			exc=InvalidWorkspaceValuesError,
		)
	return values
