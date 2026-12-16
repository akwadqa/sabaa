# Company Legal Documents: Design

**Status:** Approved by Afnan on 2026-12-14, with the changes in [Decisions](#decisions).

**Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md)

## Why

Saba keeps its company legal documents in a PDF table, "Company Legal Documents Expiration Date" (status as of 11 December 2026). Nobody is reminded when a document is about to expire. On 11 December 9 documents had already expired, among them the four Al Nadeeb clearances and four Canter stickers.

The task (2026-12-14) asks for a DocType that holds these documents and sends expiry reminders, with the same logic as the employee official papers (`Employee Reference`), to:

- `hussien@sabagroup.net` (Hussien Said)
- `a.hassan@sabagroup.net`
- `msaad@sabagroup.net` (Mohammed Saad)
- `hr@sabagroup.net` (Ahmed Mostafa)

## The source document

The PDF has 41 rows and 46 dates. Each row is a "Company / Document" (a company, a bank account, a contract, a vehicle sticker, a trademark). Each date sits in one of five columns: Establishment Card, Commercial Registration, Commercial License, Insurance, and Expiry (everything else). The PDF colours each date: Expired, Within 30 days, Valid.

HR enters the documents by hand in the new DocType, one record per date. There is no data import (Afnan, 2026-12-14). A trademark's long list of goods goes into **Description**, with a short title such as "Deretna Trademark (Class 29)".

## What we reuse from the employee papers

| Employee papers (`Employee Reference`) | Company documents |
|---|---|
| One record per copy of a paper; a renewal makes a new copy that links to the old one | Same, without approval |
| Expiry status: Expired, Due in 30 Days, Due in 60 Days, Valid, with colours | Same thresholds and colours |
| Standard Notifications, 60 and 30 days before `expiry_date` | Same, on the new DocType |
| Recipients in Employee Workspace Settings | **Not reused.** The recipients are fixed in the notifications |
| Renewal approval levels | **Not reused** |

## Decisions

Decisions by Afnan on 2026-12-14.

1. **DocType `Company Legal Document`** (module Sabaa), one record per document copy. Named `CLD-.#####`, so a rename of the title breaks no link. `track_changes` on. Fields:
   - **Company** (`company`, Link to Company, required, default the user's default company): who owns the document (decision 12).
   - **Document** (`document_title`, Data, optional): what the document is, for example "Warehouse", "QNB ATM card", "Canter Sticker (99434)" or "Deretna Trademark (Class 29)". Empty when the document is the company's own card, such as its Establishment Card (decision 12).
   - **Title** (`title`, Data, hidden, read-only): set on save from Company and Document, or Company and Document Type when Document is empty, for example "Saba Trading Group - Canter Sticker (99434)". Title field; the reminders and the weekly list use it.
   - **Document Type** (`document_type`, Select, required): Establishment Card, Commercial Registration, Commercial License, Insurance, Other. These are the PDF's columns, so the report keeps its layout.
   - **Expiry Date** (`expiry_date`, Date, required).
   - Optional: **Reference Number**, **Issuing Authority**, **Issue Date**, **Description** (Small Text, for the trademark goods), **Attachment** (Attach, private).
   - **Status** (`status`, Select): Current, Renewed, Cancelled. Read-only on the form; changed only by the actions below. Only Current documents get reminders.
   - **Previous Document** (`previous_document`, Link to itself, read-only).
2. **Renew without approval.** The **Renew** button on a Current document opens a dialog: new expiry date, and optionally reference number, issue date and attachment. Saving makes a new Current copy that links to the old one, and sets the old copy to Renewed, in one transaction. The old attachment stays on the old copy. A typing mistake is fixed by editing the record; the version history shows the change.
3. **Cancel a document.** The **Cancel Document** button sets Current to Cancelled, for a document Saba no longer needs (a sold vehicle, a closed account). It stops the reminders and keeps the record. The server allows only Current → Renewed and Current → Cancelled.
4. **Expiry status is not stored.** The list, the form and the report work it out from `expiry_date` and today, with the employee papers' thresholds: Expired, Due in 30 Days, Due in 60 Days, Valid. A stored status would go stale every night. Until PR #12 is merged, this feature has its own small status function; after the merge it uses `PaperStatus` (see Follow-ups).
5. **Notifications with fixed recipients.** Two standard Notifications in sabaa (module Sabaa, not fixtures): `Company Document Expiry 60 Days` and `Company Document Expiry 30 Days`. Event Days Before on `expiry_date`, condition `doc.status == "Current"`, email and bell. The message names the document, its type, its expiry date and reference number, and links to the record.
   - The four addresses are one CC row in each notification's JSON. The task names them, so there is no settings DocType. Changing a recipient is a code change in sabaa.
   - Verified in Frappe v15.130.1 (`notification.py`, `get_list_of_recipients` and `send_a_system_notification`): CC addresses receive the email, and the bell notification goes to recipients, CC and BCC together.
   - Dropped: `Company Document Settings` and moving the recipient code out of Employee Workspace Settings.
6. **Weekly list of expired and due documents (P1).** "Days Before" never fires for a date in the past, so the 9 expired documents would never be mentioned. Every Monday a scheduled job emails one list of Current documents that are expired or due within 30 days. It sends nothing when the list is empty. It reads its recipients from the CC row of `Company Document Expiry 30 Days`, so the addresses live in one place.
7. **Access through the DocType's permissions.** No new role. The DocType ships with System Manager (all rights) and HR Manager (read, create, write; no delete). An administrator changes who may use it in **Role Permissions Manager** in Desk. The four recipients need a role with read access to open the link in a reminder; we check their roles on the site at handover.
   - A user without a permitted role gets Frappe's "not permitted" (403), not "not found" (Afnan, 2026-12-14). In the Desk form a missing record gives the same 403, so the user cannot tell whether a record exists (verified in the browser on Frappe 15.130.1).
8. **Screens: the Company Documents page (decision 11), a list and a report, no new workspace.**
   - List view, for administrators: Title, Document Type, Expiry Date, and an indicator with the expiry status (colour and text). Default filter Status = Current, sorted by Expiry Date, nearest first.
   - Script Report `Company Legal Documents Expiry`, in the PDF's layout: one row per Company and Document, grouped by company (the company's own cards on the row with an empty Document), one column per document type, each date coloured by its status, and a line of counts per status above the table. It prints from the report menu. The print shows the PDF's three statuses: Due in 60 Days prints as Valid; the screen keeps all four (Afnan, 2026-12-14). Filter: Status (default Current).
   - Dropped: the `Company Documents` workspace. People reach the page and the report from the search bar, and from shortcuts in the `HR` workspace after PR #12 is merged (see Follow-ups).
