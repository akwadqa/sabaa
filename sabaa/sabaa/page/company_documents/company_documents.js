// Company Documents page (design decision 11): view, add, edit, renew and cancel company legal
// documents, see their history and open the report, without the DocType form.
frappe.pages["company-documents"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Company Documents"),
		single_column: true,
	});
	frappe.breadcrumbs.add("HR");

	const base = "/assets/sabaa/js/company_documents/";
	frappe.require(
		["common.js", "dialogs.js", "panel.js", "page.js"].map((file) => base + file),
		() => {
			wrapper.company_documents = new sabaa.company_documents.Page(page, wrapper);
			wrapper.company_documents.show();
		}
	);
};

frappe.pages["company-documents"].on_page_show = (wrapper) => {
	wrapper.company_documents?.show();
};
