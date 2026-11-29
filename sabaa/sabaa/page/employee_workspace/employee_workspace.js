frappe.provide("sabaa.employee_workspace");

frappe.pages["employee-workspace"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Employee Workspace"),
		single_column: false,
	});
	frappe.breadcrumbs.add("HR");
	setup_sidebar_toggle(page, wrapper);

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
	wrapper.page.sidebar.toggle(wrapper.is_sidebar_open);
	wrapper.page.update_sidebar_icon();
	wrapper.employee_workspace?.show();
};

// akwad_frappe_fixes hides page sidebars and binds the toggle handler of every page to every
// toggle button, so a click on another page can hide this sidebar. This page owns its toggle and
// opens with the sidebar shown, because the filters live there. On a phone, .overlay-sidebar keeps
// the sidebar off screen until the toggle opens it.
function setup_sidebar_toggle(page, wrapper) {
	wrapper.is_sidebar_open = true;
	page.sidebar.show();
	page.update_sidebar_icon();

	$(wrapper)
		.find(".sidebar-toggle-btn")
		.off("click")
		.on("click", (e) => {
			e.stopImmediatePropagation();
			if (frappe.utils.is_xs() || frappe.utils.is_sm()) {
				page.setup_overlay_sidebar();
			} else {
				wrapper.is_sidebar_open = !wrapper.is_sidebar_open;
				page.sidebar.toggle(wrapper.is_sidebar_open);
			}
			page.update_sidebar_icon();
		});
}
