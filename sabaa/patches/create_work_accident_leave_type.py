import frappe

LEAVE_TYPE = "Work Accident Leave"
MAX_DAYS = 180


def execute():
	if frappe.db.exists("Leave Type", LEAVE_TYPE):
		return

	frappe.get_doc(
		{
			"doctype": "Leave Type",
			"leave_type_name": LEAVE_TYPE,
			"is_lwp": 0,
			"max_leaves_allowed": MAX_DAYS,
			"max_continuous_days_allowed": MAX_DAYS,
			# Six months of calendar days, so holidays inside the leave count too.
			"include_holiday": 1,
		}
	).insert()
