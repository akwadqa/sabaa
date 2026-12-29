# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class EmployeeRequestApproval(Document):
	"""One approved level of an Employee Request: written by the approval flow only."""
