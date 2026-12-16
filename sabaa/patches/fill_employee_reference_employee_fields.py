import frappe


def execute():
	for employee in frappe.get_all("Employee", fields=["name", "employee_name", "status"]):
		frappe.db.set_value(
			"Employee Reference",
			{"employee": employee.name},
			{"employee_name": employee.employee_name, "employee_status": employee.status},
			update_modified=False,
		)
