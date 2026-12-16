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

// The dialogs live with the Company Documents page, so the page and this form share them.
function with_dialogs(callback) {
	const base = "/assets/sabaa/js/company_documents/";
	frappe.require([base + "common.js", base + "dialogs.js"], callback);
}

function show_renew_dialog(frm) {
	with_dialogs(() =>
		sabaa.company_documents.show_renew_dialog(frm.doc, (new_name) =>
			frappe.set_route("Form", frm.doctype, new_name)
		)
	);
}

function confirm_cancel_document(frm) {
	with_dialogs(() => sabaa.company_documents.confirm_cancel(frm.doc, () => frm.reload_doc()));
}
