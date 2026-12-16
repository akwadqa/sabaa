# Employee Request: Progress

**Next step:** the owner names the Saba roles (PR comment, Q2). Then: create the two roles by patch, add their DocPerm rows, set the constants in `approval_flow.py`, and test as those roles.

## Log

- 2026-12-16 (build): Built phases 0-6 while the roles question waits. Role names are two constants
  (`SUPERVISOR_ROLES = Sales Supervisor`, `GM_ROLES = General Manager`), both **provisional**; no role is
  created and no DocPerm row names them yet, so only Administrator and System Manager can act at the
  supervisor and GM steps until Q2 is answered.
  - **Verified:** Frappe 15.130.1, ERPNext 15.129.0, HRMS 15.64.12 on the bench. Migrate runs the two
    patches. 51 backend tests pass (flow 15, cash advance 15, access 10, notifications 9, translations 2) and the
    workspace shortcut test (3) passes. ruff check and format are clean on the new files.
  - **Verified in a browser (Administrator, desktop, English):** the form shows one Actions menu with only
    the allowed action, the action moves the status, the list shows the status indicator, the print format
    renders with the QID read from Employee Reference, and on an approved Cash Advance, Create > Payment Entry
    opens a Payment Entry with company, Pay, Employee, the party and the request link filled. A JS bug was
    found and fixed this way (a button handler must not return a promise).
  - **Semgrep** (frappe/semgrep-rules): 12 findings. Fixed: `cur_frm` use (5) and a missing type hint (1).
    Left: `frappe.set_user` in the test base class (5), which tests use to act as each role; reviewed, not
    suppressed.
  - **Not verified:** the form as a non-admin user, on a phone, in Arabic and in dark mode; a real
    Payment Entry submit and cancel (the tests call the handlers and insert the entry directly); the Arabic
    print; a fresh-site test run as CI does; staging and production.
  - **Findings:** ERPNext limits a staff user who is also an employee to their own Employee record (design
    decision 7); ERPNext removes the Employee role from a user without an Employee record; a site without a
    default outgoing Email Account shows an error popup on each action (the action still succeeds).
- 2026-12-16 (roles check): Read-only role check on staging (`sabaa.akwad.qa`): see design.md Q2. Production not checked.
- 2026-12-16: Read HighClass commit `cc8b5a9` (18 files). Checked Saba `origin/develop`: no Employee
  Request, no Request Type, no General Manager or supervisor role. Wrote the design, plan and test plan.
  Branch `feat/employee-request-approval` from `develop`. Draft PR opened. **Not verified:** any data
  on the Saba sites (no access from this session).
