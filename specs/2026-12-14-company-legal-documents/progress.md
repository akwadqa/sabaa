# Company Legal Documents: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md)

Branch: `feat/company-legal-documents` from `develop`. Draft PR to `develop`.

**Next step:** Afnan checks the Company Documents page and the report print on staging.

## Status

| Phase | Status | Notes |
|---|---|---|
| Plan | Approved | Afnan, 2026-12-14 |
| 1. Data model | Done | On the draft PR; not yet on a server |
| 2. Reminders | Done | On the draft PR; not yet on a server |
| 3. Screens | Done | On staging since 2026-12-14 |
| 3b. Company and page | Done | On staging since 2026-12-14 |
| 4. Release | On staging | HR enters the documents by hand after the production release |
| 5. After PR #12 | Waiting | `PaperStatus`, Arabic, HR workspace shortcuts |

## 2026-12-14: the print shows three statuses

- Done: as Afnan asked, Due in 60 Days prints as Valid (green), so the print has the PDF's three statuses. The screen report, the page and the reminders keep all four.
- Verified: the local print preview shows Expired, Due in 30 Days and Valid only; a document due in 55 days prints green and counts under Valid.
- Not yet on staging.

## 2026-12-14: report print in the layout of HR's PDF

- Done: as Afnan asked, with the PDF "Company Documents Expiry 2026" as the model. The report's print template shows the title "Company Legal Documents Expiration Date", "Status as of" today and the counts per status, then a numbered table: Company / Document, Establishment Card, Commercial Registration, Commercial License, Insurance and Expiry (Document Type Other), with the PDF's Arabic headers. Dates read DD-MMM-YYYY on their status colour; a trademark's goods (Description) show under its name. A document row names its company in small grey text, because the page and the report now hold several companies. The PDF has three statuses; see the entry above.
- Verified: 6 report tests pass (1 new, the description for the print). The print preview on the local site was compared with the PDF by eye.
- On staging since 2026-12-14: merged into `feat/employee-workspace-promotion-limits` as a18f0c3, uncommitted changes restored exactly, backup `20261214_130626-sabaa_akwad_qa-database.sql.gz`, cache cleared, `saba-bench` restarted; the report module imports and ping answers 200.
- Not verified: printing on paper; the print on staging in the browser.

## 2026-12-14: the Company Documents page on staging

- Done: as Afnan asked, staging stays on `feat/employee-workspace-promotion-limits`. The first try stopped before any change: `patches.txt` conflicted, because both branches added patches at its end. Commit f8b8bf8 moves the Company patch higher in the file; it then merges cleanly with staging and with PR #12. Backup first: `20261214_125241-sabaa_akwad_qa-database.sql.gz`. Merged on the server as c8e0e5e; the uncommitted changes were stashed and restored exactly. Then an app-only sync of sabaa, the patch `set_company_on_company_legal_documents`, `after_migrate`, cache cleared, `saba-bench` web and workers restarted.
- Verified on staging: the Company and Title columns and the page exist; the patch ran and set Saba Trading Group on the 2 test records; the new modules import; ping and the page's script answer 200.
- Not verified: the page on staging in the browser.

## 2026-12-14: phase 3b, Company and the Company Documents page

