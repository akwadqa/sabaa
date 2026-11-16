import frappe

STATUS_DRAFT = "Draft"
STATUS_ACTIVE = "Active"
STATUS_EXPIRED = "Ended - Expired"
STATUS_QTY_REACHED = "Ended - Quantity Reached"
STATUS_CANCELLED = "Cancelled"
STATUSES = (STATUS_DRAFT, STATUS_ACTIVE, STATUS_EXPIRED, STATUS_QTY_REACHED, STATUS_CANCELLED)


class PromotionSetupError(frappe.ValidationError):
	pass


class PromotionLimitError(frappe.ValidationError):
	pass
