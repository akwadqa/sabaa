# Employee Request: Design

**Status:** Questions answered 2026-12-16. Q2 answered 2026-12-17 by the business: the approval follows the employee documents approval flow (decision 0). Built in this PR. On 2026-12-27 the configurable levels were replaced by four fixed steps (decision 10).

**Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md)

## Why

Employees, supervisors and HR at Saba need one place to ask for things (a cash advance, a letter, a
certificate) and to see who approved. The same feature already runs in the HighClass app. Saba gets the
same flow so both clients work the same way.

Source: highclass commit [`cc8b5a9`](https://github.com/akwadqa/highclass/commit/cc8b5a9004c4127c08c047e271f17d2104a433e0)
(PR #32, "Employee Request cash advance and approval flow"). It changes 18 files (+1495 / -69).

## What the HighClass feature does

1. **Approval flow in code, no Frappe Workflow.** One read-only `status` field:
   `Draft → Pending HR Review → Pending Accounts Review → Pending GM Approval → Approved → Paid`, plus
   `Cancelled`.
2. **Actions, not a free status.** The server sends the actions the current user may take at the current
   step (`onload`). Buttons call `apply_action`: *Send for HR Review*, *Approve*, *Send for GM Approval*,
   *Reject*. Only `apply_action` moves the status.
3. **Reject** needs a reason, returns the request to Draft and clears the signatures.
4. **Submit on approval.** The General Manager's Approve submits the document. The Submit button is
   hidden and `before_submit` refuses any other path.
5. **One comment per party**, locked to the party's step and role (supervisor, HR, finance manager,
   general manager). Request fields lock once the request leaves Draft.
6. **Signatures.** Each step stores who and when (`sent_by/on`, `hr_approved_by/on`,
   `accounts_approved_by/on`, `gm_approved_by/on`). The print format shows them. Only `apply_action` sets
   the signatures and the rejection reason, and only the Payment Entry handlers set `payment_entry`: a plain
   save, from the form or the REST API, cannot change them (review fix, 2026-12-17: before it, any user with
   write permission could fill in another party's signature).
7. **Employees see only their own requests** (`permission_query_conditions` and `has_permission`).
   Staff roles see all. An employee can only create a request for themselves.
8. **Cash advance.**
   - `last_cash_advance`: the latest Cash Advance paid to the employee in the 3 months before the request
     date. Calculated on save, and shown live in the form.
   - Custom field `custom_employee_request` on Payment Entry, and a **Create > Payment Entry** button on an
     approved Cash Advance for Accounts users.
   - Payment Entry `on_submit` sets the request to `Paid` (and stores the Payment Entry and amount);
     `on_cancel` sets it back to `Approved`. A request that is not `Approved` cannot be paid.
   - Cancelling a request is refused while its Payment Entry is submitted.
9. **Notifications** (bell and email), each in the user's own language (Arabic or English):
   *Action Required* to the next step's role users, *Approved*, *Rejected* (requester side and earlier
   signers), *Paid*. The actor is never notified. A notification failure is logged and never undoes the
   approval.
10. **Print formats:** `Employee Request` (English, with signatures) and `Employee Request Form`.
11. **List view** shows the step as the indicator (colour per status, "Rejected" for a returned draft).
12. **Patches** to move old data to the new model (see below).

## What Saba has now

| Item | State (checked in `origin/develop`, 2026-12-16) |
|---|---|
| `Employee Request` DocType | **Does not exist** in sabaa or in the other Saba apps. HighClass changed an existing one; Saba needs it created. |
| `Request Type` DocType | **Does not exist.** In HighClass it is a DocType with one field, `request_type`. |
| Employee custom fields | The QID and passport fields were removed from Employee. Papers live in `Employee Reference` (current copy per type). `Employee.employee_number`, `nationality`, `designation`, `department`, `date_of_joining` exist. |
| Roles | HR Manager, HR User, Accounts Manager, Accounts User and Employee are standard. **`General Manager` is not standard, and the employee-workspace design says the GM and Chairman have no roles on production.** No supervisor role exists. |
| Approver pattern | `Employee Workspace Settings` already lets HR choose approval levels by role or user, and approvers get a role with write access (`Renewal Approver`). |
| Patch and permission style | Patches in `sabaa/patches` registered in `patches.txt` (`[pre_model_sync]` / `[post_model_sync]`); no fixtures; Frappe 15, Python 3.10. |
| Translations | `sabaa/locale/ar.po`, compiled per server. |
| Delivery | PRs target `develop`; PR title must be a Conventional Commit; `develop` releases through semantic-release. |

## What changes in Saba

Same feature, built new. Differences from HighClass are in **bold**.

### New files

| File | Responsibility |
|---|---|
| `sabaa/sabaa/doctype/request_type/` | `Request Type` DocType (name = the type). **New in Saba.** |
| `sabaa/sabaa/doctype/employee_request/employee_request.json` | The whole DocType: the base fields HighClass already had (type, employee, date, details, four comments, employee info copies) **plus** the flow fields. Submittable, `title_field = name_of_employee`. **Permissions in the JSON, not by patch.** |
| `.../employee_request/employee_request.py` | Controller `EmployeeRequest`: `onload`, `validate`, `before_submit`, `on_cancel`, `apply_action`. **The flow is split into small functions (the HighClass `apply_action` is about 40 lines).** |
| `.../employee_request/approval_flow.py` | **New.** The `STEPS` map, the constants and the pure role/step rules, so the controller stays short and the rules are testable on their own. |
| `.../employee_request/cash_advance.py` | **New.** `get_last_cash_advance_amount`, the whitelisted `get_last_cash_advance`, and the Payment Entry handlers. **Query Builder, not raw SQL.** |
| `.../employee_request/permissions.py` | **New.** `get_permission_query_conditions` and `has_permission`. **Returns an explicit bool, never `None`.** |
| `.../employee_request/employee_request_notifications.py` | As HighClass. **Recipients are read from current access at send time.** |
| `.../employee_request/employee_request.js`, `employee_request_list.js` | Form buttons, field locks, list indicator. |
| `sabaa/sabaa/print_format/employee_request/`, `employee_request_form/` | The two print formats. **The QID comes from the employee's current `Employee Reference`, because Saba has no QID field on Employee.** |
| `sabaa/patches/add_employee_request_field_to_payment_entry.py` | Custom field `custom_employee_request` on Payment Entry, `"module": "Sabaa"`. |
| `sabaa/patches/create_employee_request_roles.py` | Roles the flow needs that do not exist (see Questions Q2). |
| `sabaa/locale/ar.po` | Arabic for every new label, message and button. |

### Changed files

| File | Change |
|---|---|
| `sabaa/hooks.py` | `permission_query_conditions` and `has_permission` for Employee Request. Payment Entry `on_submit` and `on_cancel` handlers, as dotted paths. |
| `sabaa/patches.txt` | The new patches. |
| `sabaa/sabaa/workspace_access/__init__.py` | Add an Employee Request shortcut to the HR workspace (only if the owner wants it, Q7). |

### Not copied

- **The data patches** `submit_approved_employee_requests`, `move_employee_requests_to_approval_steps`,
  `set_employee_request_permissions`, `set_employee_request_flow_permissions`. They convert HighClass's
  old data and permissions. Saba has no Employee Requests, so there is nothing to convert. If the Saba
  site already holds requests (Q1), we write one patch for that data instead.
- `workflow_state` field and the old `Employee request` Workflow. Saba never had them.

## Decisions

0. **Superseded on 2026-12-27 by decision 10.** **The approval follows the employee documents approval flow** (business answer to Q2, 2026-12-17:
   "Please the same employee documents approval flow"). It replaces the fixed HighClass steps of
   decision 1 and the "What the HighClass feature does" items 1-6 and 11.
   - HR sets the levels in **Employee Workspace Settings → Employee Request Approval**: one row per level,
     in order, each with a Title and an Approver Role or an Approver User, as for renewals (same child
     DocType, `Renewal Approval Level`). A patch starts it with the renewal levels.
   - Statuses: Draft → Pending Approval (level 1 … last) → Approved → Paid, plus Rejected and Cancelled.
     `approval_level` holds the waiting level.
   - **Send for Approval** (the employee for their own request, or HR) starts level 1. **Approve** by the
     waiting level's approver adds a row to the **Approvals** table (level, title, approver, date, optional
     comment) and moves to the next level; at the last level it approves and submits the request.
     **Reject** at any level needs a reason and ends the request as Rejected, as for renewals.
   - Approvers act through the flow with read permission only. A user approver with no HR or Accounts
     role gets the `Employee Request Approver` role (read, print). The approvers of every level read
     every request; only HR and Accounts edit other employees' requests.
   - Only the flow changes the status, the level, the Approvals rows, the sender, the rejection reason
     and the payment link. The print shows a signature and the comment of each approved level.
   - Notifications: the waiting level's approvers get "Action Required"; after the last level, the
     requester is told it is approved and Accounts is asked to pay it; a rejection tells the requester and
     the earlier approvers.