- Done: decisions 11 and 12 from Afnan's review of staging. Company links to ERPNext's Company; Document is optional plain text; a hidden Title joins them and the reminders, weekly list and form use it. The patch `set_company_on_company_legal_documents` fills Company on older records with the default company. The Desk page `company-documents` (System Manager, HR Manager) shows the counts as filters, search and filters, the documents grouped by company, and a panel with the details, Renew, Edit, Cancel Document and the history (every copy, and the edits of the shown copy). Add Document and Edit share one dialog built from the DocType's fields; the server accepts only an allow-list of fields. The reminders, the weekly list and the report link to the page (`/app/company-documents?document=<name>`). The DocType form uses the page's Renew dialog.
- Verified: 47 backend tests pass (9 new for the page API, 3 new for Company and Title; the report and reminder tests updated). Removing the field allow-list makes a test fail. ruff, prettier and eslint pass. In the browser as an HR Manager at desktop and phone width, light and dark: counts, the Expired filter, search, Add Document, Renew from the panel, Edit, the history, Open Report, and the page opening a document from its address. As a user without access: the page shows "Not Permitted" and the API answers 403.
- Not verified: Arabic (phase 5). Uploading a file in the dialogs in the browser (the Attach field is Frappe's; a backend test covers the attachment of a renewal). Frappe saves no version history during tests unless asked; the history test asks for it.

## 2026-12-14: phases 1 to 3 on staging

- Done: as Afnan asked, staging (develop.akwad.qa, `saba-bench`, site `sabaa.akwad.qa`) stays on its local branch `feat/employee-workspace-promotion-limits`. `feat/company-legal-documents` at fbbcf9b was merged into it on the server as 1edd935. Its uncommitted changes (the staged Salesperson Warehouse Stock report and the deleted `hr_dashboard` workspace file) were stashed for the merge and restored exactly. Backup first: `20261214_115411-sabaa_akwad_qa-database.sql.gz`. Then an app-only sync of sabaa, its `after_migrate`, the Monday job added, cache cleared, `saba-bench` web and workers restarted.
- Verified on staging: the merge had no conflicts and touched none of the uncommitted files; the DocType table, the report, both notifications and the job (`0 7 * * 1`) exist; the new modules import; ping answers 200.
- Not verified: the screens on staging in the browser, and the emails (the job first runs on Monday).

## 2026-12-14: phase 3, screens

- Done: the list shows Company / Document, Status, Document Type and Expiry Date, with an indicator: the expiry status (text and colour) for Current documents, otherwise Renewed or Cancelled in grey. Its default filter is Status = Current, sorted by Expiry Date, nearest first. The list works out the expiry status in the browser with the thresholds of `expiry_status.py`. Script Report `Company Legal Documents Expiry` (System Manager, HR Manager): one row per Company / Document, one column per document type, each date with its status as text on its colour, linked to its record. The counts per status sit above the table. Filter Status, default Current, or All. Two copies of one type under one title (a Renewed copy and its renewal under All) get a row each, so no date hides another. The report reads through `frappe.get_list`, so the user's permissions apply. Printing from the report menu uses the report's print template: the counts, then the table with each cell on its status colour, as in the PDF.
- Verified: 5 new backend tests pass (columns and rows, counts and statuses on each side of the 30 and 60-day limits with a frozen today, Renewed and Cancelled left out under Current, two copies in two rows under All, a user without access refused), and the 30 tests of phases 1 and 2 still pass. Removing the Status filter makes a test fail. ruff, prettier and eslint pass (pre-commit). In the browser with 13 sample documents, as an HR Manager at desktop and phone width: the list shows the 11 Current documents nearest first with the right indicators, and the report shows 7 rows with counts Expired 3, Due in 30 Days 2, Due in 60 Days 2, Valid 4. The print preview shows the colours and counts. As a user without a role for the DocType, the list and the report show "Not Permitted", and the report API answers 403.
- Not verified: Arabic (phase 5). On a phone the report table scrolls sideways and long status pills in the list are cut, as in every Desk list and report. The counts for Due in 30 and Due in 60 Days show in black above the report, because Desk colours only red, green and blue there; the label carries the status.

## 2026-12-14: phase 2, reminders

- Done: standard Notifications `Company Document Expiry 60 Days` and `Company Document Expiry 30 Days` (Days Before on Expiry Date, condition `doc.status == "Current"`, email and bell). The four addresses are one CC row in each. The message names the document, its type, expiry date and reference number, and links to the record. The weekly job `send_weekly_digest` runs on Mondays at 07:00 in the site's time zone. It emails one table of Current documents that are expired or due within 30 days, nearest first, to the CC addresses of the 30-day notification, and sends nothing when the list is empty. If that notification has no CC addresses, the job fails with a clear error instead of sending to nobody.
- Verified: 9 new backend tests pass, and the 21 tests of phase 1 still pass. The tests check the CC addresses and condition of both notifications; that a frozen "today" selects a Current document exactly 60 or 30 days ahead but not one a day nearer, nor a Renewed or Cancelled one; that the alert's email goes to the four addresses with the document's details and link; and the weekly list, its recipients, the empty case and the missing-address case. Removing the Current filter or the empty-list check makes a test fail. ruff passes. The weekly email was rendered from the local site's records and checked by eye: status shows as text and colour, and each title links to its record. In Frappe's source: "Days Before" picks only dates exactly N days ahead, once a day.
- Found: a standard notification needs a `.py` file beside its JSON, or sending fails and Frappe only logs it. The four notifications on `feat/employee-workspace` (PR #12: employee papers and vehicle Istimara, 60 and 30 days) have no `.py` file, so they would not send.
- Not verified: the bell notification, because none of the four addresses is a user on the test site (a Frappe behaviour already verified for decision 5). Real delivery through the production mail account, until the release.

## 2026-12-14: phase 1, data model

- Done: DocType `Company Legal Document` (`CLD-.#####`, title Company / Document, track changes) with the fields of decision 1. Permissions of decision 7: System Manager all rights; HR Manager read, create, write, print, email and report, no delete. The controller sets Current on insert and refuses a direct change of Status or Previous Document; only `renew()` and `cancel_document()` change them, and only from Current. Renew locks the old copy's row, so a second Renew of the same copy fails. Renew keeps the old reference number unless the dialog changes it; the old attachment stays on the old copy. Issue date may not be after expiry date. The form shows Renew and Cancel Document on Current documents only, and an indicator: the expiry status for Current documents, otherwise Renewed or Cancelled in grey. The expiry status comes from `sabaa/sabaa/company_documents/expiry_status.py` (decision 4), worked out on the server and sent with the form.
- Verified: 21 backend tests pass (19 for the DocType, 2 for the expiry status), on the session's test site with Frappe 15.130.1. Removing the Current check makes the second-Renew test fail. ruff (0.8.1, the pre-commit version), prettier and eslint pass. In the browser as an HR Manager: create, the four indicator states, the Renew dialog, the new copy linked to the old, the old copy Renewed without buttons, Cancel Document, desktop and phone width; delete through the API is refused (403). As a Desk user without a role for the DocType: the form and the list show "Not permitted", and reading or renewing through the API is refused (403). A missing record gives the same 403, so the user cannot tell whether a record exists.
- Not verified: uploading a file in the Renew dialog in the browser (a backend test covers the attachment of the new copy). Arabic waits for phase 5. The whole sabaa suite (`run-tests --app sabaa`) stops before any test runs, while Frappe makes ERPNext's test records ("Could not find Fiscal Year: _Test Fiscal Year 2013"). It does the same without this change, so it is an existing problem with the test site.

## 2026-12-14: plan

- Done: read the PDF "Company Legal Documents Expiration Date" (41 rows, 46 dates). Wrote the design, plan and test plan. Afnan approved them with changes: fixed recipients in the notifications instead of a settings DocType, no new role, no new workspace, a branch of its own from `develop`. P1 accepted, P2 declined. No data import: HR enters the documents by hand; the CSV was removed.
- Verified: in Frappe v15.130.1, CC recipients of a notification get the email and the bell notification.
- Not verified: whether `a.hassan@sabagroup.net` exists as a user on production.
