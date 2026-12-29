# Copyright (c) 2026, Akwad Programming and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

ACTIVE = "Active"
DISABLED = "Disabled"


class RequestType(Document):
	pass


def is_request_type_disabled(request_type: str) -> bool:
	return frappe.db.get_value("Request Type", request_type, "status") == DISABLED
