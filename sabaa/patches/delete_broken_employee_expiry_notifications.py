import frappe

# These used Employee fields that remove_qid_passport_health_insurance_fields_from_employee deleted.
BROKEN_NOTIFICATIONS = (
	"Employee QID Expiry",
	"Employee Passport Expiry",
	"Employee Health Insurance Expiry",
	"Employee Driving License Expiry",
)


def execute():
	for name in BROKEN_NOTIFICATIONS:
		frappe.delete_doc("Notification", name, ignore_missing=True, force=True)