1. ~~**Same flow as HighClass.** Same steps, same actions, same signatures. The owner asked for "the same
   feature". (Owner, 2026-12-16, in the request.)~~ Superseded on 2026-12-17 by decision 0.
2. **No Frappe Workflow.** Matches the Employee Reference decision and the Akwad standard. Status moves
   only through `apply_action`.
3. **Standards fixes over a straight copy.** Raw SQL becomes Query Builder, permission hooks return a
   bool, `ignore_permissions` is kept only inside `apply_action` after the role check, with a comment
   naming that check, and functions stay short. (Akwad standards; no change to behaviour.)
4. **Frappe 15 behaviour is checked, not assumed.** Verified on the bench (2026-12-16): Frappe 15.130.1,
   ERPNext 15.129.0, HRMS 15.64.12. The calls the port uses (`create_custom_fields`,
   `make_notification_logs`, `frappe.sendmail`, `get_url_to_form`, Query Builder `between` and
   `orderby`) run in the tests. HighClass's Frappe version is still unchecked, so a behaviour that
   differs between the two apps shows up in Saba's tests, not in a comparison.
5. **Verified in the Frappe source:** a `has_permission` hook can only deny. A `True` never grants
   access, so DocPerm still decides who may read, write or create. The hook returns `True` or `False`.
