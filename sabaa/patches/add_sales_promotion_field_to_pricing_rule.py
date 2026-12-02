from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def execute():
	create_custom_fields(
		{
			"Pricing Rule": [
				{
					"fieldname": "sales_promotion",
					"label": "Sales Promotion",
					"fieldtype": "Link",
					"options": "Sales Promotion",
					"insert_after": "title",
					"read_only": 1,
					"no_copy": 1,
					"in_standard_filter": 1,
					"search_index": 1,
					"module": "Sabaa",
				},
			],
		},
		ignore_validate=True,
		update=True,
	)
