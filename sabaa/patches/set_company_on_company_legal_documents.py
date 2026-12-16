import frappe

DOCTYPE = "Company Legal Document"


def execute():
	"""Design decision 12: records saved before Company existed get the site's default company."""
	names = frappe.get_all(DOCTYPE, filters={"company": ("is", "not set")}, pluck="name")
	if not names:
		return

	company = frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")
	if not company:
		frappe.throw(f"No Company to set on {len(names)} {DOCTYPE} records.")

	for name in names:
		document = frappe.db.get_value(DOCTYPE, name, ["document_title", "document_type"], as_dict=True)
		title = f"{company} - {document.document_title or document.document_type}"
		frappe.db.set_value(DOCTYPE, name, {"company": company, "title": title}, update_modified=False)
