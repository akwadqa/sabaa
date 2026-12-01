// Copyright (c) 2026, Akwad Programming and contributors
// For license information, please see license.txt

frappe.ui.form.on("Employee Reference", {
	refresh(frm) {
		if (frm.is_new()) return;

		if (frm.doc.is_current) {
			frm.add_custom_button(__("Renew"), () => {
				frm.call("make_renewal").then((r) => {
					if (r.message) {
						frappe.set_route("Form", "Employee Reference", r.message);
					}
				});
			});
		}

		if (frm.doc.status === "Draft") {
			frm.add_custom_button(__("Submit for Approval"), () =>
				frm.call("submit_for_approval").then(() => frm.reload_doc())
			);
		}

		if (frm.doc.status === "Pending Approval") {
			frm.dashboard.set_headline(
				__("Waiting for {0}.", [
					frappe.utils.escape_html(frm.doc.__onload?.waiting_for || ""),
				])
			);
		}

		if (frm.doc.status === "Pending Approval" && frm.doc.__onload?.can_approve) {
			frm.add_custom_button(__("Approve"), () =>
				frm.call("approve").then(() => frm.reload_doc())
			);
			frm.add_custom_button(__("Reject"), () => {
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					({ reason }) => frm.call("reject", { reason }).then(() => frm.reload_doc()),
					__("Reject Renewal"),
					__("Reject")
				);
			});
		}
	},
});
