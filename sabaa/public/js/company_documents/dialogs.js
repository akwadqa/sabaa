// Add, Edit and Renew dialogs, shared by the Company Documents page and the DocType form.
frappe.provide("sabaa.company_documents");

// The fields the page may set; the server keeps the same list (api.EDITABLE_FIELDS).
sabaa.company_documents.EDITABLE_FIELDS = [
	"company",
	"document_type",
	"document_title",
	"expiry_date",
	"issue_date",
	"reference_no",
	"issuing_authority",
	"description",
	"attachment",
];

sabaa.company_documents.show_document_dialog = async (document, on_saved) => {
	const { DOCTYPE, EDITABLE_FIELDS, call } = sabaa.company_documents;
	await frappe.model.with_doctype(DOCTYPE);
	const meta = frappe.get_meta(DOCTYPE);
	// Labels, options and required flags come from the DocType, so they stay in one place.
	const fields = EDITABLE_FIELDS.map((fieldname) => {
		const df = meta.fields.find((field) => field.fieldname === fieldname);
		return { ...df, default: document ? document[fieldname] : df.default, read_only: 0 };
	});
	if (!document) {
		fields[0].default = frappe.defaults.get_user_default("Company");
	}

	const dialog = new frappe.ui.Dialog({
		title: document ? __("Edit Document") : __("Add Document"),
		fields,
		size: "large",
		primary_action_label: __("Save"),
		primary_action(values) {
			const args = { values, name: document ? document.name : null };
			call("save_document", args, "POST").then((name) => {
				dialog.hide();
				frappe.show_alert({ message: __("Saved"), indicator: "green" });
				on_saved(name);
			});
		},
	});
	dialog.show();
};

sabaa.company_documents.show_renew_dialog = (document, on_renewed) => {
	const dialog = new frappe.ui.Dialog({
		title: __("Renew Document"),
		fields: [
			{ fieldname: "expiry_date", fieldtype: "Date", label: __("New Expiry Date"), reqd: 1 },
			{
				fieldname: "reference_no",
				fieldtype: "Data",
				label: __("Reference Number"),
				default: document.reference_no,
			},
			{ fieldname: "issue_date", fieldtype: "Date", label: __("Issue Date") },
			{ fieldname: "attachment", fieldtype: "Attach", label: __("Attachment") },
		],
		primary_action_label: __("Renew"),
		primary_action(values) {
			const args = {
				name: document.name,
				expiry_date: values.expiry_date,
				reference_no: values.reference_no || "",
				issue_date: values.issue_date || null,
				attachment: values.attachment || null,
			};
			sabaa.company_documents.call("renew_document", args, "POST").then((new_name) => {
				dialog.hide();
				frappe.show_alert({ message: __("Renewed"), indicator: "green" });
				on_renewed(new_name);
			});
		},
	});
	dialog.show();
};

sabaa.company_documents.confirm_cancel = (document, on_cancelled) => {
	frappe.confirm(__("Cancel this document? Its reminders stop, and the record is kept."), () =>
		sabaa.company_documents
			.call("cancel_document", { name: document.name }, "POST")
			.then(() => on_cancelled(document.name))
	);
};
