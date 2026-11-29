import frappe


def execute():
	# Copies made before the approval step were valid when HR entered them.
	frappe.db.set_value("Employee Reference", {"status": ("in", ("", "Draft"))}, "status", "Approved")
	frappe.db.set_value("Employee Reference", {"document": "Health Insurance"}, "document", "Insurance")
