// Document Renewal: current copy, new copy for approval, and the history of one paper.
frappe.provide("sabaa.employee_workspace");

sabaa.employee_workspace.RenewalPanel = class RenewalPanel {
	static COPY_FIELDS = [
		{ fieldname: "reference_no", label: __("Reference Number"), fieldtype: "Data" },
		{ fieldname: "issue_date", label: __("Issue Date"), fieldtype: "Date" },
		{ fieldname: "expiry_date", label: __("Expiry Date"), fieldtype: "Date", reqd: 1 },
		{ fieldname: "receiving_date", label: __("Receiving Date"), fieldtype: "Date" },
		{ fieldname: "place_of_issue", label: __("Place of Issue"), fieldtype: "Data" },
	];

	constructor(record, container) {
		this.record = record;
		this.view = record.view;
		this.body = record.add_section(container, "renewal", __("Document Renewal"));
		const flagged = this.view.papers.find((p) =>
			sabaa.employee_workspace.RecordView.NEEDS_ACTION.includes(p.status.key)
		);
		this.select((flagged || this.view.papers[0]).paper);
	}

	select(paper, scroll = false) {
		this.paper = paper;
		this.row = this.view.papers.find((p) => p.paper === paper);
		this.renewing = false;
		this.editing = null;
		this.render();
		this.load_history();
		if (scroll)
			document
				.getElementById("ews-sec-renewal")
				?.scrollIntoView({ behavior: "smooth", block: "start" });
	}

	render(note = "") {
		const { esc, pill } = sabaa.employee_workspace;
		const can_renew = this.view.can_write && !this.row.pending && !this.renewing;
		const options = this.view.papers
			.map(
				(p) =>
					`<option value="${esc(p.paper)}" ${
						p.paper === this.paper ? "selected" : ""
					}>${esc(__(p.paper))}</option>`
			)
			.join("");
		this.body.html(`
			<div class="ews-renewal-bar">
				<label class="control-label" for="ews-paper">${__("Document")}</label>
				<select id="ews-paper" class="form-control ews-paper">${options}</select>
				${pill(this.row.status)}
				<button class="btn btn-default btn-sm ews-print" ${this.print_name ? "" : "disabled"}>
					${__("Print Renewal Form")}</button>
				<button class="btn btn-primary btn-sm ews-renew" ${can_renew ? "" : "disabled"}>
					${this.row.copy.name ? __("Renew") : __("Add Copy")}</button>
			</div>
			${note ? `<p class="ews-note" role="status">${esc(note)}</p>` : ""}
			<div class="ews-copies">
				<div class="ews-copy ews-current"><h5>${__("Current Copy")}</h5></div>
				${
					this.renewing
						? `<div class="ews-copy ews-new"><h5>${__("New Copy")}
					<span class="indicator-pill gray">${__("Draft")}</span></h5></div>`
						: ""
				}
			</div>
			<h5>${__("History")}</h5>
			<p class="text-muted small">${__(
				"A new copy becomes current after an HR Manager approves it."
			)}</p>
			<div class="ews-table-box ews-history"></div>`);
		this.render_current();
		if (this.renewing) this.render_new_copy();
		this.bind();
	}

	render_current() {
		const box = this.body.find(".ews-current");
		const copy = this.row.copy;
		if (!copy.name) {
			box.append(
				`<p class="text-muted">${__(
					"No copy is recorded for this document yet. Use Add Copy to record the first one."
				)}</p>`
			);
			return;
		}

		const values = {};
		const grid = $(`<div class="ews-copy-grid"></div>`).appendTo(box);
		RenewalPanel.COPY_FIELDS.forEach((df) =>
			this.record.make_control(grid, df, copy[df.fieldname], (value) => {
				values[df.fieldname] = value;
				box.find(".ews-update-current").prop("disabled", false);
			})
		);
		this.attachment_link(box, copy.attachment);
		if (this.view.can_write) {
			$(
				`<button class="btn btn-default btn-xs ews-update-current" disabled>${__(
					"Update Current Copy"
				)}</button>`
			)
				.appendTo(box)
				.on("click", () =>
					this.correct(
						copy.name,
						values,
						__("{0} current copy updated.", [__(this.paper)])
					)
				);
		}
	}

	render_new_copy() {
		const box = this.body.find(".ews-new");
		const copy = this.row.copy;
		const values = { place_of_issue: copy.place_of_issue || "" };
		const grid = $(`<div class="ews-copy-grid"></div>`).appendTo(box);
		this.record.make_control(
			grid,
			{ fieldname: "old_no", label: __("Old Document No"), fieldtype: "Data" },
			copy.reference_no || __("None"),
			() => {},
			true
		);
		RenewalPanel.COPY_FIELDS.forEach((df) =>
			this.record.make_control(
				grid,
				df,
				values[df.fieldname],
				(value) => (values[df.fieldname] = value)
			)
		);
		this.record.make_control(
			grid,
			{ fieldname: "attachment", label: __("New Attachment"), fieldtype: "Attach" },
			"",
			(value) => (values.attachment = value)
		);
		box.append(
			`<p class="text-muted small">${__(
				"The current copy stays valid until the new one is approved."
			)}</p>`
		);
		$(`<div class="ews-actions">
			<button class="btn btn-primary btn-xs ews-submit">${__("Submit for Approval")}</button>
			<button class="btn btn-default btn-xs ews-cancel">${__("Cancel")}</button></div>`).appendTo(box);
		box.find(".ews-submit").on("click", () => this.submit(values));
		box.find(".ews-cancel").on("click", () => {
			this.renewing = false;
			this.render();
			this.render_history();
		});
	}

	// The pending new copy is the one the employee signs for. Without one, print the current copy.
	get print_name() {
		return this.row.pending || this.row.copy.name;
	}

	print_form() {
		const params = new URLSearchParams({
			doctype: "Employee Reference",
			name: this.print_name,
			format: "Document Renewal Form",
			// HR's form is an English letter. Desk prints it in English too (default_print_language).
			_lang: "en",
		});
		// The letter head chosen in Employee Workspace Settings. Without one, the site's default prints.
		const letter_head = this.record.view.renewal_letter_head;
		if (letter_head) params.set("letterhead", letter_head);
		window.open("/printview?" + params.toString(), "_blank", "noopener");
	}

	bind() {
		this.body.find(".ews-paper").on("change", (e) => this.select(e.target.value));
		this.body.find(".ews-print").on("click", () => this.print_form());
		this.body.find(".ews-renew").on("click", () => {
			this.renewing = true;
			this.render();
			this.render_history();
		});
	}

	load_history() {
		sabaa.employee_workspace
			.call("get_paper_history", { employee: this.view.name, paper: this.paper })
			.then((r) => {
				this.history = r.message;
				this.render_history();
			});
	}

	render_history() {
		const { esc, date, file_link } = sabaa.employee_workspace;
		const box = this.body.find(".ews-history");
		if (!this.history) return;
		if (!this.history.length) {
			box.html(`<p class="text-muted">${__("No copies yet.")}</p>`);
			return;
		}

		const colors = {
			Approved: "green",
			"Pending Approval": "blue",
			Rejected: "red",
			Draft: "gray",
		};
		box.html(`<table class="table ews-table">
			<thead><tr><th>${__("Number")}</th><th>${__("Issue Date")}</th><th>${__("Expiry Date")}</th>
				<th>${__("Place of Issue")}</th><th>${__("Attachment")}</th><th>${__("Status")}</th>
				<th>${__("Approval")}</th><th></th></tr></thead>
			<tbody>${this.history
				.map((h, i) => {
					const superseded = h.status === "Approved" && !h.is_current;
					const state = h.is_current
						? __("Current")
						: superseded
						? __("Superseded")
						: __(h.status);
					return `<tr><td>${esc(h.reference_no)}</td><td>${esc(date(h.issue_date))}</td>
						<td>${esc(date(h.expiry_date))}</td><td>${esc(h.place_of_issue)}</td>
						<td>${file_link(h.attachment, __("Open", null, "Employee Workspace"))}</td>
						<td><span class="indicator-pill ${
							h.is_current
								? "green"
								: superseded
								? "gray"
								: colors[h.status] || "gray"
						}">${esc(state)}</span></td>
						<td class="small">${esc(this.approval_text(h))}</td>
						<td class="ews-row-actions">${this.row_actions(h, i)}</td></tr>
						${
							this.editing === i
								? `<tr><td colspan="8" class="ews-edit-row" data-index="${i}"></td></tr>`
								: ""
						}`;
				})
				.join("")}</tbody></table>`);
		box.find(".ews-approve").on("click", (e) => this.approve(e.currentTarget.dataset.name));
		box.find(".ews-reject").on("click", (e) => this.reject(e.currentTarget.dataset.name));
		box.find(".ews-correct").on("click", (e) => {
			this.editing = Number(e.currentTarget.dataset.index);
			this.render_history();
		});
		if (this.editing !== null) this.render_edit_row(box.find(".ews-edit-row"));
	}

	row_actions(h, i) {
		const { esc } = sabaa.employee_workspace;
		let html = "";
		if (h.status === "Pending Approval" && h.can_approve) {
			html += `<button class="btn btn-primary btn-xs ews-approve" data-name="${esc(
				h.name
			)}">${__("Approve")}</button>
				<button class="btn btn-default btn-xs ews-reject" data-name="${esc(h.name)}">${__(
				"Reject"
			)}</button>`;
		}
		if (this.view.can_write) {
			html += `<button class="btn btn-default btn-xs ews-correct" data-index="${i}">${__(
				"Correct",
				null,
				"Employee Workspace"
			)}</button>`;
		}
		return html;
	}

	approval_text(h) {
		if (h.status === "Approved" && h.approved_by) {
			return __("Approved by {0}, {1}", [
				frappe.user.full_name(h.approved_by),
				sabaa.employee_workspace.date((h.approved_on || "").slice(0, 10)),
			]);
		}
		if (h.status === "Rejected") return __("Rejected: {0}", [h.rejection_reason || ""]);
		if (h.status === "Pending Approval") return __("Waiting for {0}", [h.waiting_for || ""]);
		return "";
	}

	render_edit_row(cell) {
		const h = this.history[this.editing];
		const values = {};
		const grid = $(`<div class="ews-copy-grid"></div>`).appendTo(cell);
		RenewalPanel.COPY_FIELDS.forEach((df) =>
			this.record.make_control(
				grid,
				df,
				h[df.fieldname],
				(value) => (values[df.fieldname] = value)
			)
		);
		$(`<div class="ews-actions">
			<button class="btn btn-primary btn-xs ews-save-row">${__("Save Row")}</button>
			<button class="btn btn-default btn-xs ews-cancel-row">${__("Cancel")}</button></div>`).appendTo(
			cell
		);
		cell.find(".ews-save-row").on("click", () =>
			this.correct(
				h.name,
				values,
				h.status === "Pending Approval"
					? __("Row corrected. The renewal goes back to the first approval level.")
					: __("Row corrected.")
			)
		);
		cell.find(".ews-cancel-row").on("click", () => {
			this.editing = null;
			this.render_history();
		});
	}

	attachment_link(box, url) {
		const { file_link } = sabaa.employee_workspace;
		box.append(`<div class="ews-field"><span class="control-label">${__("Attachment")}</span>
			<div>${file_link(url, (url || "").split("/").pop()) || "-"}</div></div>`);
	}

	submit(values) {
		if (!values.expiry_date) {
			frappe.msgprint(__("Enter the expiry date of the new copy."));
			return;
		}
		this.act(
			"submit_renewal",
			{ employee: this.view.name, paper: this.paper, values },
			__("{0} renewal submitted for approval. The current copy stays valid until then.", [
				__(this.paper),
			])
		);
	}

	correct(reference, values, note) {
		if (!Object.keys(values).length) return;
		this.act("correct_copy", { reference, values }, note);
	}

	approve(reference) {
		this.act("approve_renewal", { reference }, (waiting_for) =>
			waiting_for
				? __("{0} renewal approved. It now waits for {1}.", [__(this.paper), waiting_for])
				: __("{0} renewal approved. The new expiry date is now on the employee.", [
						__(this.paper),
				  ])
		);
	}

	reject(reference) {
		frappe.prompt(
			{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
			({ reason }) =>
				this.act(
					"reject_renewal",
					{ reference, reason },
					__("{0} renewal rejected. The current copy is unchanged.", [__(this.paper)])
				),
			__("Reject Renewal"),
			__("Reject")
		);
	}

	// Run an action, then reload the employee so the table, the list badge and this panel agree.
	act(method, args, note) {
		this.record.workspace.leave_record(() => this.run(method, args, note));
	}

	run(method, args, note) {
		frappe
			.call({ method: sabaa.employee_workspace.API + method, args, freeze: true })
			.then((response) => {
				const paper = this.paper;
				const text = typeof note === "function" ? note(response.message) : note;
				sabaa.employee_workspace
					.call("get_employee", { name: this.view.name })
					.then((r) => {
						this.record.workspace.reset_page();
						this.record.render(r.message);
						this.record.renewal.select(paper);
						this.record.renewal.render(text);
						frappe.show_alert({ message: text, indicator: "green" });
					});
			});
	}
};
