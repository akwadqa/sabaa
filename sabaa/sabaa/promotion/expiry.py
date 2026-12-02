import frappe
from frappe.utils import today

from sabaa.sabaa.doctype.sales_promotion.sales_promotion import refresh_promotion
from sabaa.sabaa.promotion import STATUS_ACTIVE, STATUS_QTY_REACHED


def end_expired_promotions() -> list[str]:
	"""Expire submitted promotions whose last day has passed. Returns the names whose status changed."""
	rows = frappe.get_all(
		"Sales Promotion",
		filters={
			"docstatus": 1,
			"status": ["in", [STATUS_ACTIVE, STATUS_QTY_REACHED]],
			"valid_upto": ["<", today()],
		},
		fields=["name", "status"],
		# the global lock order of the sales: promotion name first
		order_by="name asc",
	)
	changed = []
	for row in rows:
		refresh_promotion(row.name)
		if frappe.db.get_value("Sales Promotion", row.name, "status") != row.status:
			changed.append(row.name)

	return changed
