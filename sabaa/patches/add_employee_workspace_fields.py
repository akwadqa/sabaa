from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

FUEL_TYPES = ("Normal", "Premium")


def execute():
	create_custom_fields(
		{
			"Employee": [
				{
					"fieldname": "custom_full_name_ar",
					"label": _("Full Name (Arabic)"),
					"fieldtype": "Data",
					"insert_after": "employee_name",
					"module": "Sabaa",
				},
				{
					"fieldname": "custom_last_vacation_entry_date",
					"label": _("Last Vacation Entry Date"),
					"fieldtype": "Date",
					"insert_after": "custom_return_from_vacation",
					"module": "Sabaa",
				},
			],
			"Vehicle": [
				{
					"fieldname": "custom_vehicle_owner",
					"label": _("Vehicle Owner"),
					"fieldtype": "Data",
					"insert_after": "employee",
					"module": "Sabaa",
				},
				{
					"fieldname": "custom_istimara_no",
					"label": _("Istimara No."),
					"fieldtype": "Data",
					"insert_after": "custom_vehicle_owner",
					"module": "Sabaa",
				},
				{
					"fieldname": "custom_istimara_expiry",
					"label": _("Istimara Expiry"),
					"fieldtype": "Date",
					"insert_after": "custom_istimara_no",
					"search_index": 1,
					"module": "Sabaa",
				},
			],
		},
		ignore_validate=True,
		update=True,
	)

	# Existing vehicles keep their old value. HR sets Normal or Premium on each one.
	make_property_setter("Vehicle", "fuel_type", "options", "\n".join(FUEL_TYPES), "Text")
