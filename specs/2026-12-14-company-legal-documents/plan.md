# Company Legal Documents: Implementation Plan

Steps use checkboxes (`- [ ]`). Tick each step when it is done. No phase starts before the owner answers the questions in [design.md](design.md#questions); a phase that depends on one names it.

**Goal:** HR keeps Saba's company legal documents in Desk, sees which expire soon, and the named recipients get reminders 60 and 30 days before each expiry date.

**Architecture:** DocType `Company Legal Document` owns the documents. Its controller enforces the status transitions and the renewal. Two standard Notifications send the reminders. `Company Document Settings` holds the recipients and writes them into the notifications through a module shared with Employee Workspace Settings. A Script Report shows the PDF layout.

**Tech stack:** Frappe 15 / ERPNext 15, Python 3.10+, Desk JavaScript.

**Spec:** [design.md](design.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md)

## Constraints

- App `sabaa`, module `Sabaa`. Branch per Q8.
- The same constraints as the [Employee Workspace plan](../2026-11-29-employee-workspace/plan.md#global-constraints): no fixtures, no Workflow DocType, no `frappe.db.commit()`, no `ignore_permissions=True` on user paths, `FrappeTestCase`, ruff with tabs.
- Commits: Conventional Commits with scope `company-documents`.

## File structure

| File | Responsibility |
|---|---|
| `sabaa/sabaa/doctype/company_legal_document/company_legal_document.{json,py,js}` | Fields, status transitions, renew and cancel, list and form indicators |
| `sabaa/sabaa/doctype/company_legal_document/company_legal_document_list.js` | List indicator from the expiry date |
| `sabaa/sabaa/doctype/company_document_settings/company_document_settings.{json,py}` | Reminder recipients |
| `sabaa/sabaa/expiry_reminders.py` | Build recipient rows and write them into notifications (moved from Employee Workspace Settings) |
| `sabaa/sabaa/notification/company_document_expiry_{60,30}_days/` | The two notifications |
| `sabaa/sabaa/report/company_legal_documents_expiry/` | Script Report in the PDF layout |
| `sabaa/sabaa/workspace/company_documents/` | Workspace |
| `sabaa/patches/create_company_documents_role.py` | Role `Company Documents Manager` |
| `sabaa/patches/fill_company_document_settings.py` | Default recipients (Q4) |
| `sabaa/locale/ar.po` | Arabic for every new label, button and message |

## Phase 1. Data model

- [ ] Patch: role `Company Documents Manager`, only when missing.
- [ ] DocType `Company Legal Document` with the fields of design decision 1 and permissions of decision 7 (Q2, Q5).
- [ ] Controller: `status` defaults to Current on insert; `validate` refuses any change of `status` other than through `renew` and `cancel_document`; issue date not after expiry date.
- [ ] Whitelisted `renew(expiry_date, reference_no=None, issue_date=None, attachment=None)` on the document (`frappe.whitelist` method on the controller): checks write permission and status Current, inserts the new copy with `previous_document`, sets the old copy to Renewed. A second call on the same old copy fails (Q3).
- [ ] Whitelisted `cancel_document()`: Current → Cancelled.
- [ ] Form: buttons Renew and Cancel Document on Current documents only; indicator with the expiry status.
- [ ] Tests for phase 1 in [test-plan.md](test-plan.md).

## Phase 2. Reminders

- [ ] Move recipient building and writing from `employee_workspace_settings.py` to `sabaa/sabaa/expiry_reminders.py`, as `sync_recipients(notifications, recipient_rows)`. Employee Workspace Settings calls it with its four notifications. Its existing tests pass unchanged.
- [ ] Notifications `Company Document Expiry 60 Days` and `30 Days` (design decision 5).
- [ ] Single `Company Document Settings`, table Reminder Recipients (child `Expiry Reminder Recipient`), validation as in Employee Workspace Settings; `on_update` and `after_migrate` write the recipients into the two notifications.
- [ ] Patch: fill the settings with the four users when the table is empty; skip a user that does not exist (Q1, Q4).
- [ ] P1 if approved (Q7): weekly scheduled job and email template.
- [ ] Tests for phase 2.

## Phase 3. Screens

- [ ] List view indicator, default filter and sort (design decision 8).
- [ ] Script Report `Company Legal Documents Expiry`: Query Builder, columns per document type, coloured dates, status counts, print layout close to the PDF.
- [ ] Workspace `Company Documents` with shortcuts and the two counts.
- [ ] Arabic entries in `ar.po`; the translation test covers the new strings.
- [ ] Browser check as a user with only `Company Documents Manager` and as an HR User (no access), desktop and phone width, English and Arabic.

## Phase 4. Data and release

- [ ] HR confirms the CSV points (Q6). Update [import-data.csv](import-data.csv).
- [ ] Push, open the PR (after PR #12 is merged, Q8), deploy to staging with the owner's go-ahead, migrate.
- [ ] Import the CSV on staging; check the report against the PDF (46 records, counts per status).
- [ ] Owner approves the production deploy and the import of 46 records (skill `akwad-data-changes`). Give the role to the four users. Compile the Arabic catalogue.
- [ ] Update [progress.md](progress.md) and the user guide.
