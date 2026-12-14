# Company Legal Documents: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md)

Branch: `feat/company-legal-documents` from `develop`. Draft PR to `develop`.

**Next step:** phase 2, reminders. Start by checking in the Frappe 15 source how Days Before selects documents.

## Status

| Phase | Status | Notes |
|---|---|---|
| Plan | Approved | Afnan, 2026-12-14 |
| 1. Data model | Done | On the draft PR; not yet on a server |
| 2. Reminders | Not started | |
| 3. Screens | Not started | |
| 4. Release | Not started | HR enters the documents by hand afterwards |
| 5. After PR #12 | Waiting | `PaperStatus`, Arabic, HR workspace shortcuts |

## 2026-12-14: phase 1, data model

- Done: DocType `Company Legal Document` (`CLD-.#####`, title Company / Document, track changes) with the fields of decision 1. Permissions of decision 7: System Manager all rights; HR Manager read, create, write, print, email and report, no delete. The controller sets Current on insert and refuses a direct change of Status or Previous Document; only `renew()` and `cancel_document()` change them, and only from Current. Renew locks the old copy's row, so a second Renew of the same copy fails. Renew keeps the old reference number unless the dialog changes it; the old attachment stays on the old copy. Issue date may not be after expiry date. The form shows Renew and Cancel Document on Current documents only, and an indicator: the expiry status for Current documents, otherwise Renewed or Cancelled in grey. The expiry status comes from `sabaa/sabaa/company_documents/expiry_status.py` (decision 4), worked out on the server and sent with the form.
- Verified: 21 backend tests pass (19 for the DocType, 2 for the expiry status), on the session's test site with Frappe 15.130.1. Removing the Current check makes the second-Renew test fail. ruff (0.8.1, the pre-commit version), prettier and eslint pass. In the browser as an HR Manager: create, the four indicator states, the Renew dialog, the new copy linked to the old, the old copy Renewed without buttons, Cancel Document, desktop and phone width; delete through the API is refused (403). As a Desk user without a role for the DocType: the form and the list show "Not permitted", and reading or renewing through the API is refused (403). A missing record gives the same 403, so the user cannot tell whether a record exists.
- Not verified: uploading a file in the Renew dialog in the browser (a backend test covers the attachment of the new copy). Arabic waits for phase 5. The whole sabaa suite (`run-tests --app sabaa`) stops before any test runs, while Frappe makes ERPNext's test records ("Could not find Fiscal Year: _Test Fiscal Year 2013"). It does the same without this change, so it is an existing problem with the test site.

## 2026-12-14: plan

- Done: read the PDF "Company Legal Documents Expiration Date" (41 rows, 46 dates). Wrote the design, plan and test plan. Afnan approved them with changes: fixed recipients in the notifications instead of a settings DocType, no new role, no new workspace, a branch of its own from `develop`. P1 accepted, P2 declined. No data import: HR enters the documents by hand; the CSV was removed.
- Verified: in Frappe v15.130.1, CC recipients of a notification get the email and the bell notification.
- Not verified: whether `a.hassan@sabagroup.net` exists as a user on production.
