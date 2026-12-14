# Company Legal Documents: Design

**Status:** Draft for approval, 2026-12-14. Nothing is built until the owner answers the [questions](#questions).

**Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md) · **Data:** [import-data.csv](import-data.csv)

## Why

Saba keeps its company legal documents in a PDF table, "Company Legal Documents Expiration Date" (status as of 11 December 2026). Nobody is reminded when a document is about to expire. On 11 December 9 documents had already expired, among them the four Al Nadeeb clearances and four Canter stickers.

The owner asked (2026-12-14) for a DocType that holds these documents and sends expiry reminders, with the same logic as the employee official papers (`Employee Reference`), to:

- `hussien@sabagroup.net` (Hussien Said)
- `a.hassan@sabagroup.net` (new name for this project)
- `msaad@sabagroup.net` (Mohammed Saad)
- `hr@sabagroup.net` (Ahmed Mostafa). The request links this address to `info@sabagroup.net`; see Q1.

## The source document

The PDF has 41 rows and 46 dates. Each row is a "Company / Document" (a company, a bank account, a contract, a vehicle sticker, a trademark). Each date sits in one of five columns: Establishment Card, Commercial Registration, Commercial License, Insurance, and Expiry (everything else). The PDF colours each date: Expired, Within 30 days, Valid.

[import-data.csv](import-data.csv) holds the 46 dates, one line each. Its counts match the PDF legend (9, 2, 35). Points found while reading it:

- Row numbers jump: there is no 26, two rows are 27, and the row after 38 is numbered 33.
- The row after 38 (Class 31, brewing barley) has no brand name. Row 37 is also Class 31 for Deretna.
- The trademark rows hold the full list of goods as their name. The CSV gives each a short title and keeps the goods list as the description.
- "Green Customer Yearly commitment" is probably "Green Customs yearly commitment", like row 21.
- Some dates sit in the Establishment Card column although the row is not an establishment card: Saba MOF Classification, QIB Credit Facility L.C, STG Civil Defence.

## What we reuse from the employee papers

| Employee papers (`Employee Reference`) | Company documents |
|---|---|
| One record per copy of a paper; a renewal makes a new copy that links to the old one | Same |
| `PaperStatus`: Expired, Due in 30 Days, Due in 60 Days, Valid, with colours | Same rule and colours, in the list, the form and the report |
| Standard Notifications, 60 and 30 days before `expiry_date` | Same, on the new DocType |
| Recipients chosen in a Settings DocType, written into the notifications on save and after migrate | Same, with the shared code moved out of Employee Workspace Settings |
| Renewal approval levels | **Not reused** (Q3) |
| Arabic in `sabaa/locale/ar.po` | Same |

## Proposed decisions

Each one waits on the question it names.

1. **DocType `Company Legal Document`** (module Sabaa), one record per document copy. Named `CLD-.#####`, so a rename of the title breaks no link. `track_changes` on. Fields:
   - **Company / Document** (`document_title`, Data, required): the row name of the PDF, for example "Saba Trading Group" or "Canter Sticker (99434)". Title field.
   - **Document Type** (`document_type`, Select, required): Establishment Card, Commercial Registration, Commercial License, Insurance, Other. These are the PDF's columns (Q2).
   - **Expiry Date** (`expiry_date`, Date, required).
   - Optional: **Reference Number**, **Issuing Authority**, **Issue Date**, **Description** (Small Text, for the trademark goods), **Attachment** (Attach, private).
   - **Status** (`status`, Select): Current, Renewed, Cancelled. Read-only on the form; changed only by the actions below. Only Current documents get reminders.
   - **Previous Document** (`previous_document`, Link to itself, read-only).
