# Employee Request: Progress

**Next step:** The owner tests the four steps on sabaa.akwad.qa.

## Log

- 2026-12-27 (print signatures): two signatures per row, so the GM's no longer runs off the page. `staging`
  at 69d1f2a is live on sabaa.akwad.qa (print format imported, cache cleared; backup
  `20261227_093733-sabaa_akwad_qa-partial-database.sql.gz`). **Verified:** the stored format renders a PDF
  on the server and ping answers 200; the layout was checked with dummy data before the deploy.
- 2026-12-27 (staging deploy): `staging` at 6be2b27 is live on sabaa.akwad.qa. Partial backup first:
  `20261227_090729-sabaa_akwad_qa-partial-database.sql.gz`. App-only sync, the new patch, `after_migrate`,
  Arabic catalogue, cache cleared, web and workers restarted. **Verified:** one waiting request is now
  Pending HR Review, the old role and settings section are gone, the DGM and GM roles read only, ping 200.
  The DGM and GM users are not limited by an Employee User Permission. Uncommitted Request Type and HR
  Dashboard changes on the server were left as they were.
- 2026-12-27 (fixed steps, design decision 10): HR Manager, Accounts Manager, DGM (`PO Approver - DGM`,
  Submit to GM), then GM (`PO Approver - GM`). The configurable levels are removed.
  - **Verified on sabaa.localhost:** migrate runs the new patch; the Employee Request tests pass (flow 17,
    access 11, cash advance 15, notifications 9, translations 2, request type 5, patch 1), with the settings
    (9) and Employee Reference (11) tests. Browser (desktop, English): the DGM submitted to the GM and the
    GM approved, each as a user with only that role.
  - **Not verified:** Arabic, dark mode and phone in the browser; the print format with the four
    signatures; a fresh-site run; staging. On staging, check that the DGM and GM can open another
    employee's request: ERPNext's User Permission on their own Employee record would stop them
    (design decision 7).
- 2026-12-17 (request type status): Request Type has a Status, Active or Disabled (design decision 9). Only
  active types are offered on a request, and the server refuses a disabled type on a new request. Existing
  requests keep their type. Existing types become Active through the column default (checked on
  sabaa.localhost). **Verified:** 5 new tests, and all Employee Request tests pass (flow 19, levels 4,
  access 11, cash advance 15, notifications 9, translations 2); `search_link` with the field's filter
  leaves out a disabled type. Deployed to sabaa.akwad.qa at staging 6377612 (backup
  `20261217_181156-sabaa_akwad_qa-partial-database.sql.gz`); the one type there, Cash Advance, is Active.
- 2026-12-17 (staging deploy): `staging` at f9cb724 is live on sabaa.akwad.qa. The deploy also took a
  UOM fix from another branch live. App-only sync: both patches ran, and the request levels were copied from the
  renewal levels (Deputy Manager, then HR manager). The approver role has read access only. `ping` answers
  200 and the web log shows no new errors. A partial backup was taken first
  (`20261217_172606-sabaa_akwad_qa-partial-database.sql.gz`).
- 2026-12-17 (approval levels): Rebuilt the approval on the employee documents model (design decision 0,
  the business answer to Q2). HR sets the levels in Employee Workspace Settings (role or user per level);
  the request passes them in order; the last level approves and submits it; Reject ends it as Rejected.
  New: `Employee Request Approval` child table (one row per approved level, with an optional comment),
  `approval_level`, role `Employee Request Approver` (read), patches `create_employee_request_approver_role`
  and `set_employee_request_approval_levels` (levels from the renewal levels; requests waiting at an old
  step move to level 1). Removed: the fixed HR, Accounts and GM steps, their comment and signature fields,
  and the provisional `Sales Supervisor` and `General Manager` roles.
  - **Verified on sabaa.localhost:** 59 Employee Request tests pass (flow 19, levels 4, access 11, cash
    advance 15, notifications 9, translations 2), with the settings, reference and workspace translation
    tests. Browser: a General Manager user with only the approver role saw "Waiting for General Manager.",
    a read-only form, approved with a comment, and the request was approved and submitted; the print shows
    a signature and a comment per level. Found and fixed during the check: a level approver who also has the
    Employee role could edit other employees' drafts.
  - **Not verified:** Arabic and dark mode in the browser.
- 2026-12-17 (review fix): A review of the employee documents approval found that a plain save could
  bypass the approval (fixed separately on `fix/employee-reference-approval`). The same check here found one
  gap: any user with write permission (HR, Accounts Manager, an employee on their own draft) could fill in
  another party's signature, the rejection reason or `payment_entry` with a plain save. Now only
  `apply_action` and the Payment Entry handlers change them (design decision 6). The other two gaps found
  there do not apply: request fields already lock after Draft, and the supervisor and General Manager
  already act without write permission. 5 new tests, the 4 regression tests shown to fail before the fix;
  all 56 Employee Request tests pass on sabaa.localhost.

- 2026-12-16 (staging): New long-lived branch `staging` = `develop` + the feature branches under evaluation
  (owner's decision, 2026-12-16). Staging (`sabaa.akwad.qa`) now runs it. Each new feature branch is merged
  into `staging` and deployed; `develop` keeps only approved work. Checked first: the employee workspace,
  promotion limits, company documents and warehouse stock PRs are all merged into `develop` (squash), and
  staging differed from `develop` in 14 small files only, so `staging` starts from `develop`.
  - Deployed `b486fda` (merge of this branch). Backup first: `20261216_125359-sabaa_akwad_qa-partial-database.sql.gz`
    (Payment Entry, Custom Field, Workspace, Workspace Shortcut, Patch Log, Role, DocPerm tables). App-only
    sync, the 2 patches ran, after_migrate hooks, Arabic catalogue compiled, cache cleared, web and workers
    restarted.
  - The old checkout branch `feat/employee-workspace-promotion-limits` (147 local commits, never pushed) stays
    on the server. One local change stays too: `hr_dashboard.json` deleted in the working tree.
  - **Verified:** server HEAD is `b486fda`, `/api/method/ping` answers 200, the new tables, column, Cash
    Advance type, HR shortcut and permissions exist, the modules import, web and workers run.
  - **On staging:** no default outgoing Email Account (every action shows an error popup; the bell
    notifications work). No `General Manager` role exists and `Sales Supervisor` has no permission on the
    DocType, so only Administrator and System Manager can act at the supervisor and GM steps.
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