9. **No data import.** HR adds the documents in Desk after the release. Nothing is loaded by code or by Data Import.
10. **Branch and PR.** Branch `feat/company-legal-documents` from `develop`, with its own draft PR to `develop`. It does not depend on PR #12.

Decisions by Afnan on 2026-12-14, after the first version on staging. The approved layout is the [mock-up](https://claude.ai/artifact/3SJpJtrCwWraBLUMp5PyND).

11. **One page for everything: `Company Documents`.** A Desk Page `company-documents` (module Sabaa, `/app/company-documents`), roles System Manager and HR Manager. HR does not need to open the DocType form. It is much simpler than the Employee Workspace: one screen, no sidebar.
    - Top: **Open Report** and **Add Document**, and four counts (Expired, Due in 30 Days, Due in 60 Days, Valid) that filter the table when clicked.
    - Filters: search (Document, Title and Reference Number), Company, Document Type, Status (default Current).
    - Table grouped by company: Document (or the document type for the company's own cards), Document Type, Reference Number, Expiry Date with the expiry status as text and colour, and **Renew** on Current documents.
    - A click on a row opens a panel beside the table (on a phone, over it): the details and the attachment, **Renew**, **Edit** and **Cancel Document** on Current documents, and **History**: every copy of the document (each renewal) and the edits of this copy from its version history.
    - **Add Document** and **Edit** open one dialog with the document's fields; **Renew** opens the renewal dialog of decision 2. They save through the server, with the controller's checks; Edit cannot change Status or Previous Document.
    - The page opens a document from its address (`/app/company-documents?document=CLD-00001`). The reminders, the weekly list and the report link there instead of to the form.
    - The DocType form and list stay for administrators.
12. **Company is a Link to Company; Document is plain text.** The PDF's "Company / Document" mixed who owns a document (Saba Trading Group or Green World for Foodstuffs Group) with what it is (an ATM card, a sticker, a trademark). Every company must exist as a Company in ERPNext. Linking Document to other records (Vehicle, Bank Account) was rejected: more work for HR, no better report.
    - A patch fills Company on records saved before this change with the site's default company (2 test records on staging; none on production).

Declined proposal:

- ~~P2. A reminder on the expiry day.~~ Declined 2026-12-14: 60 and 30 days and the weekly list are enough.

## Follow-ups after PR #12 is merged

PR #12 (Employee Workspace) adds `PaperStatus`, the Arabic catalogue `sabaa/locale/ar.po` and the HR workspace shortcuts hook. Adding them here first would give conflicting copies. After PR #12 is merged into `develop`, we merge `develop` into this branch and:

- use `PaperStatus` instead of the feature's own status function;
- add the Arabic entries for every new label, button and message;
- add shortcuts to the Company Documents page and the report in the `HR` workspace, in `add_hr_shortcuts`.

## Verified and inferred

- Verified in sabaa: the `Employee Reference` fields, `PaperStatus`, the employee notification JSON.
- Verified in Frappe v15.130.1: CC recipients get the email and the bell notification (decision 5).
- Verified in Frappe v15.130.1 (`notification.py`, `trigger_daily_alerts` and `get_documents_for_today`): "Days Before" runs once a day from the daily scheduler and selects only documents whose date is exactly N days ahead, then applies the condition.
- Verified in Frappe v15.130.1: a standard notification needs a `.py` module beside its JSON (`load_standard_properties` imports it before sending). Without one, sending fails and Frappe only writes an Error Log.
- Not verified: whether `a.hassan@sabagroup.net` exists as a user on production. Without a user, that address gets the email but no bell notification.