2. **Renew without approval (Q3).** The **Renew** button on a Current document opens a dialog: new expiry date, and optionally reference number, issue date and attachment. Saving makes a new Current copy that links to the old one, and sets the old copy to Renewed, in one transaction. The old attachment stays on the old copy. A typing mistake is fixed by editing the record; the version history shows the change.
3. **Cancel a document.** The **Cancel Document** button sets Current to Cancelled, for a document Saba no longer needs (a sold vehicle, a closed account). It stops the reminders and keeps the record. The server allows only Current → Renewed and Current → Cancelled.
4. **Expiry status is not stored.** The list, the form and the report work it out from `expiry_date` and today with the existing `PaperStatus` rule (4 levels, plus 60 days, as the reminders). A stored status would go stale every night.
5. **Notifications.** Two standard Notifications in sabaa (module Sabaa, not fixtures): `Company Document Expiry 60 Days` and `Company Document Expiry 30 Days`. Event Days Before on `expiry_date`, condition `doc.status == "Current"`, email and bell. The message names the document, its type, its expiry date and reference number, and links to the record.
6. **Recipients in `Company Document Settings` (Q1, Q4).** A Single DocType with one table, **Reminder Recipients**, which reuses the child `Expiry Reminder Recipient` (role or user). Saving it, and each migrate, write the recipients into the two notifications, as Employee Workspace Settings does today. The functions that build and write recipient rows move from `employee_workspace_settings.py` into one shared module, `sabaa/sabaa/expiry_reminders.py`, used by both settings. Employee reminders behave as before.
7. **Access (Q5).** New role `Company Documents Manager`: read, create and write on `Company Legal Document`, read and write on the settings. System Manager has the same, plus delete. Nobody else sees the documents. We give the role to the four users on the site at handover.
8. **Desk screens.**
   - List view: Company / Document, Document Type, Expiry Date, and an indicator with the expiry status (colour and text). Default filter Status = Current, sorted by Expiry Date, nearest first.
   - Script Report `Company Legal Documents Expiry`, in the PDF's layout: one row per Company / Document, one column per document type, each date coloured by its status, and a line of counts per status above the table. It prints from the report menu. Filter: Status (default Current).
   - Workspace `Company Documents` (role `Company Documents Manager`): shortcuts to the list, the report and the settings, and the counts Expired and Due in 30 Days.
9. **Load the 46 documents (Q6).** We import [import-data.csv](import-data.csv) with Frappe's Data Import, first on staging, then on production after the owner approves. It creates 46 Current records and sends nothing. Attachments, reference numbers and issue dates are added by HR later.

## Proposals

- **P1. One reminder for documents that have already expired.** "Days Before" never fires for a date in the past, so the 9 expired documents would never be mentioned. Proposal: a weekly email (Monday) to the same recipients listing Current documents that are expired or due within 30 days. Small scheduled job, one email.
- **P2. A reminder on the expiry day.** A third notification, "Days After" 0, that says the document expires today. Low cost; the owner decides if 60 and 30 days are enough.

## Questions

Answer by number; "as recommended" is fine.

1. **Q1. Fourth recipient.** The request shows `hr@sabagroup.net` but links it to `info@sabagroup.net`. Recommended: `hr@sabagroup.net` (Ahmed Mostafa), who already gets the HR reminders. Who is `a.hassan@sabagroup.net`, and does that user exist on production?
2. **Q2. Document types.** Recommended: the PDF's five columns as a fixed list (Establishment Card, Commercial Registration, Commercial License, Insurance, Other), so the report keeps the PDF layout. Alternative: a DocType of types that HR extends (Trademark, Bank KYC, Vehicle Sticker, ...), with the report grouping types that are not columns under "Expiry".
3. **Q3. Renewal approval.** Recommended: no approval; Renew makes the new copy at once. Alternative: the approval levels of the employee papers.
4. **Q4. Where recipients are set.** Recommended: in `Company Document Settings`, filled by a patch with the four users when the settings are empty and the users exist. Alternative: in Employee Workspace Settings as a second table (one settings screen, but company documents are not employee data).
5. **Q5. Who sees and edits the documents.** Recommended: only the new role `Company Documents Manager`, given to the four recipients. Alternative: also HR Manager and HR User.
6. **Q6. Data in the PDF.** Recommended: import the CSV as it is, after HR checks these points: the brand of the row after 38, the short trademark titles, "Green Customer" vs "Green Customs", and the three rows in the Establishment Card column that are not establishment cards (keep them there, or move them to Other).
7. **Q7. Proposals.** P1 (weekly list of expired and due documents) and P2 (reminder on the expiry day): yes or no for each. Recommended: P1 yes, P2 no.
8. **Q8. Branch.** This feature reuses `PaperStatus` and `Expiry Reminder Recipient`, which are only on `feat/employee-workspace` (draft PR #12, not merged). Recommended: build on a branch from `feat/employee-workspace` and open its PR after PR #12 is merged into `develop`, so the PRs are not stacked.

## Verified and inferred

- Verified in sabaa: the `Employee Reference` fields, `PaperStatus`, the employee notification JSON, and the recipient sync in `employee_workspace_settings.py`.
- Verified in production (employee workspace, 2026-11-29): a standard Notification cannot be saved without developer mode, so the recipients are written into its rows directly.
- Inferred from Frappe 15 behaviour, to be checked in the source before building: "Days Before" runs once a day from the scheduler and only for dates exactly N days ahead; Data Import inserts records without starting Days Before notifications.