6. **Names.** Requests are named `EMP-REQ-26-00001` (format `EMP-REQ-{YY}-{#####}`), so the print and the
   messages show a readable number. HighClass used random names. The `project` field is not copied:
   nothing in the flow uses it.
7. **Staff who are also employees.** ERPNext adds a User Permission on each employee's own Employee
   record. A staff user (HR, Accounts) with an Employee record is then limited to their own record when
   they pick the employee of a request. This is standard Frappe behaviour and the site decides it (HR
   Settings, or removing the User Permission). The app does not override it. The tests remove the User
   Permission of their staff users.
8. **Email.** Notifications queue an email after the bell notification. A site with no default outgoing
   Email Account logs an "Employee Request notification failed" error and still approves the request.
   Staging and production need that account (it exists on a working site).
9. **Request Type status** (Afnan, 2026-12-17). A Request Type has a `status` of Active or Disabled; a new
   type is Active. The request's Request Type field offers only active types (`link_filters`, verified in
   the Frappe v15 source), and the server refuses a disabled type on a new request or a type change, so the
   API and open forms follow the same rule. A request that already has the type keeps it and goes on
   through the flow.
10. **Four fixed approval steps** (Afnan, 2026-12-27). The configurable levels, their settings section and
    the `Employee Request Approver` role are removed.

    | Status | Who acts (role) | Action |
    |---|---|---|
    | Draft | The employee (own request), HR Manager or HR User | Send for Approval |
    | Pending HR Review | HR Manager | Approve |
    | Pending Accounts Review | Accounts Manager | Approve |
    | Pending DGM Submission | PO Approver - DGM | Submit to GM |
    | Pending GM Approval | PO Approver - GM | Approve (approves and submits the document) |

    - Each of the four can also Reject with a reason, which ends the request as Rejected.
    - "DGM to submit" is read as: the DGM sends the request to the GM. The document is submitted by the
      GM's approval.
    - The two PO Approver roles read and print every Employee Request. They act through the flow and have
      no write permission.
    - A request that waited at an old level starts again at HR Review, without the old approvals (patch
      `move_employee_requests_to_fixed_steps`).

