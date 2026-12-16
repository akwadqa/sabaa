"""Limits payroll records to the Payroll Access role.

The client wants only two users to see payroll data. The HR roles open payroll records by default,
so their rules on every Payroll DocType move to Payroll Access. Employee rules stay, so employees
still see their own salary slips. Payroll reports follow, because they check the permission of the
Salary Slip or Payroll Entry they read.

This runs once from a patch. An administrator can change the rules later and a migrate keeps them.
"""

import frappe
from frappe.permissions import setup_custom_perms

PAYROLL_ROLE = "Payroll Access"
REPLACED_ROLES = ("HR Manager", "HR User", "System Manager")
# Settings only, no salary data. System Manager keeps them.
KEPT_DOCTYPES = ("Payroll Settings",)
RIGHTS = (
	"select",
	"read",
	"write",
	"create",
	"delete",
	"submit",
	"cancel",
	"amend",
	"report",
	"export",
	"import",
	"print",
	"email",
	"share",
)


def limit_payroll_records():
	for doctype in get_payroll_doctypes():
		limit_doctype(doctype)


def get_payroll_doctypes() -> list[str]:
	return frappe.get_all(
		"DocType",
		filters={"module": "Payroll", "istable": 0, "name": ("not in", KEPT_DOCTYPES)},
		pluck="name",
	)


def limit_doctype(doctype: str):
	"""Move the rules of the HR and system roles on one DocType to Payroll Access."""
	if not has_replaced_rules(doctype):
		return

	# Custom rules replace the standard ones, so copy the standard rules first to keep other roles.
	setup_custom_perms(doctype)
	rules = frappe.get_all(
		"Custom DocPerm",
		filters={"parent": doctype, "role": ("in", REPLACED_ROLES)},
		fields=["name", "permlevel", *RIGHTS],
	)
	if not rules:
		return

	rights_by_level = {}
	for rule in rules:
		level = rights_by_level.setdefault(rule.permlevel, dict.fromkeys(RIGHTS, 0))
		for right in RIGHTS:
			level[right] = max(level[right], rule[right])

	frappe.db.delete("Custom DocPerm", {"name": ("in", [rule.name for rule in rules])})
	for permlevel, rights in rights_by_level.items():
		add_payroll_rule(doctype, permlevel, rights)

	frappe.clear_cache(doctype=doctype)


def has_replaced_rules(doctype: str) -> bool:
	table = "Custom DocPerm" if frappe.db.exists("Custom DocPerm", {"parent": doctype}) else "DocPerm"
	return bool(frappe.db.exists(table, {"parent": doctype, "role": ("in", REPLACED_ROLES)}))


def add_payroll_rule(doctype: str, permlevel: int, rights: dict):
	name = frappe.db.get_value(
		"Custom DocPerm",
		{"parent": doctype, "role": PAYROLL_ROLE, "permlevel": permlevel, "if_owner": 0},
	)
	if name:
		rule = frappe.get_doc("Custom DocPerm", name)
		rule.update({right: max(rule.get(right) or 0, value) for right, value in rights.items()})
		rule.save()
		return

	frappe.get_doc(
		{
			"doctype": "Custom DocPerm",
			"parent": doctype,
			"parenttype": "DocType",
			"parentfield": "permissions",
			"role": PAYROLL_ROLE,
			"permlevel": permlevel,
			**rights,
		}
	).insert()
