// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

frappe.ui.form.on("Company Legal Document", {
	refresh(frm) {
		if (frm.is_new()) return;

		set_status_indicator(frm);

		if (frm.doc.status !== "Current") return;

		frm.add_custom_button(__("Renew"), () => show_renew_dialog(frm));
		frm.add_custom_button(__("Cancel Document"), () => confirm_cancel_document(frm));
	},
});

function set_status_indicator(frm) {
	// The expiry status matters only while the document is Current; the server works it out.
	const expiry_status = frm.doc.__onload?.expiry_status;
	if (frm.doc.status === "Current" && expiry_status) {
		frm.page.set_indicator(__(expiry_status.label), expiry_status.color);
	} else {
		frm.page.set_indicator(__(frm.doc.status), "gray");
	}
}

function show_renew_dialog(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("Renew Document"),
		fields: [
			{ fieldname: "expiry_date", fieldtype: "Date", label: __("New Expiry Date"), reqd: 1 },
			{
				fieldname: "reference_no",
				fieldtype: "Data",
				label: __("Reference Number"),
				default: frm.doc.reference_no,
			},
			{ fieldname: "issue_date", fieldtype: "Date", label: __("Issue Date") },
			{ fieldname: "attachment", fieldtype: "Attach", label: __("Attachment") },
		],
		primary_action_label: __("Renew"),
		primary_action(values) {
			frm.call("renew", {
				expiry_date: values.expiry_date,
				reference_no: values.reference_no || "",
				issue_date: values.issue_date || null,
				attachment: values.attachment || null,
			}).then((r) => {
				dialog.hide();
				frappe.set_route("Form", frm.doctype, r.message);
			});
		},
	});
	dialog.show();
}

function confirm_cancel_document(frm) {
	frappe.confirm(__("Cancel this document? Its reminders stop, and the record is kept."), () =>
		frm.call("cancel_document").then(() => frm.reload_doc())
	);
}
