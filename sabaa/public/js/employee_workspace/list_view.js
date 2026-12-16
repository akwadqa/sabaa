// List view: filters in the sidebar and the URL, one row per employee.
frappe.provide("sabaa.employee_workspace");

sabaa.employee_workspace.ListView = class ListView {
	static TEXT_FILTERS = [
		["name", __("ID")],
		["employee_name", __("Full Name")],
		["designation", __("Designation", null, "Employee Workspace")],
	];
	static PAGE_LENGTHS = [20, 100, 500];
	static DEFAULTS = { status: "Active", sort: "employee_name", page_length: 20 };

	constructor(workspace) {
		this.workspace = workspace;
		this.state = this.read_state();
	}

	show() {
		const { page } = this.workspace;
		this.state = this.read_state();
		page.set_title(__("Employee Workspace"));
		page.set_secondary_action(__("Open Report"), () =>
			frappe.set_route("query-report", "Employee Master Info", this.report_filters())
		);
		if (frappe.model.can_create("Employee")) {
			page.set_primary_action(__("Add Employee"), () => this.add_employee(), "add");
		}
		page.main.html(this.layout());
		this.bind();
		this.load();
	}

	// Ask for the required fields only, then open the new employee here to fill in the rest.
	add_employee() {
		frappe.ui.form
			.make_quick_entry(
				"Employee",
				(doc) => this.workspace.open_employee(doc.name),
				null,
				null,
				true
			)
			.then((quick_entry) => ListView.keep_date_pickers_on_screen(quick_entry.dialog));
	}

	// Frappe opens a date picker below its field when it fits neither above nor below. The picker
	// lives outside the dialog, so on a short screen it falls off the bottom and cannot be reached.
	static keep_date_pickers_on_screen(dialog) {
		if (!dialog) return;
		const margin = 8;
		const controls = Object.values(dialog.fields_dict).filter((control) => control.datepicker);
		controls.forEach((control) => {
			const set_position = control.update_datepicker_position.bind(control);
			control.update_datepicker_position = () => {
				set_position();
				const $picker = control.datepicker.$datepicker;
				const rect = $picker[0].getBoundingClientRect();
				const overflow = rect.bottom - (window.innerHeight - margin);
				if (overflow <= 0) return;
				const shift = Math.min(overflow, rect.top - margin);
				$picker.css("top", parseFloat($picker.css("top")) - shift);
			};
		});
		// An open picker does not follow the dialog when it scrolls.
		dialog.$wrapper.on("scroll", () =>
			controls.forEach((control) => control.datepicker.hide())
		);
	}

	read_state() {
		const params = frappe.utils.get_query_params();
		return {
			name: params.name || "",
			employee_name: params.employee_name || "",
			designation: params.designation || "",
			status: params.status || "Active",
			department: params.department || "",
			paper_status: params.paper_status || "",
			sort: params.sort || "employee_name",
			page_length: Number(params.page_length) || 20,
		};
	}

	// Keep filters in the URL, so refresh and Back keep them.
	write_state() {
		const params = new URLSearchParams();
		for (const [key, value] of Object.entries(this.state)) {
			if (value && value !== ListView.DEFAULTS[key]) params.set(key, value);
		}
		const query = params.toString();
		window.history.replaceState(
			null,
			"",
			"/app/employee-workspace" + (query ? "?" + query : "")
		);
	}

	layout() {
		const { esc } = sabaa.employee_workspace;
		const inputs = ListView.TEXT_FILTERS.map(
			([key, label]) =>
				`<input class="form-control ews-filter" data-key="${key}" placeholder="${esc(
					label
				)}"
					aria-label="${esc(label)}" value="${esc(this.state[key])}">`
		).join("");
		const statuses = ["Active", "Inactive", "Suspended", "Left"]
			.map(
				(s) =>
					`<option value="${s}" ${s === this.state.status ? "selected" : ""}>${__(
						s
					)}</option>`
			)
			.join("");
		return `
			<div class="ews-list frappe-card">
				<div class="ews-filter-bar">
					${inputs}
					<select class="form-control ews-filter" data-key="status" aria-label="${__(
						"Status"
					)}">${statuses}</select>
					<button class="btn btn-default btn-sm ews-sort" aria-pressed="${
						this.state.sort === "nearest_expiry"
					}">
						${__("Nearest Expiry")}</button>
					<button class="btn btn-default btn-sm ews-clear hidden">${__(
						"Clear filters",
						null,
						"Employee Workspace"
					)}</button>
				</div>
				<div class="ews-table-box"></div>
				<div class="ews-list-footer">
					<div class="btn-group" role="group" aria-label="${__("Rows per page")}">
						${ListView.PAGE_LENGTHS.map(
							(n) => `<button class="btn btn-default btn-xs ews-page-length
								${n === this.state.page_length ? "active" : ""}" data-length="${n}">${n}</button>`
						).join("")}
					</div>
					<span class="text-muted ews-count"></span>
				</div>
			</div>`;
	}

	bind() {
		const main = this.workspace.page.main;
		main.on(
			"input.ews change.ews",
			".ews-filter",
			frappe.utils.debounce((e) => {
				this.state[e.target.dataset.key] = e.target.value.trim();
				this.load();
			}, 300)
		);
		main.on("click.ews", ".ews-sort", () => {
			this.state.sort =
				this.state.sort === "nearest_expiry" ? "employee_name" : "nearest_expiry";
			main.find(".ews-sort").attr("aria-pressed", this.state.sort === "nearest_expiry");
			this.load();
		});
		main.on("click.ews", ".ews-clear", () => this.clear_filters());
		main.on("click.ews", ".ews-page-length", (e) => {
			this.state.page_length = Number(e.currentTarget.dataset.length);
			main.find(".ews-page-length").removeClass("active");
			$(e.currentTarget).addClass("active");
			this.load();
		});
		main.on("click.ews", "tr[data-name]", (e) => {
			if ($(e.target).closest("a, button, input").length) return;
			this.workspace.open_employee(e.currentTarget.dataset.name);
		});
		this.workspace.page.sidebar.on("click.ews", ".ews-side-filter", (e) => {
			const { key, value } = e.currentTarget.dataset;
			this.state[key] = this.state[key] === value ? "" : value;
			this.load();
		});
	}

	clear_filters() {
		Object.assign(this.state, {
			name: "",
			employee_name: "",
			designation: "",
			department: "",
			paper_status: "",
		});
		this.workspace.page.main.find("input.ews-filter").val("");
		this.load();
	}

	load() {
		this.write_state();
		const { sort, page_length, ...filters } = this.state;
		this.workspace.page.main.find(".ews-clear").toggleClass("hidden", !this.has_filters());
		sabaa.employee_workspace
			.call("get_employees", { filters, sort, page_length })
			.then((r) => {
				this.result = r.message;
				this.workspace.order = this.result.rows.map((row) => row.name);
				this.render_sidebar();
				this.render_table();
			});
	}

	has_filters() {
		const s = this.state;
		return Boolean(
			s.name || s.employee_name || s.designation || s.department || s.paper_status
		);
	}

	render_sidebar() {
		const { esc } = sabaa.employee_workspace;
		const item = (key, value, label, count, pill = "") => {
			const on = this.state[key] === value;
			return `<button class="ews-side-filter ${on ? "active" : ""}" data-key="${key}"
				data-value="${esc(value)}" aria-pressed="${on}">
				<span>${pill}${esc(label)}</span><span class="text-muted">${esc(count)}</span></button>`;
		};
		const papers = this.result.paper_filters
			.map((p) =>
				item(
					"paper_status",
					p.key,
					__(p.label),
					p.count,
					`<span class="indicator ${esc(p.color)}"></span>`
				)
			)
			.join("");
		const departments = Object.entries(this.result.department_counts)
			.sort(([a], [b]) => a.localeCompare(b))
			.map(([name, count]) => item("department", name, name, count))
			.join("");
		this.workspace.page.sidebar.html(`
			<div class="ews-sidebar overlay-sidebar">
				<p class="ews-side-title">${__("Papers")}</p>${papers}
				<p class="ews-side-title">${__("Department")}</p>${departments}
			</div>`);
	}

	render_table() {
		const { esc, pill, date } = sabaa.employee_workspace;
		const { rows, total, all_count } = this.result;
		const box = this.workspace.page.main.find(".ews-table-box");
		this.workspace.page.main
			.find(".ews-count")
			.text(__("{0} of {1} employees", [Math.min(rows.length, total), all_count]));

		if (!rows.length) {
			box.html(`<div class="ews-empty">
				<p>${__("No employees match these filters")}</p>
				<button class="btn btn-default btn-sm ews-clear">${__(
					"Clear filters",
					null,
					"Employee Workspace"
				)}</button></div>`);
			return;
		}

		const expiry = (value, status) =>
			value ? `${pill(status)} <span>${esc(date(value))}</span>` : pill(status);
		box.html(`<table class="table ews-table">
			<thead><tr>
				<th>${__("ID")}</th><th>${__("Full Name")}</th><th>${__("Full Name (Arabic)")}</th><th>${__(
			"Status"
		)}</th><th>${__("Department")}</th>
				<th>${__("Designation", null, "Employee Workspace")}</th><th>${__("Nationality")}</th><th>${__(
			"QID Expiry"
		)}</th>
				<th>${__("Passport Expiry")}</th><th>${__("Papers")}</th>
			</tr></thead>
			<tbody>${rows
				.map(
					(r) => `<tr data-name="${esc(r.name)}">
					<td class="text-muted">${esc(r.name)}</td>
					<td><a href="/app/employee-workspace/${encodeURIComponent(r.name)}" class="ews-name">
						${sabaa.employee_workspace.avatar(r.employee_name, r.image)} ${esc(r.employee_name)}</a></td>
					<td><bdi dir="rtl" lang="ar">${esc(r.custom_full_name_ar)}</bdi></td>
					<td>${esc(__(r.status))}</td><td>${esc(r.department)}</td><td>${esc(r.designation)}</td>
					<td>${esc(r.nationality)}</td><td>${expiry(r.qid_expiry, r.qid_status)}</td>
					<td>${expiry(r.passport_expiry, r.passport_status)}</td><td>${pill(r.papers)}</td></tr>`
				)
				.join("")}</tbody></table>`);
	}

	report_filters() {
		const filters = { status: this.state.status };
		if (this.state.department) filters.department = this.state.department;
		if (this.state.paper_status) filters.paper_status = this.state.paper_status;
		return filters;
	}
};
