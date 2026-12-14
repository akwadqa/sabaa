# Company Legal Documents: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md)

Branch: `feat/company-legal-documents` from `develop`. Draft PR to `develop`.

**Next step:** phase 3, screens: the list view and the Script Report.

## Status

| Phase | Status | Notes |
|---|---|---|
| Plan | Approved | Afnan, 2026-12-14 |
| 1. Data model | Done | On the draft PR; not yet on a server |
| 2. Reminders | Done | On the draft PR; not yet on a server |
| 3. Screens | Not started | |
| 4. Release | Not started | HR enters the documents by hand afterwards |
| 5. After PR #12 | Waiting | `PaperStatus`, Arabic, HR workspace shortcuts |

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
