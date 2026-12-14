// Shared helpers of the Company Documents page.
frappe.provide("sabaa.company_documents");

sabaa.company_documents.DOCTYPE = "Company Legal Document";
sabaa.company_documents.REPORT = "Company Legal Documents Expiry";

sabaa.company_documents.call = (method, args, type = "GET") =>
	frappe
		.call({ method: `sabaa.sabaa.company_documents.api.${method}`, args, type })
		.then((r) => r.message);

// Values from the server always pass through esc() before they join HTML.
sabaa.company_documents.esc = (value) =>
	frappe.utils.escape_html(value == null ? "" : String(value));

// Dates only: the creation time of a copy is not needed on the page.
sabaa.company_documents.date = (value) =>
	value ? frappe.datetime.str_to_user(String(value).slice(0, 10)) : "";

// Status shows as text as well as colour. Renewed and Cancelled copies are grey.
sabaa.company_documents.pill = (document) => {
	const { esc } = sabaa.company_documents;
	if (document.status !== "Current") {
		return `<span class="indicator-pill gray">${esc(__(document.status))}</span>`;
	}
	return `<span class="indicator-pill ${esc(document.expiry_color)}">${esc(
		document.expiry_status_label
	)}</span>`;
};

// Attachment values are user input. Only site files and https links become links.
sabaa.company_documents.file_link = (url) => {
	const { esc } = sabaa.company_documents;
	const is_safe =
		typeof url === "string" && (/^\/(?!\/)/.test(url) || url.startsWith("https://"));
	if (!is_safe) return "";
	const name = decodeURIComponent(url.split("/").pop());
	return `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(name)}</a>`;
};

// The document's own name, or its type for the company's own cards (design decision 12).
sabaa.company_documents.document_name = (document) =>
	document.document_title || __(document.document_type);
