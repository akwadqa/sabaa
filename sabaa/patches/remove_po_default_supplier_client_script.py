import frappe


def execute():
	"""The Default Supplier filter now ships in the app (purchase_order_default_supplier.js)."""
	if frappe.db.exists("Client Script", "Default Supplier"):
		frappe.delete_doc("Client Script", "Default Supplier", force=True)
