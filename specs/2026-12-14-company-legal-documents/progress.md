# Company Legal Documents: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md)

Branch: `feat/company-legal-documents` from `develop`. Draft PR to `develop`.

**Next step:** phase 1, data model. In parallel, HR checks the CSV points in [design.md](design.md#the-source-document).

## Status

| Phase | Status | Notes |
|---|---|---|
| Plan | Approved | Afnan, 2026-12-14 |
| 1. Data model | Not started | |
| 2. Reminders | Not started | |
| 3. Screens | Not started | |
| 4. Data and release | Not started | Waits on HR's check of the CSV |
| 5. After PR #12 | Waiting | `PaperStatus`, Arabic, HR workspace shortcuts |

## 2026-12-14

- Done: read the PDF "Company Legal Documents Expiration Date" (41 rows, 46 dates) and wrote [import-data.csv](import-data.csv). Wrote the design, plan and test plan. Afnan approved them with changes: fixed recipients in the notifications instead of a settings DocType, no new role, no new workspace, a branch of its own from `develop`. P1 accepted, P2 declined.
- Verified: the CSV counts with 11 December 2026 as today match the PDF legend (Expired 9, Within 30 days 2, Valid 35). In Frappe v15.130.1, CC recipients of a notification get the email and the bell notification.
- Not verified: whether `a.hassan@sabagroup.net` exists as a user on production.
- Waits on HR: the CSV points.
