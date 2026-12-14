# Company Legal Documents: Design

**Status:** Approved by Afnan on 2026-12-14, with the changes in [Decisions](#decisions). The data import waits on HR's check of the CSV (decision 9).

**Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md) · **Data:** [import-data.csv](import-data.csv)

## Why

Saba keeps its company legal documents in a PDF table, "Company Legal Documents Expiration Date" (status as of 11 December 2026). Nobody is reminded when a document is about to expire. On 11 December 9 documents had already expired, among them the four Al Nadeeb clearances and four Canter stickers.

The task (2026-12-14) asks for a DocType that holds these documents and sends expiry reminders, with the same logic as the employee official papers (`Employee Reference`), to:

- `hussien@sabagroup.net` (Hussien Said)
- `a.hassan@sabagroup.net`
- `msaad@sabagroup.net` (Mohammed Saad)
- `hr@sabagroup.net` (Ahmed Mostafa)

## The source document

The PDF has 41 rows and 46 dates. Each row is a "Company / Document" (a company, a bank account, a contract, a vehicle sticker, a trademark). Each date sits in one of five columns: Establishment Card, Commercial Registration, Commercial License, Insurance, and Expiry (everything else). The PDF colours each date: Expired, Within 30 days, Valid.

[import-data.csv](import-data.csv) holds the 46 dates, one line each. Its counts match the PDF legend (9, 2, 35). HR checks these points before the import:

- Row numbers jump: there is no 26, two rows are 27, and the row after 38 is numbered 33.
- The row after 38 (Class 31, brewing barley) has no brand name. Row 37 is also Class 31 for Deretna.
- The trademark rows hold the full list of goods as their name. The CSV gives each a short title and keeps the goods list as the description.
- "Green Customer Yearly commitment" is probably "Green Customs yearly commitment", like row 21.
- Some dates sit in the Establishment Card column although the row is not an establishment card: Saba MOF Classification, QIB Credit Facility L.C, STG Civil Defence.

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
   - **Company / Document** (`document_title`, Data, required): the row name of the PDF, for example "Saba Trading Group" or "Canter Sticker (99434)". Title field.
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
8. **Screens: a list and a report, no new workspace.**
   - List view: Company / Document, Document Type, Expiry Date, and an indicator with the expiry status (colour and text). Default filter Status = Current, sorted by Expiry Date, nearest first.
   - Script Report `Company Legal Documents Expiry`, in the PDF's layout: one row per Company / Document, one column per document type, each date coloured by its status, and a line of counts per status above the table. It prints from the report menu. Filter: Status (default Current).
   - Dropped: the `Company Documents` workspace. People reach the list and the report from the search bar, and from two shortcuts in the `HR` workspace after PR #12 is merged (see Follow-ups).
9. **Load the 46 documents.** After HR checks the points above, we import [import-data.csv](import-data.csv) with Frappe's Data Import, first on staging, then on production after the owner approves. It creates 46 Current records. Attachments, reference numbers and issue dates are added by HR later.
10. **Branch and PR.** Branch `feat/company-legal-documents` from `develop`, with its own draft PR to `develop`. It does not depend on PR #12.

Declined proposal:

- ~~P2. A reminder on the expiry day.~~ Declined 2026-12-14: 60 and 30 days and the weekly list are enough.

## Follow-ups after PR #12 is merged

PR #12 (Employee Workspace) adds `PaperStatus`, the Arabic catalogue `sabaa/locale/ar.po` and the HR workspace shortcuts hook. Adding them here first would give conflicting copies. After PR #12 is merged into `develop`, we merge `develop` into this branch and:

- use `PaperStatus` instead of the feature's own status function;
- add the Arabic entries for every new label, button and message;
- add shortcuts to the list and the report in the `HR` workspace, in `add_hr_shortcuts`.

## Verified and inferred

- Verified in sabaa: the `Employee Reference` fields, `PaperStatus`, the employee notification JSON.
- Verified in Frappe v15.130.1: CC recipients get the email and the bell notification (decision 5).
- Inferred, to check in the Frappe source before building: "Days Before" runs once a day from the scheduler, only for dates exactly N days ahead; Data Import inserts records without starting Days Before notifications.
- Not verified: whether `a.hassan@sabagroup.net` exists as a user on production. Without a user, that address gets the email but no bell notification.
