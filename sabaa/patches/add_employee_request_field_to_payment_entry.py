from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def execute():
	create_custom_fields(
		{
			"Payment Entry": [
				{
					"fieldname": "custom_employee_request",
					"fieldtype": "Link",
					"label": _("Employee Request"),
					"options": "Employee Request",
					"insert_after": "party_name",
					"depends_on": 'eval:doc.party_type=="Employee"',
					"no_copy": 1,
					"module": "Sabaa",
				},
			],
		},
		update=True,
	)
