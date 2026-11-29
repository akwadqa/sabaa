frappe.provide("sabaa.employee_workspace");

frappe.pages["employee-workspace"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Employee Workspace"),
		single_column: false,
	});
	frappe.breadcrumbs.add("HR");
	// akwad_frappe_fixes collapses page sidebars by default. The filters live in this sidebar.
	// On a phone, .overlay-sidebar keeps it off screen until the menu button opens it.
	page.sidebar.show();
	page.update_sidebar_icon();

	const base = "/assets/sabaa/js/employee_workspace/";
	frappe.require(
		["workspace.js", "list_view.js", "record_view.js", "renewal_panel.js"].map(
			(f) => base + f
		),
		() => {
			wrapper.employee_workspace = new sabaa.employee_workspace.Workspace(page, wrapper);
			wrapper.employee_workspace.show();
		}
	);
};

frappe.pages["employee-workspace"].on_page_show = (wrapper) => {
	wrapper.employee_workspace?.show();
};
