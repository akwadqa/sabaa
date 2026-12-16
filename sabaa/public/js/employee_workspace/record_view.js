// Employee view: every section of one employee in one scroll, with one Save.
frappe.provide("sabaa.employee_workspace");

// The languages of the Employee Leave History print: its labels exist in English and Arabic.
sabaa.employee_workspace.PRINT_LANGUAGES = [
	["en", "English"],
	["ar", "العربية"],
];

sabaa.employee_workspace.RecordView = class RecordView {
	static NEEDS_ACTION = ["expired", "due_30", "due_60"];

	constructor(workspace) {
		this.workspace = workspace;
		this.is_dirty = false;
	}

	show(name) {
		this.name = name;
		this.collapsed = this.collapsed || {};
		this.workspace.page.set_title(__("Loading..."));
		sabaa.employee_workspace
			.call("get_employee", { name })
			.then((r) => this.render(r.message));
	}

	reload() {
		this.workspace.reset_page();
		this.show(this.name);
	}

	render(view) {
		const page = this.workspace.page;
		this.view = view;
		this.employee_values = {};
		this.vehicle_values = {};
		this.set_dirty(false);

		page.set_title(view.employee_name);
		this.setup_rename_title();
		page.set_primary_action(__("Save"), () => this.save());
		this.add_header_buttons();
		this.render_sidebar();

		page.main.html(`<div class="ews-record frappe-card">
			<div class="ews-sections-top"></div>
			<section class="ews-section" id="ews-sec-docs"></section>
			<section class="ews-section" id="ews-sec-renewal"></section>
			<section class="ews-section" id="ews-sec-vehicle"></section>
			<section class="ews-section" id="ews-sec-leave"></section>
			<div class="ews-sections-end"></div>
		</div>`);

		const [overview, ...rest] = view.sections;
		this.render_field_section(page.main.find(".ews-sections-top"), overview);
		this.render_id_field(page.main.find(".ews-sections-top .ews-col").first());
		this.render_papers(page.main.find("#ews-sec-docs"));
		this.renewal = new sabaa.employee_workspace.RenewalPanel(
			this,
			page.main.find("#ews-sec-renewal")
		);
		this.render_vehicle(page.main.find("#ews-sec-vehicle"));
		this.render_leave(page.main.find("#ews-sec-leave"));
		rest.forEach((section) =>
			this.render_field_section(page.main.find(".ews-sections-end"), section)
		);
		this.bind();
	}

	add_header_buttons() {
		const page = this.workspace.page;
		const order = this.workspace.order;
		const index = order.indexOf(this.name);
		const open = (name) =>
			this.workspace.leave_record(() => this.workspace.open_employee(name));
		page.add_button(__("All Employees"), () =>
			this.workspace.leave_record(() => this.workspace.open_list())
		);
		if (index >= 0 && order.length > 1) {
			const step = (by) => order[(index + by + order.length) % order.length];
			const previous = __("Previous employee");
			const next = __("Next employee");
			page.add_action_icon("left", () => open(step(-1)), "", previous).attr(
				"aria-label",
				previous
			);
			page.add_action_icon("right", () => open(step(1)), "", next).attr("aria-label", next);
		}
		page.add_button(__("Print Master Sheet"), () => {
			const params = new URLSearchParams({
				doctype: "Employee",
				name: this.name,
				format: "Employee Master Sheet",
			});
			window.open("/printview?" + params.toString(), "_blank", "noopener");
		});
		// The ⋯ menu holds only the phone copies of these buttons, so show it on phones only, as
		// Frappe's add_inner_button does; on a computer it would open empty.
		page.menu_btn_group.addClass("hidden-xl");
	}

	render_sidebar() {
		const { esc, avatar } = sabaa.employee_workspace;
		const overview = Object.fromEntries(
			this.view.sections[0].columns.flat().map((field) => [field.fieldname, field.value])
		);
		const flagged = this.view.papers.filter((p) =>
			RecordView.NEEDS_ACTION.includes(p.status.key)
		).length;
		const links = [
			["overview", __("Overview")],
			["docs", __("Official Documents"), flagged],
			["renewal", __("Document Renewal")],
			["vehicle", __("Vehicle")],
			["leave", __("Leave", null, "Employee Workspace")],
			...this.view.sections
				.slice(1)
				.map((s) => [s.key, sabaa.employee_workspace.translate(s.title)]),
		];
		this.workspace.page.sidebar.html(`<div class="ews-sidebar overlay-sidebar">
			<div class="ews-profile">
				${this.view.can_write ? this.photo_menu() : avatar(this.view.employee_name, this.view.image, "xl")}
				<p class="ews-ar" dir="rtl" lang="ar">${esc(overview.custom_full_name_ar)}</p>
				<p class="text-muted">${esc(overview.designation)}</p>
				<p class="text-muted small">${esc(this.view.name)}</p>
			</div>
			<p class="ews-side-title">${__("Sections")}</p>
			<nav aria-label="${__("Sections")}">${links
			.map(
				([key, title, badge]) => `<button class="ews-side-filter" data-section="${key}">
					<span>${esc(title)}</span>${
					badge ? `<span class="indicator-pill red">${badge}</span>` : ""
				}</button>`
			)
			.join("")}</nav>
		</div>`);
	}

	// The photo opens a Change and Remove menu, as in the Employee form sidebar.
	photo_menu() {
		const { avatar } = sabaa.employee_workspace;
		return `<div class="dropdown ews-photo">
			<button class="btn ews-photo-btn" data-toggle="dropdown" data-display="static" aria-haspopup="true"
				aria-expanded="false" aria-label="${__("Change photo")}">
				${avatar(this.view.employee_name, this.view.image, "xl")}</button>
			<div class="dropdown-menu">
				<button class="dropdown-item ews-photo-change">${__("Change")}</button>
				${this.view.image ? `<button class="dropdown-item ews-photo-remove">${__("Remove")}</button>` : ""}
			</div>
		</div>`;
	}

	// The same upload as the Employee form's image field: an image file attached to this employee.
	upload_photo() {
		new frappe.ui.FileUploader({
			doctype: "Employee",
			docname: this.name,
			fieldname: "image",
			allow_multiple: false,
			restrictions: { allowed_file_types: ["image/*"] },
			on_success: (file) => this.set_photo(file.file_url),
		});
	}

	remove_photo() {
		frappe.confirm(__("Remove the photo of {0}?", [this.view.employee_name]), () =>
			this.set_photo(null)
		);
	}

	// Saves the photo at once. Unsaved edits stay on the page and keep their own Save.
	set_photo(file_url) {
		const args = { name: this.name, file_url };
		frappe
			.call({
				method: sabaa.employee_workspace.API + "set_employee_image",
				args,
				freeze: true,
			})
			.then(({ message }) => {
				this.view.image = message.image;
				// Keep an older timestamp when someone else saved meanwhile, so Save still warns.
				if (message.previous_modified === this.view.modified) {
					this.view.modified = message.modified;
				}
				this.render_sidebar();
				frappe.show_alert({ message: __("Photo saved"), indicator: "green" });
			});
	}

	render_field_section(container, section) {
		const { translate } = sabaa.employee_workspace;
		const body = this.add_section(container, section.key, translate(section.title));
		const columns = $(`<div class="ews-cols"></div>`).appendTo(body);
		section.columns.forEach((fields) => {
			const column = $(`<div class="ews-col"></div>`).appendTo(columns);
			fields.forEach((field) =>
				this.make_control(
					column,
					{ ...field, label: translate(field.label) },
					field.value,
					(value) => {
						this.employee_values[field.fieldname] = value;
						this.set_dirty(true);
					}
				)
			);
		});
	}

	// The record ID, first in Overview. It changes from the title, as on the Employee form.
	render_id_field(column) {
		const field = $(`<div></div>`).prependTo(column);
		this.make_control(
			field,
			{ fieldname: "name", fieldtype: "Data", label: __("ID") },
			this.name,
			() => {},
			true
		);
	}

	// As on the Employee form: the title is editable when the user may rename, and a click renames.
	setup_rename_title() {
		const title_area = this.workspace.page.$title_area;
		title_area.toggleClass("editable-title", this.view.can_rename);
		if (!this.view.can_rename) return;
		title_area
			.find(".title-text")
			.on("click.ews", () => this.workspace.leave_record(() => this.ask_new_id()));
	}

	ask_new_id() {
		const dialog = new frappe.ui.Dialog({
			title: __("Rename"),
			fields: [
				{
					fieldname: "new_id",
					fieldtype: "Data",
					label: __("New Name"),
					reqd: 1,
					default: this.name,
					description: __("Every record that links to this employee gets the new ID."),
				},
			],
			primary_action_label: __("Rename"),
			primary_action: ({ new_id }) => {
				dialog.hide();
				if (new_id.trim() !== this.name) this.change_id(new_id.trim());
			},
		});
		dialog.show();
	}

	// The call the Employee form's Rename makes, without merge and run at once, so the new ID opens next.
	// Frappe shows its own "Document renamed" message.
	change_id(new_id) {
		const old_id = this.name;
		frappe
			.call({
				method: "frappe.model.rename_doc.update_document_title",
				args: { doctype: "Employee", docname: old_id, name: new_id, merge: 0, enqueue: 0 },
				freeze: true,
				freeze_message: __("Updating related records..."),
			})
			.then(({ message: name }) => {
				const order = this.workspace.order;
				if (order.includes(old_id)) order[order.indexOf(old_id)] = name;
				this.workspace.open_employee(name);
			});
	}

	add_section(container, key, title) {
		const { esc } = sabaa.employee_workspace;
		const section = container.is("section")
			? container
			: $(`<section class="ews-section"></section>`).appendTo(container);
		section.attr("id", `ews-sec-${key}`).html(`
			<button class="ews-section-head" data-section="${key}" aria-expanded="${!this.collapsed[key]}">
				<span>${esc(title)}</span>${frappe.utils.icon("down", "sm")}</button>
			<div class="ews-section-body ${this.collapsed[key] ? "hidden" : ""}"></div>`);
		return section.find(".ews-section-body");
	}

	make_control(parent, field, value, on_change, read_only = false) {
		const control = frappe.ui.form.make_control({
			parent: $(`<div class="ews-field"></div>`).appendTo(parent),
			df: {
				...field,
				read_only: read_only || !this.view.can_write ? 1 : 0,
				change: () => {
					const new_value = control.get_value();
					if ((new_value || "") !== (control.ews_value || "")) on_change(new_value);
				},
			},
			render_input: true,
		});
		control.ews_value = value;
		// set_input does not fire change, so loading values does not mark the form dirty.
		control.set_input(value);
		control.refresh();
		return control;
	}

	render_papers(container) {
		const { esc, pill, date } = sabaa.employee_workspace;
		const body = this.add_section(container, "docs", __("Official Documents"));
		body.html(`<div class="ews-table-box"><table class="table ews-table">
			<thead><tr><th>${__("Document")}</th><th>${__("Number")}</th><th>${__("Issue Date")}</th>
				<th>${__("Expiry Date")}</th><th>${__("Status")}</th><th></th></tr></thead>
			<tbody>${this.view.papers
				.map(
					(p) => `<tr><td>${esc(__(p.paper))}</td><td>${esc(p.copy.reference_no)}</td>
					<td>${esc(date(p.copy.issue_date))}</td><td>${esc(date(p.copy.expiry_date))}</td>
					<td>${pill(p.status)}</td>
					<td><button class="btn btn-link btn-xs ews-open-paper" data-paper="${esc(p.paper)}">
						${__("Renew or edit")}</button></td></tr>`
				)
				.join("")}</tbody></table></div>
			<p class="text-muted small">${__(
				"HR gets a reminder 60 days and 30 days before each expiry date."
			)}</p>`);
	}

	render_vehicle(container) {
		const body = this.add_section(container, "vehicle", __("Vehicle"));
		const vehicle = this.view.vehicle;
		if (!vehicle) {
			body.html(`<p class="text-muted">${__("No vehicle is linked to this employee.")}</p>`);
			return;
		}

		body.html(
			`<p class="text-muted small">${__("Saving here updates vehicle {0}.", [
				sabaa.employee_workspace.esc(vehicle.license_plate),
			])}</p><div class="ews-cols"></div>`
		);
		const fields = [
			[{ fieldname: "license_plate", label: __("License Plate"), fieldtype: "Data" }, true],
			[
				{
					fieldname: "make",
					label: __("Make", null, "Employee Workspace"),
					fieldtype: "Data",
				},
				true,
			],
			[{ fieldname: "model", label: __("Model"), fieldtype: "Data" }, true],
			[{ fieldname: "custom_vehicle_owner", label: __("Vehicle Owner"), fieldtype: "Data" }],
			[
				{
					fieldname: "fuel_type",
					label: __("Fuel Type"),
					fieldtype: "Select",
					reqd: 1,
					options: ["", ...vehicle.fuel_types].join("\n"),
				},
			],
			[{ fieldname: "custom_istimara_no", label: __("Istimara No."), fieldtype: "Data" }],
			[
				{
					fieldname: "custom_istimara_expiry",
					label: __("Istimara Expiry"),
					fieldtype: "Date",
				},
			],
		];
		const columns = body.find(".ews-cols");
		fields.forEach(([df, read_only], i) => {
			const column =
				i % 3 === 0
					? $(`<div class="ews-col"></div>`).appendTo(columns)
					: columns.children().last();
			this.make_control(
				column,
				df,
				vehicle[df.fieldname],
				(value) => {
					this.vehicle_values[df.fieldname] = value;
					this.set_dirty(true);
				},
				read_only || !vehicle.can_write
			);
		});
		columns.append(`<div class="ews-col"><span class="control-label">${__(
			"Istimara Status"
		)}</span>
			<div>${sabaa.employee_workspace.pill(vehicle.istimara_status)}</div></div>`);
	}

	render_leave(container) {
		const { esc, date } = sabaa.employee_workspace;
		const body = this.add_section(container, "leave", __("Leave", null, "Employee Workspace"));
		const { balances, history } = this.view.leave;
		const table = (head, rows) => `<div class="ews-table-box"><table class="table ews-table">
			<thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
			<tbody>${
				rows.length
					? rows.join("")
					: `<tr><td colspan="${head.length}" class="text-muted">${__("None")}</td></tr>`
			}</tbody>
			</table></div>`;
		body.html(`<div class="ews-cols">
			<div class="ews-col"><h5>${__("Leave Balance")}</h5>${table(
			[__("Leave Type"), __("Allocated"), __("Taken"), __("Balance")],
			balances.map(
				(b) => `<tr><td>${esc(b.leave_type)}</td><td>${esc(b.total_leaves)}</td>
					<td>${esc(b.leaves_taken)}</td><td>${esc(b.remaining_leaves)}</td></tr>`
			)
		)}</div>
			<div class="ews-col"><div class="ews-leave-head"><h5>${__("Leave History")}</h5>
				${this.print_leave_menu()}</div>${table(
			[__("Leave Type"), __("From Date"), __("To Date"), __("Days")],
			history.map(
				(l) => `<tr><td>${esc(l.leave_type)}</td><td>${esc(date(l.from_date))}</td>
					<td>${esc(date(l.to_date))}</td><td>${esc(l.total_leave_days)}</td></tr>`
			)
		)}</div></div>`);
	}

	// HR picks the print's language before printing (Afnan, 2026-12-13). Each language is named in
	// its own script, so it reads the same whatever the user's language is.
	print_leave_menu() {
		const languages = sabaa.employee_workspace.PRINT_LANGUAGES.map(
			([code, label]) => `<button class="dropdown-item ews-print-leave" data-lang="${code}"
				lang="${code}" dir="auto">${label}</button>`
		).join("");
		return `<div class="dropdown">
			<button class="btn btn-default btn-xs" data-toggle="dropdown" aria-haspopup="true"
				aria-expanded="false">${__("Print Leave History")} ${frappe.utils.icon("select", "xs")}</button>
			<div class="dropdown-menu dropdown-menu-right">${languages}</div>
		</div>`;
	}

	print_leave_history(language) {
		const params = new URLSearchParams({
			doctype: "Employee",
			name: this.name,
			format: "Employee Leave History",
			no_letterhead: 1,
			_lang: language,
		});
		window.open("/printview?" + params.toString(), "_blank", "noopener");
	}

	bind() {
		const page = this.workspace.page;
		page.main.on("click.ews", ".ews-section-head", (e) => {
			const key = e.currentTarget.dataset.section;
			this.collapsed[key] = !this.collapsed[key];
			$(e.currentTarget)
				.attr("aria-expanded", !this.collapsed[key])
				.next()
				.toggleClass("hidden", this.collapsed[key]);
		});
		page.main.on("click.ews", ".ews-print-leave", (e) =>
			this.print_leave_history(e.currentTarget.dataset.lang)
		);
		page.main.on("click.ews", ".ews-open-paper", (e) =>
			this.renewal.select(e.currentTarget.dataset.paper, true)
		);
		page.sidebar.on("click.ews", ".ews-photo-change", () => this.upload_photo());
		page.sidebar.on("click.ews", ".ews-photo-remove", () => this.remove_photo());
		// Buttons, not "#" links: the Frappe router reads every "#..." href as a route.
		page.sidebar.on("click.ews", "button[data-section]", (e) => {
			const key = e.currentTarget.dataset.section;
			this.collapsed[key] = false;
			page.main.find(`#ews-sec-${key} .ews-section-body`).removeClass("hidden");
			document
				.getElementById(`ews-sec-${key}`)
				?.scrollIntoView({ behavior: "smooth", block: "start" });
		});
	}

	set_dirty(is_dirty) {
		this.is_dirty = is_dirty;
		const page = this.workspace.page;
		if (is_dirty) {
			page.set_indicator(__("Not Saved"), "orange");
		} else {
			page.set_indicator(
				__(this.status_value() || ""),
				this.status_value() === "Active" ? "green" : "gray"
			);
		}
		page.btn_primary.prop("disabled", !is_dirty);
	}

	status_value() {
		return this.view.sections[0].columns.flat().find((f) => f.fieldname === "status")?.value;
	}

	async save() {
		const call = (method, args) =>
			frappe.call({ method: sabaa.employee_workspace.API + method, args, freeze: true });
		try {
			if (Object.keys(this.vehicle_values).length) {
				await call("update_vehicle", {
					vehicle: this.view.vehicle.license_plate,
					values: this.vehicle_values,
				});
			}
			let view = null;
			if (Object.keys(this.employee_values).length) {
				const args = {
					name: this.name,
					values: this.employee_values,
					modified: this.view.modified,
				};
				view = (await call("save_employee", args)).message;
			}
			frappe.show_alert({ message: __("Saved"), indicator: "green" });
			this.workspace.reset_page();
			view ? this.render(view) : this.show(this.name);
		} catch (error) {
			if (error?.responseJSON?.exc_type === "TimestampMismatchError") this.reload();
		}
	}
};
