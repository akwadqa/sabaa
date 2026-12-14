# Company Legal Documents: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md)

Branch: `feat/company-legal-documents` from `develop`. Draft PR to `develop`.

**Next step:** phase 1, data model.

## Status

| Phase | Status | Notes |
|---|---|---|
| Plan | Approved | Afnan, 2026-12-14 |
| 1. Data model | Not started | |
| 2. Reminders | Not started | |
| 3. Screens | Not started | |
| 4. Release | Not started | HR enters the documents by hand afterwards |
| 5. After PR #12 | Waiting | `PaperStatus`, Arabic, HR workspace shortcuts |

## 2026-12-14

- Done: read the PDF "Company Legal Documents Expiration Date" (41 rows, 46 dates). Wrote the design, plan and test plan. Afnan approved them with changes: fixed recipients in the notifications instead of a settings DocType, no new role, no new workspace, a branch of its own from `develop`. P1 accepted, P2 declined. No data import: HR enters the documents by hand; the CSV was removed.
- Verified: in Frappe v15.130.1, CC recipients of a notification get the email and the bell notification.
- Not verified: whether `a.hassan@sabagroup.net` exists as a user on production.
