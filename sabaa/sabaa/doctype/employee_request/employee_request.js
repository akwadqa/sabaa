// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

// The approval flow is in approval_flow.py and employee_request.py: the server sends the actions the
// current user may take and the level the request waits for. HR sets the levels in Employee Workspace
// Settings, as for employee document renewals.

const REQUEST_FIELDS = ["request_type", "request_date", "name_of_employee", "request_details"];
const CASH_ADVANCE = "Cash Advance";
const PAYMENT_ROLES = ["Accounts Manager", "Accounts User"];

frappe.ui.form.on("Employee Request", {
	refresh(frm) {
		const onload = frm.doc.__onload || {};

		hide_submit_button(frm);
		lock_fields(frm);
		(onload.allowed_actions || []).forEach((action) => add_action_button(frm, action));
		show_waiting_level(frm, onload);
		show_rejection(frm);
		add_payment_entry_button(frm);
		fill_own_employee(frm);
	},

	request_type(frm) {
		set_last_cash_advance(frm);
	},

	name_of_employee(frm) {
		set_last_cash_advance(frm);
	},

	request_date(frm) {
		set_last_cash_advance(frm);
	},
});

// Submitting is the last level's Approve action, never the Submit button
// (Administrator would see it, as he has every permission).
function hide_submit_button(frm) {
	if (frm.toolbar && !frm.toolbar.employee_request_no_submit) {
		frm.toolbar.can_submit = () => false;
		frm.toolbar.employee_request_no_submit = true;
		frm.toolbar.set_primary_action(frm.is_dirty());
	}
}

function lock_fields(frm) {
	// The request itself is filled in Draft only.
	const is_locked = !frm.is_new() && frm.doc.status !== "Draft";
	REQUEST_FIELDS.forEach((field) => frm.set_df_property(field, "read_only", is_locked ? 1 : 0));
}

function show_waiting_level(frm, onload) {
	if (frm.doc.status === "Pending Approval" && onload.waiting_for) {
		frm.dashboard.set_headline(
			__("Waiting for {0}.", [frappe.utils.escape_html(onload.waiting_for)])
		);
	}
}

function show_rejection(frm) {
	if (frm.doc.rejection_reason && frm.doc.status === "Rejected") {
		frm.dashboard.set_headline_alert(
			`${__("Rejected")}: ${frappe.utils.escape_html(frm.doc.rejection_reason)}`,
			"red"
		);
	}
}

// An employee's own request: fill their employee record when it is still empty.
function fill_own_employee(frm) {
	if (!frm.is_new() || frm.doc.name_of_employee) return;

	frappe.db.get_value("Employee", { user_id: frappe.session.user }, "name").then((r) => {
		if (r.message && r.message.name) frm.set_value("name_of_employee", r.message.name);
	});
}

function add_action_button(frm, action) {
	const run = (args) => {
		const call = () =>
			frm.call("apply_action", { action, ...args }).then(() => frm.reload_doc());
		// Save typed changes first (a draft's details), so they go with the action.
		return frm.is_dirty() ? frm.save().then(call) : call();
	};

	if (action === "Approve") {
		frm.add_custom_button(
			__("Approve"),
			() => {
				frappe.prompt(
					{ fieldname: "comment", fieldtype: "Small Text", label: __("Comment") },
					(values) => run({ comment: values.comment }),
					__("Approve Request"),
					__("Approve")
				);
			},
			__("Actions")
		);
	} else if (action === "Reject") {
		frm.add_custom_button(
			__("Reject"),
			() => {
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					(values) => run({ reason: values.reason }),
					__("Reject Request"),
					__("Reject")
				);
			},
			__("Actions")
		);
	} else {
		// No return value: Frappe waits for a returned promise and expects it to have `finally`.
		frm.add_custom_button(
			__(action),
			() => {
				run();
			},
			__("Actions")
		);
	}
}

function add_payment_entry_button(frm) {
	const can_pay = PAYMENT_ROLES.some((role) => frappe.user.has_role(role));
	const is_payable =
		frm.doc.request_type === CASH_ADVANCE &&
		frm.doc.docstatus === 1 &&
		frm.doc.status === "Approved" &&
		!frm.doc.payment_entry;
	if (!can_pay || !is_payable) return;

	frm.add_custom_button(__("Payment Entry"), () => make_payment_entry(frm), __("Create"));
}

function make_payment_entry(frm) {
	frappe.db.get_value("Employee", frm.doc.name_of_employee, "company").then((r) => {
		frappe.model.with_doctype("Payment Entry", () => {
			const payment = frappe.model.get_new_doc("Payment Entry");
			payment.custom_employee_request = frm.doc.name;

			frappe.set_route("Form", "Payment Entry", payment.name).then(() => {
				const payment_form = frappe.views.formview["Payment Entry"].frm;
				// Set values through the loaded form so each field's change-handler runs in the order a
				// user would trigger them. Payment Entry's party_type handler wipes `party`, so
				// party_type must be set before party.
				payment_form
					.set_value("company", r.message.company)
					.then(() => payment_form.set_value("payment_type", "Pay"))
					.then(() => payment_form.set_value("party_type", "Employee"))
					.then(() => payment_form.set_value("party", frm.doc.name_of_employee))
					.then(() =>
						payment_form.set_value(
							"remarks",
							__("Cash Advance against {0}", [frm.doc.name])
						)
					);
			});
		});
	});
}

// Latest Cash Advance paid to the employee in the 3 months before the request date.
// The server recalculates it on save; this only shows it while filling the form.
function set_last_cash_advance(frm) {
	if (frm.doc.docstatus !== 0) return;

	if (frm.doc.request_type !== CASH_ADVANCE || !frm.doc.name_of_employee) {
		frm.set_value("last_cash_advance", 0);
		return;
	}

	frappe.call({
		method: "sabaa.sabaa.doctype.employee_request.cash_advance.get_last_cash_advance",
		type: "GET",
		args: {
			employee: frm.doc.name_of_employee,
			request_date: frm.doc.request_date,
			exclude_request: frm.is_new() ? null : frm.doc.name,
		},
		callback: (r) => frm.set_value("last_cash_advance", r.message || 0),
	});
}
