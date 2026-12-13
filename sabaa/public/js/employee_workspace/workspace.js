// Employee Workspace page: routes between the list view and one employee.
frappe.provide("sabaa.employee_workspace");

sabaa.employee_workspace.API = "sabaa.sabaa.employee_workspace.api.";

sabaa.employee_workspace.call = (method, args) =>
	frappe.call({ method: sabaa.employee_workspace.API + method, args, freeze: false });

// Values from the server always pass through esc() before they join HTML.
sabaa.employee_workspace.esc = (value) =>
	frappe.utils.escape_html(value == null ? "" : String(value));

sabaa.employee_workspace.pill = (status) => {
	const { esc } = sabaa.employee_workspace;
	return `<span class="indicator-pill ${esc(status.color)}">${esc(__(status.label))}</span>`;
};

sabaa.employee_workspace.avatar = (name, image, size = "small") => {
	const { esc, safe_url } = sabaa.employee_workspace;
	const src = safe_url(image);
	const inner = src
		? `<img class="avatar-frame" src="${esc(src)}" alt="">`
		: `<span class="avatar-frame standard-image">${esc(frappe.get_abbr(name || ""))}</span>`;
	return `<span class="avatar avatar-${size}" aria-hidden="true">${inner}</span>`;
};

// Attachment values are user input. Only site files and https links become links.
sabaa.employee_workspace.safe_url = (url) =>
	typeof url === "string" && (/^\/(?!\/)/.test(url) || url.startsWith("https://")) ? url : "";

sabaa.employee_workspace.file_link = (url, text) => {
	const { esc, safe_url } = sabaa.employee_workspace;
	const href = safe_url(url);
	if (!href) return "";
	return `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(text)}</a>`;
};

// Section titles and field labels come from the server in English. The browser translates them,
// like the rest of the page, so they follow the language the user sees. The context picks the
// right Arabic for words such as "Designation".
sabaa.employee_workspace.translate = (text) => __(text, null, "Employee Workspace");

sabaa.employee_workspace.date = (value) => (value ? frappe.datetime.str_to_user(value) : "");

sabaa.employee_workspace.Workspace = class Workspace {
	constructor(page, wrapper) {
		this.page = page;
		this.wrapper = wrapper;
		this.list = new sabaa.employee_workspace.ListView(this);
		this.record = new sabaa.employee_workspace.RecordView(this);
		this.order = [];
		window.addEventListener("beforeunload", (event) => {
			if (this.record.is_dirty) event.preventDefault();
		});
	}

	show() {
		const [, employee] = frappe.get_route();
		this.reset_page();
		if (employee) {
			this.record.show(decodeURIComponent(employee));
		} else {
			this.list.show();
		}
	}

	reset_page() {
		this.page.$title_area.removeClass("editable-title").find(".title-text").off(".ews");
		this.page.clear_actions();
		this.page.clear_indicator();
		this.page.clear_custom_actions();
		// add_button also puts each button in the ⋯ menu; clear it so the list keeps no employee actions.
		this.page.clear_menu();
		this.page.icon_group.empty().addClass("hide");
		this.page.sidebar.off(".ews").empty();
		this.page.main.off(".ews").empty();
	}

	open_employee(name) {
		frappe.set_route("employee-workspace", name);
	}

	open_list() {
		frappe.set_route("employee-workspace");
	}

	// Leave the employee only after the user agrees to drop unsaved changes.
	leave_record(go) {
		if (!this.record.is_dirty) return go();
		frappe.confirm(__("You have unsaved changes. Leave this employee without saving?"), () => {
			this.record.is_dirty = false;
			go();
		});
	}
};
