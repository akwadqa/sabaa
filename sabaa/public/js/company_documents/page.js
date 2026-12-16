// The Company Documents page: counts, filters and the table grouped by company.
frappe.provide("sabaa.company_documents");

sabaa.company_documents.Page = class Page {
	constructor(page, wrapper) {
		this.page = page;
		this.filters = { status: "Current" };
		this.expiry_status = null;
		this.make_actions();
		this.$body = $(`<div class="cd-page">
			<div class="cd-main">
				<div class="cd-counts" role="group" aria-label="${__("Expiry status")}"></div>
				<div class="cd-filters"></div>
				<div class="cd-table"></div>
			</div>
		</div>`).appendTo(page.main);
		this.make_filters();
		this.panel = new sabaa.company_documents.Panel(this, this.$body);
		this.$body.on("click", "[data-expiry]", (e) =>
			this.toggle_expiry($(e.currentTarget).data("expiry"))
		);
		this.$body.on("click", "[data-open]", (e) =>
			this.open_document($(e.currentTarget).data("open"))
		);
		this.$body.on("click", "[data-renew]", (e) =>
			this.renew($(e.currentTarget).data("renew"))
		);
		// A click anywhere on a row opens it; its buttons keep their own action.
		this.$body.on("click", ".cd-row[data-name]", (e) => {
			if (!$(e.target).closest("button, a").length)
				this.open_document($(e.currentTarget).data("name"));
		});
	}

	make_actions() {
		const { REPORT, show_document_dialog } = sabaa.company_documents;
		this.page.set_secondary_action(__("Open Report"), () =>
			frappe.set_route("query-report", REPORT)
		);
		this.page.set_primary_action(
			__("Add Document"),
			() => show_document_dialog(null, (name) => this.refresh(name)),
			"add"
		);
	}

	make_filters() {
		const $filters = this.$body.find(".cd-filters");
		const add = (df) => {
			const control = frappe.ui.form.make_control({
				df: { ...df, change: () => this.set_filter(df.fieldname, control.get_value()) },
				parent: $(`<div class="cd-filter cd-filter-${df.fieldname}"></div>`).appendTo(
					$filters
				),
				render_input: true,
			});
			control.set_value(this.filters[df.fieldname] || "");
		};
		const select_options = (values, all_label) =>
			values.map((value) => ({ value, label: value ? __(value) : all_label }));

		add({
			fieldname: "search",
			fieldtype: "Data",
			placeholder: __("Search documents"),
		});
		add({
			fieldname: "company",
			fieldtype: "Link",
			options: "Company",
			placeholder: __("Company"),
		});
		add({
			fieldname: "document_type",
			fieldtype: "Select",
			options: select_options(
				[
					"",
					"Establishment Card",
					"Commercial Registration",
					"Commercial License",
					"Insurance",
					"Other",
				],
				__("All types")
			),
		});
		add({
			fieldname: "status",
			fieldtype: "Select",
			options: select_options(["Current", "Renewed", "Cancelled", ""], __("All statuses")),
		});
	}

	show() {
		const name = frappe.utils.get_query_params().document;
		this.refresh(name);
	}

	set_filter(fieldname, value) {
		if ((this.filters[fieldname] || "") === (value || "")) return;
		this.filters[fieldname] = value;
		clearTimeout(this.timer);
		this.timer = setTimeout(() => this.refresh(), fieldname === "search" ? 300 : 0);
	}

	async refresh(open_name) {
		const data = await sabaa.company_documents.call("get_documents", this.filters);
		this.documents = data.documents;
		this.counts = data.counts;
		this.page.btn_primary.toggle(Boolean(data.can_create));
		this.render();
		if (open_name) this.open_document(open_name);
		else if (this.panel.is_open) this.panel.open(this.panel.name);
	}

	toggle_expiry(status) {
		this.expiry_status = this.expiry_status === status ? null : status;
		this.render();
	}

	open_document(name) {
		window.history.replaceState(null, "", `?document=${encodeURIComponent(name)}`);
		this.$body.find(".cd-row").removeClass("cd-row-open");
		this.$body.find(`.cd-row[data-name="${CSS.escape(name)}"]`).addClass("cd-row-open");
		this.panel.open(name);
	}

	on_panel_closed() {
		window.history.replaceState(null, "", window.location.pathname);
		this.$body.find(".cd-row").removeClass("cd-row-open");
	}

	renew(name) {
		const document = this.documents.find((d) => d.name === name);
		sabaa.company_documents.show_renew_dialog(document, (new_name) => this.refresh(new_name));
	}

	render() {
		this.$body.find(".cd-counts").html(this.counts_html());
		this.$body.find(".cd-table").html(this.table_html());
	}

	counts_html() {
		const { esc } = sabaa.company_documents;
		return this.counts
			.map(
				(count) => `<button class="cd-count ${
					count.status === this.expiry_status ? "cd-count-active" : ""
				}"
					data-expiry="${esc(count.status)}" aria-pressed="${count.status === this.expiry_status}">
					<span>${esc(count.label)}</span>
					<span class="cd-count-value cd-count-${esc(count.color)}">${esc(count.count)}</span>
				</button>`
			)
			.join("");
	}

	get visible_documents() {
		if (!this.expiry_status) return this.documents;
		return this.documents.filter((d) => d.expiry_status === this.expiry_status);
	}

	table_html() {
		const documents = this.visible_documents;
		if (!documents.length) {
			return `<div class="cd-empty text-muted">${__(
				"No documents match these filters."
			)}</div>`;
		}
		const groups = {};
		documents.forEach((d) => (groups[d.company] = groups[d.company] || []).push(d));
		return Object.entries(groups)
			.map(([company, rows]) => this.group_html(company, rows))
			.join("");
	}

	group_html(company, rows) {
		const { esc } = sabaa.company_documents;
		return `<section class="cd-group">
			<h3 class="cd-group-title">${esc(company)} <span class="text-muted">· ${rows.length}</span></h3>
			<div class="cd-row cd-row-head" aria-hidden="true">
				<span>${__("Document")}</span><span>${__("Document Type")}</span>
				<span>${__("Reference")}</span><span>${__("Expiry Date")}</span><span></span>
			</div>
			${rows.map((row) => this.row_html(row)).join("")}
		</section>`;
	}

	row_html(row) {
		const { esc, date, pill, document_name } = sabaa.company_documents;
		const renew =
			row.status === "Current"
				? `<button class="btn btn-default btn-xs" data-renew="${esc(row.name)}">${__(
						"Renew"
				  )}</button>`
				: "";
		return `<div class="cd-row ${
			row.name === this.panel.name ? "cd-row-open" : ""
		}" data-name="${esc(row.name)}">
			<button class="cd-row-open-btn" data-open="${esc(row.name)}" dir="auto">${esc(
			document_name(row)
		)}</button>
			<span class="cd-cell-muted cd-type ${row.document_title ? "" : "cd-type-repeated"}">${esc(
			__(row.document_type)
		)}</span>
			<span class="cd-cell-muted cd-reference"><bdi dir="ltr">${esc(row.reference_no)}</bdi></span>
			<span class="cd-expiry"><bdi dir="ltr">${esc(date(row.expiry_date))}</bdi> ${pill(row)}</span>
			<span class="cd-row-actions">${renew}</span>
		</div>`;
	}
};
