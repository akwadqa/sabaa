// The panel beside the table: one document, its actions and its history.
frappe.provide("sabaa.company_documents");

sabaa.company_documents.Panel = class Panel {
	constructor(view, $parent) {
		this.view = view;
		this.$panel = $(`<aside class="cd-panel" aria-live="polite" hidden></aside>`).appendTo(
			$parent
		);
		this.$panel.on("click", "[data-action]", (event) =>
			this.run($(event.currentTarget).data())
		);
	}

	get is_open() {
		return !this.$panel.prop("hidden");
	}

	async open(name) {
		this.name = name;
		this.$panel
			.prop("hidden", false)
			.html(`<div class="text-muted">${__("Loading...")}</div>`);
		this.document = await sabaa.company_documents.call("get_document", { name });
		if (this.name === name) this.render();
	}

	close() {
		this.name = null;
		this.$panel.prop("hidden", true).empty();
		this.view.on_panel_closed();
	}

	run({ action, name }) {
		const { show_document_dialog, show_renew_dialog, confirm_cancel } =
			sabaa.company_documents;
		const reload = (new_name) => this.view.refresh(new_name || this.name);
		if (action === "close") this.close();
		if (action === "open-copy") this.view.open_document(name);
		if (action === "edit") show_document_dialog(this.document, reload);
		if (action === "renew") show_renew_dialog(this.document, reload);
		if (action === "cancel") confirm_cancel(this.document, reload);
	}

	render() {
		const { esc, pill, document_name } = sabaa.company_documents;
		const document = this.document;
		this.$panel.html(`
			<div class="cd-panel-head">
				<span class="text-muted">${esc(document.company)}</span>
				<button class="btn btn-default btn-sm icon-btn" data-action="close"
					aria-label="${esc(__("Close"))}">${frappe.utils.icon("close", "sm")}</button>
			</div>
			<div class="cd-panel-title">
				<h2>${esc(document_name(document))}</h2>${pill(document)}
			</div>
			${this.details_html()}
			${this.actions_html()}
			<div class="cd-history">
				<h3>${esc(__("History"))}</h3>
				${this.copies_html()}
				${this.edits_html()}
			</div>`);
	}

	details_html() {
		const { esc, date, file_link } = sabaa.company_documents;
		const d = this.document;
		const rows = [
			[__("Document Type"), esc(__(d.document_type))],
			[__("Expiry Date"), esc(date(d.expiry_date))],
			[__("Issue Date"), esc(date(d.issue_date))],
			[__("Reference Number"), esc(d.reference_no)],
			[__("Issuing Authority"), esc(d.issuing_authority)],
			[__("Attachment"), file_link(d.attachment)],
		].filter(([, value]) => value);
		const description = d.description
			? `<p class="cd-description" dir="auto">${esc(d.description)}</p>`
			: "";
		return `<dl class="cd-details">${rows
			.map(([label, value]) => `<dt>${esc(label)}</dt><dd>${value}</dd>`)
			.join("")}</dl>${description}`;
	}

	actions_html() {
		const { esc } = sabaa.company_documents;
		if (!this.document.can_write || this.document.status !== "Current") return "";
		return `<div class="cd-actions">
			<button class="btn btn-primary btn-sm" data-action="renew">${esc(__("Renew"))}</button>
			<button class="btn btn-default btn-sm" data-action="edit">${esc(__("Edit"))}</button>
			<button class="btn btn-default btn-sm" data-action="cancel">${esc(__("Cancel Document"))}</button>
		</div>`;
	}

	copies_html() {
		const { esc, date } = sabaa.company_documents;
		return this.document.copies
			.map((copy) => {
				const is_this = copy.name === this.document.name;
				const title = is_this
					? esc(__("This copy"))
					: `<button class="btn btn-link btn-xs" data-action="open-copy" data-name="${esc(
							copy.name
					  )}">${esc(copy.name)}</button>`;
				return `<div class="cd-history-item">
					<span class="cd-dot ${is_this ? "cd-dot-current" : ""}" aria-hidden="true"></span>
					<div><div>${title} · ${esc(copy.status_label)} · ${esc(
					__("expires {0}", [date(copy.expiry_date)])
				)}</div>
					<div class="text-muted">${esc(
						__("Added by {0} on {1}", [copy.created_by, date(copy.creation)])
					)}</div></div>
				</div>`;
			})
			.join("");
	}

	edits_html() {
		const { esc, date } = sabaa.company_documents;
		return this.document.edits
			.map((edit) => {
				const changes = edit.changes
					.map((change) =>
						esc(
							__("{0}: {1} → {2}", [
								change.label,
								change.old || "-",
								change.new || "-",
							])
						)
					)
					.join("<br>");
				return `<div class="cd-history-item">
					<span class="cd-dot" aria-hidden="true"></span>
					<div><div dir="auto">${changes}</div>
					<div class="text-muted">${esc(__("Edited by {0} on {1}", [edit.by, date(edit.on)]))}</div></div>
				</div>`;
			})
			.join("");
	}
};
