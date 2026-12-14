# Company Legal Documents: Implementation Plan

Steps use checkboxes (`- [ ]`). Tick each step when it is done.

**Goal:** HR keeps Saba's company legal documents in Desk, sees which expire soon, and the four named recipients get reminders 60 and 30 days before each expiry date, plus a weekly list of expired and due documents.

**Architecture:** DocType `Company Legal Document` owns the documents. Its controller enforces the status transitions and the renewal. Two standard Notifications with fixed CC recipients send the reminders. A weekly scheduled job sends the list of expired and due documents. A Script Report shows the PDF layout.

**Tech stack:** Frappe 15 / ERPNext 15, Python 3.10+, Desk JavaScript.

**Spec:** [design.md](design.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md)

## Constraints

- App `sabaa`, module `Sabaa`, branch `feat/company-legal-documents` from `develop`, draft PR to `develop`.
- The same constraints as the Employee Workspace plan: no fixtures, no Workflow DocType, no `frappe.db.commit()`, no `ignore_permissions=True` on user paths, `FrappeTestCase`, ruff with tabs.
- Commits: Conventional Commits with scope `company-documents`.

## File structure

| File | Responsibility |
|---|---|
| `sabaa/sabaa/doctype/company_legal_document/company_legal_document.{json,py,js}` | Fields, permissions, status transitions, renew and cancel, form indicator |
| `sabaa/sabaa/doctype/company_legal_document/company_legal_document_list.js` | List indicator from the expiry date |
| `sabaa/sabaa/company_documents/expiry_status.py` | Expiry status from the expiry date (replaced by `PaperStatus` after PR #12) |
| `sabaa/sabaa/company_documents/weekly_digest.py` | Weekly list of expired and due documents |
| `sabaa/templates/emails/company_documents_digest.html` | Email of the weekly list |
| `sabaa/sabaa/notification/company_document_expiry_{60,30}_days/` | The two notifications |
| `sabaa/sabaa/report/company_legal_documents_expiry/` | Script Report in the PDF layout, with its print template (`.html`) |
| `sabaa/hooks.py` | Weekly scheduler event |

## Phase 1. Data model

- [x] DocType `Company Legal Document` with the fields of design decision 1 and the permissions of decision 7.
- [x] Controller: `status` is Current on insert; `validate` refuses any change of `status` other than through `renew` and `cancel_document`; issue date not after expiry date.
- [x] Whitelisted controller method `renew(expiry_date, reference_no=None, issue_date=None, attachment=None)`: checks write permission and status Current, inserts the new copy with `previous_document`, sets the old copy to Renewed. A second call on the same old copy fails.
- [x] Whitelisted controller method `cancel_document()`: Current → Cancelled.
- [x] Form: Renew and Cancel Document on Current documents only; indicator with the expiry status.
- [x] Tests for phase 1 in [test-plan.md](test-plan.md).

## Phase 2. Reminders

- [x] Check in the Frappe 15 source how Days Before selects documents.
- [x] Notifications `Company Document Expiry 60 Days` and `30 Days` with the four addresses in one CC row (design decision 5).
- [x] Weekly job (a cron for Monday at 07:00; Frappe's "weekly" runs on Sunday): Current documents that are expired or due within 30 days, one email to the CC addresses of the 30-day notification; nothing when the list is empty. The email is sent from the job, never inside a user's request.
- [x] Tests for phase 2.

## Phase 3. Screens

- [x] List view indicator, default filter and sort (design decision 8).
- [x] Script Report `Company Legal Documents Expiry`: `frappe.get_list` (applies the user's permissions), columns per document type, coloured dates, status counts, a print template in the layout of the PDF.
- [x] Browser check as an HR Manager and as a user without access, desktop and phone width.

## Phase 3b. Company and the Company Documents page (decisions 11 and 12)

- [ ] DocType: Company (Link, required), Document optional, hidden Title set on save; patch for records without a company. Reminders, weekly list and report use Company and Title.
- [ ] Page API `sabaa/sabaa/company_documents/api.py`: list with counts, one document with its history, add and edit with an allow-list of fields, renew and cancel through the controller. Each checks permission first.
- [ ] Page `company-documents`: counts, filters, grouped table, panel, add, edit and renew dialogs, opening a document from the address; phone layout.
- [ ] Links in the reminders, the weekly list and the report open the page.
- [ ] Tests and a browser check as an HR Manager and as a user without access, desktop and phone width.

## Phase 4. Release

- [ ] Mark the PR ready for review; deploy to staging with the owner's go-ahead, migrate.
- [ ] On staging, enter a few documents from the PDF by hand and check the list, the report and its print.
- [ ] Owner approves the production deploy. Check that the four recipients have a role that can read the DocType.
- [ ] Update [progress.md](progress.md) and write the user guide.

## Phase 5. After PR #12 is merged

- [ ] Merge `develop` into this branch. Replace `expiry_status.py` with `PaperStatus`.
- [ ] Arabic entries in `sabaa/locale/ar.po`; the translation test covers the new strings.
- [ ] Shortcuts to the Company Documents page and the report in the `HR` workspace (`add_hr_shortcuts`).