## Questions

Owner's answer (2026-12-16): as recommended for every question except Q2. Each recommendation below is now the decision, except Q2.

1. **Does an Employee Request already exist on the Saba site (staging or production)?**
   Recommended: no. If yes, send the count and the old statuses and we add a data patch. We do not
   touch site data without approval.
2. **Which Saba roles replace the HighClass roles that Saba does not have?** (Owner, 2026-12-16: not
   decided here. The owner is asked in a comment on the PR, and the answer is recorded here.)
   - Standard roles the flow uses and Saba has: `HR Manager`, `HR User`, `Accounts Manager`,
     `Accounts User`, `Employee`, `System Manager`.
   - HighClass roles with no Saba equivalent known to us: `General Manager`, and the supervisor roles
     `HighClass Contract Managment` and `Service Order management`.
   - Checked on staging (read-only, 2026-12-16): no `General Manager` role (only `PO Approver - GM` and
     `PO Approver - DGM`, for purchase orders). No HR supervisor role. `Sales Supervisor` (20 users) and
     `Supervisor Workspsce` (15 users) exist and look like sales roles. `Employee Request` and
     `Request Type` do not exist on staging (production not checked).
   - **Answered 2026-12-17** (business, through the owner): "Please the same employee documents approval
     flow". No supervisor or General Manager role is created: HR picks a role or a user for each level
     (decision 0).

3. **Which request types does Saba need?** HighClass has `Cash Advance` as a special type (it drives
   the Payment Entry link and the last advance). Recommended: ship `Request Type` as an empty DocType
   plus `Cash Advance`, and HR adds the rest in Desk.
4. **Is the Accounts step the same?** Accounts Manager sends to the GM (does not approve), Accounts
   User and Manager can create the Payment Entry. Recommended: same as HighClass.
5. **Who can send for HR review?** HighClass: the employee for their own request, any supervisor or
   HR user for anyone. Recommended: same.
6. **Print formats.** Do we copy both (`Employee Request` and `Employee Request Form`)? The second is
   the older form that HighClass kept. Recommended: copy only `Employee Request` (English, with
   signatures) and add an Arabic title line; skip `Employee Request Form`, which prints the status
   from the removed `workflow_state` and the QID from fields Saba does not have.
7. **Shortcut.** Add "Employee Request" to the HR workspace? Recommended: yes, same place as the
   Employee Workspace shortcuts.
8. **Notification language and recipients.** Same as HighClass: Arabic users get Arabic. Recommended:
   same.

## Risks

| Risk | Handling |
|---|---|
| A Payment Entry hook that raises blocks the payment. HighClass raises on purpose when the request is not `Approved`. | Same. The error text is translated. Tested. |
| `has_permission` returning `None` is treated as deny in newer Frappe. | The hook returns `True` or `False` only. |
| Users who have no Employee record cannot create requests. | The error says so ("create requests for yourself only"). Tested. |
| Role names differ from HighClass (`Technical Engineer`, `Project Manager`, `HighClass Contract Managment`). | Saba roles are chosen in Q2. No HighClass role name is copied. |
| Open Employee Request tabs after the release. | Additive only. A new DocType has no older frontend. |
