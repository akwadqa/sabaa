# Employee Workspace: Implementation Plan

Steps use checkboxes (`- [ ]`). Tick each step when it is done.

**Goal:** HR uses one Desk page, "Employee Workspace" (Option D), to see employees, keep their papers up to date and renew papers with approval. Employee stays the database.

**Architecture:** A Desk Page in sabaa calls one whitelisted API module, `sabaa.sabaa.employee_workspace.api`. The API reads and writes Employee, Employee Reference, Vehicle and leave records with normal permission checks. `Employee Reference` owns all paper data and gets a `status` field for renewal approval. Notifications, the renewal print format and the Employee Master Info report read the same records.

**Tech Stack:** Frappe 15 / ERPNext 15 / HRMS 15, Python 3.10+, Desk Page JavaScript, Jinja print format.

**Spec:** [design.md](design.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md)

## Global Constraints

- App `sabaa`, module `Sabaa`, branch `feat/employee-workspace` from `develop`, checked out in `apps/sabaa`.
- Ruff config in `pyproject.toml`: tabs, double quotes, line length 110, target `py310`.
- No fixtures. Custom fields come from patches with `create_custom_fields(..., ignore_validate=True, update=True)` and `"module": "Sabaa"`. Records that must exist once (Leave Type, roles) come from patches that do nothing when the record exists.
- No Frappe `Workflow`. Renewal approval uses `Employee Reference.status` and controller rules.
- No `frappe.db.commit()` / `frappe.db.rollback()` in app code or patches.
- No `ignore_permissions=True` on paths that a user starts.
- No changes in `akwad_erpnext_fixes`, `hrms` or `erpnext` unless the user approves it (see design, decision 13).
- Tests run from `/home/work/saba-bench`: `bench --site sabaa.local run-tests --app sabaa --module <dotted module>`. Use `FrappeTestCase`.
- If the site says "Testing is disabled", stop and ask the user before `bench --site sabaa.local set-config allow_tests true`.
- After a patch, DocType JSON or print format change: `bench --site sabaa.local migrate`.
- Commits: Conventional Commits with scope `employee-workspace`. No AI co-author line.
- Run `frappe-code-review` before you mark a phase done. Update [progress.md](progress.md) at the end of each task.
- Do not start a task that waits on an open question until the user answers it. The **Waits on** line names the question.

## File Structure

| File | Responsibility |
|---|---|
| `sabaa/patches/add_employee_workspace_fields.py` | Custom fields on Employee and Vehicle, `fuel_type` Property Setter |
| `sabaa/patches/fill_employee_reference_employee_fields.py` | Copy employee name and status onto existing papers |
| `sabaa/patches/set_employee_reference_status.py` | `status = Approved` on old records, rename Health Insurance to Insurance |
| `sabaa/patches/create_work_accident_leave_type.py` | Leave Type `Work Accident Leave` |
| `sabaa/patches/create_hr_access_roles.py` | Roles `HR Dashboard Access`, `Payroll Access` |
| `sabaa/patches/delete_broken_employee_expiry_notifications.py` | Delete the 4 old notifications |
| `sabaa/patches.txt` | Register the patches |
| `sabaa/sabaa/doctype/employee_reference/employee_reference.{json,py,js}` | `status`, approval fields, transitions, approve / reject |
| `sabaa/sabaa/employee_workspace/api.py` | Whitelisted methods of the page |
| `sabaa/sabaa/employee_workspace/employee_list.py` | `EmployeeList`: rows and filter counts of the list view |
| `sabaa/sabaa/employee_workspace/employee_record.py` | `EmployeeRecord`: one employee, its sections, save, vehicle and leave |
| `sabaa/sabaa/employee_workspace/employee_papers.py` | `EmployeePapers`: current copies, history, renewal and correct |
| `sabaa/sabaa/employee_workspace/testing_records.py` | Shared test records and base test case |
| `sabaa/sabaa/employee_workspace/paper_status.py` | `PaperStatus`: status from expiry date and pending renewal |
| `sabaa/sabaa/employee_workspace/test_*.py` | API, status and permission tests |
| `sabaa/sabaa/page/employee_workspace/employee_workspace.{json,js,css}` | Desk Page record, entry script and styles |
| `sabaa/public/js/employee_workspace/{workspace,list_view,record_view,renewal_panel}.js` | Page views, loaded with `frappe.require` |
| `sabaa/sabaa/print_format/document_renewal_form/` | Renewal form with signatures |
| `sabaa/sabaa/notification/employee_paper_expiry_{60,30}_days/` | Paper expiry notifications |
| `sabaa/sabaa/notification/vehicle_istimara_expiry_{60,30}_days/` | Istimara expiry notifications |
| `sabaa/sabaa/report/employee_master_info/` | Employee Master Info script report |
| `sabaa/sabaa/workspace_access/__init__.py` | `apply_workspace_roles()`: sets the roles of the HR and Payroll workspaces after migrate |
| `sabaa/sabaa/workspace_access/test_workspace_access.py` | Tests for the workspace roles |
| `sabaa/hooks.py` | Remove the `employee_reference_button.js` entry. Add `apply_workspace_roles` to `after_migrate`. Employee `on_update` → `sync_employee_fields` |
| `specs/2026-11-29-employee-workspace/user-guide.md` | Short guide for HR |

## Phases

| Phase | Tasks | Outcome | Waits on |
|---|---|---|---|
| 1 | 1, 2, 3 | Data model: fields, paper status, renewal approval | Answered |
| 2 | 4, 5 | Workspace API with tests | Phase 1 |
| 3 | 6, 7, 8 | Desk Page: list view, employee view, renewal panel | Phase 2 |
| 4 | 9, 10 | Notifications and renewal print format | Task 10: the renewal format file from the user |
| 5 | 11, 12, 13 | Report, leave type, permissions | None. Q11 answered 2026-12-01 |
| 6 | 14, 15 | Review, staging, handover | All |

---

## Phase 1: Data model

### Task 1: Employee and Vehicle fields

- [x] Write `add_employee_workspace_fields.py`. Employee: `custom_full_name_ar` (Data, after `employee_name`), `custom_last_vacation_entry_date` (Date). Vehicle: `custom_vehicle_owner` (Data), `custom_istimara_no` (Data), `custom_istimara_expiry` (Date, `search_index = 1`). Property Setter: Vehicle `fuel_type` options `Normal\nPremium`.
- [x] Do not change the `fuel_type` values of existing vehicles (Q6). HR sets them.
- [x] Register the patch in `patches.txt` (`[post_model_sync]`).
- [x] Write tests: fields exist, Property Setter options, the patch runs twice without change, a vehicle with `Petrol` keeps its value after migrate.
- [x] Run migrate and the tests. Commit `feat(employee-workspace): add employee and vehicle fields`.

### Task 2: Paper status rule

- [x] Write `PaperStatus` in `paper_status.py`. Input: expiry date, has pending renewal, today. Output: key (`expired`, `due_30`, `due_60`, `valid`, `pending`, `not_recorded`), label, color. Rule: [design.md, Paper status rule](design.md#list-view).
- [x] Add `PaperStatus.worst(statuses)` for the Papers column.
- [x] Write tests for each boundary: expiry = today, today + 30, today + 31, today + 60, today + 61, empty date, pending.
- [x] Commit `feat(employee-workspace): add paper status rule`.

### Task 3: Renewal approval on Employee Reference

- [x] Add to `employee_reference.json`: `status` (Select: Draft, Pending Approval, Approved, Rejected, default Draft, in list view and standard filter), `approved_by` (Link User, read-only), `approved_on` (Datetime, read-only), `rejection_reason` (Small Text). Add `Health Card`, `Health Certificate` and `Insurance` to `document`. Add an index on `(employee, document, is_current)` if the list query needs it.
- [x] Controller: allowed transitions Draft → Pending Approval, Pending Approval → Approved / Rejected. Raise `InvalidReferenceTransitionError` with `frappe.throw` on any other change.
- [x] Controller: only one Pending Approval copy per employee and paper. Raise `DuplicatePendingRenewalError`.
- [x] `approve()`: check the approver role, lock the current copy with `for_update=True`, set it `is_current = 0`, set the new copy `is_current = 1`, `status = Approved`, `approved_by`, `approved_on`.
- [x] `reject(reason)`: check the role, set `Rejected` and the reason. The current copy does not change.
- [x] Change `make_renewal()`: the new copy starts in Draft, and the old copy stays current.
- [x] Write `set_employee_reference_status.py`: old records get `Approved`. Rename `Health Insurance` to `Insurance` (per Q3).
- [x] Write tests: each allowed and each refused transition, approve swaps `is_current`, reject keeps the current copy, two pending renewals are refused, a user without the approver role cannot approve, the patch runs twice without change.
- [x] Run migrate and the tests. Run `frappe-code-review`. Commit `feat(employee-workspace): add renewal approval to employee reference`.

## Phase 2: Workspace API

### Task 4: List and employee read API

- [x] Write `EmployeeWorkspace` in `employee_workspace/__init__.py` with whitelisted wrappers:
  - `get_employees(filters, sort, page_length, start)`: rows for the list view, counts for the Papers and Department filters, total count. Uses `frappe.get_list` so user permissions apply. Gets the current copies of the six papers in one query, not one query per employee.
  - `get_employee(name)`: all section values, the six papers with status, the vehicle, leave balances and leave history, `modified` for the save check.
  - `get_paper_history(employee, document)`: all copies of one paper, newest first.
- [x] Leave balance: use HRMS `get_leave_balance_on` / `get_leave_details`. Leave history: approved Leave Applications.
- [x] Write tests: filters, counts, the worst-paper filter, an employee with no papers, a user with a User Permission on one department sees only that department.
- [x] Commit `feat(employee-workspace): add list and employee read api`.

### Task 5: Write API

- [x] `save_employee(name, values, modified)`: allow-list of Employee fields from the design. Refuse unknown fields with `frappe.throw`. Compare `modified` and raise `frappe.TimestampMismatchError` when the record changed. Save with `doc.save()` so validations and permissions run.
- [x] `save_vehicle(vehicle, values)`: allow-list `custom_vehicle_owner`, `custom_istimara_no`, `custom_istimara_expiry`, `fuel_type`. A vehicle with an old fuel type (`Petrol`) fails Frappe's Select check. Show that error as "Pick a fuel type (Normal or Premium) before you save".
- [x] `submit_renewal(employee, document, values)`: new `Employee Reference` in Pending Approval, linked to the current copy. Attachment uses the standard file upload.
- [x] `correct_paper(reference, values)`: allow-list of copy fields. No status change.
- [x] `approve_renewal(reference)` and `reject_renewal(reference, reason)`: call the controller methods.
- [x] Write tests: save writes only allowed fields, an unknown field is refused, a vehicle with `Petrol` and no new fuel type is refused with the clear message, a stale `modified` is refused, an HR User without write permission is refused, submit then approve updates the paper status, correct keeps the status.
- [x] Run `frappe-code-review`. Commit `feat(employee-workspace): add write api`.

## Phase 3: Desk Page

Read `frontend-desk.md` in `frappe-app-dev` before this phase. Use Desk controls (`frappe.ui.form.make_control`) and Desk CSS variables. Follow the Option D layout.

### Task 6: Page shell and list view

- [x] Make the Page `employee-workspace` (module Sabaa, title "Employee Workspace", roles HR Manager and HR User).
- [x] List view: sidebar filters, filter bar, table, page size, count text, empty state, Nearest Expiry sort, Export (calls the Employee Master Info report export).
- [x] Keep filters in the URL query string so a refresh and the browser Back button keep them.
- [x] Add a link to the page on the HR Dashboard workspace.
- [x] Commit `feat(employee-workspace): add page and list view`.

### Task 7: Employee view

- [x] Header with previous / next, Print Master Sheet, Save and the "Not Saved" pill.
- [x] Left rail with section links and the papers badge.
- [x] Sections: Overview, Vehicle (fuel type shows empty when the stored value is not Normal or Premium), Leave (read-only), Address and Contact, Attendance and Shift, Approvers, Salary. Link fields use Desk Link controls with search.
- [x] Ask before leaving the employee with unsaved changes.
- [x] Show the server error message in the page when Save fails. Reload the record after a timestamp error.
- [x] Remove `"Employee": "public/js/overrides/employee_reference_button.js"` from `hooks.py` and delete the file (per Q16).
- [x] Commit `feat(employee-workspace): add employee view`.

### Task 8: Official Documents and Document Renewal

- [x] Official Documents table: six papers, number, issue date, expiry date, status, "Renew or edit".
- [x] Renewal panel: paper select, Current Copy with Update, New Copy with Submit for Approval, History with Approve, Reject (asks for a reason) and Correct.
- [x] Hide Approve and Reject for users who cannot approve. The server still checks.
- [x] Disable Renew while a renewal is pending.
- [x] Manual browser check of the full flow with an HR User and an HR Manager. Record the result in progress.md.
- [x] Run `frappe-code-review` on Phase 3. Commit `feat(employee-workspace): add document renewal panel`.

## Phase 4: Notifications and print format

### Task 9: Expiry notifications

- [x] Write `delete_broken_employee_expiry_notifications.py`. Delete the 4 notifications and remove their folders from `sabaa/sabaa/notification/`.
- [x] Add the 4 new standard notifications from design decision 9. Recipients: role HR Manager (default until HR confirms). Subject and message name the employee or vehicle, the paper and the expiry date.
- [x] Write tests: a current approved copy that expires in 60 and in 30 days sends; a superseded copy, a pending copy and an employee who left do not send. Same for Vehicle.
- [x] Commit `feat(employee-workspace): replace employee paper expiry notifications`.

### Task 10: Document Renewal Form

**Waits on:** nothing. The user shared HR's approved format (Request for Renewal Qatar ID card) on 2026-11-30.

- [x] Print format `Document Renewal Form` on `Employee Reference`, built from the shared format. It shows the request date, the paper number, the From and Till dates of the printed copy, and the employee's name, nationality, QID and employee number, with thumb, signature and date boxes.
- [x] Link "Print Renewal Form" on the page to this format. It prints the pending new copy, or the current copy when nothing is pending.
- [x] Test: the format renders for a pending and an approved copy.
- [x] Commit `feat(employee-workspace): add document renewal print format`.

## Phase 5: Report, leave, permissions

### Task 11: Employee Master Info report

- [x] Script Report `Employee Master Info`, ref DocType Employee, roles HR Manager and HR User. Filters: Company, Department, Designation, Status, Paper Status.
- [x] Columns: ID, Full Name, Arabic Name, Department, Designation, Nationality, Mobile, Date of Birth, Date of Joining, Last Vacation Entry Date, Bank, IBAN, and number + expiry for each of the six papers. No vehicle columns (Q10).
- [x] Link columns open in a new browser tab (Frappe 15 rule, global CLAUDE.md 11.3).
- [x] Tests: filters and one paper column.
- [x] Commit `feat(employee-workspace): add employee master info report`.

### Task 12: Work Accident Leave

**Q11 answer (2026-12-01):** option 1. The leave type stays outside the current policies. HR allocates the days by hand after an accident.

- [x] Write `create_work_accident_leave_type.py`: `is_lwp = 0`, `max_continuous_days_allowed = 180`, other values per Q11. No change when it exists.
- [x] Leave Policy steps per Q11: none. No policy change. A manual Leave Allocation of 180 days works on sabaa.local, and 200 days is refused (checked 2026-12-01, rolled back).
- [x] Add the manual allocation steps to user-guide.md.
- [x] Check Leave Ledger, Employee Leave Balance and Employee Leave Balance Summary with the new type. Record the result in progress.md.
- [x] Commit `feat(employee-workspace): add work accident leave type`.

### Task 13: Permissions

- [x] Write `create_hr_access_roles.py`: roles `HR Dashboard Access` and `Payroll Access` (desk access on). No change when they exist.
- [x] HR Dashboard workspace JSON (sabaa): roles `HR Dashboard Access`.
- [x] Write `apply_workspace_roles()` in `sabaa/sabaa/workspace_access/__init__.py`. It sets the roles of workspace `HR` to `HR Dashboard Access` and of workspace `Payroll` to `Payroll Access`. It skips a workspace that does not exist and changes nothing when the roles are already right.
- [x] Add it to `after_migrate` in `hooks.py`, after `sync_custom_html_blocks`. It runs after `akwad_erpnext_fixes` syncs its workspaces, so its roles win.
- [x] Do not change payroll DocType permissions (Q15). **Reversed on 2026-11-29**, see Task 13b.
- [x] Write the handover checklist in user-guide.md: give `HR Dashboard Access` to Hussien Said and Ahmed Mostafa, and `Payroll Access` to Hussien Said and Mohammed Saad, before the release.
- [x] Tests: after `apply_workspace_roles()` the HR and Payroll workspaces have only the new role, a second run changes nothing, and a user without the role does not get the workspace in the sidebar.
- [x] Run `frappe-code-review`. Commit `feat(employee-workspace): restrict hr dashboard and payroll workspaces`.

### Task 13b: Payroll record permissions

The user corrected Q15 on 2026-11-29: "Payroll: Mr. Husein and Mr. Saad only" means payroll record permissions, not only the Payroll workspace. The requirement is clear: only those two users.

- [x] `sabaa/sabaa/payroll_access/__init__.py`: for each non-child Payroll DocType except Payroll Settings, copy the standard rules to Custom DocPerm when the DocType has none (other roles keep their rights), remove the rules of `HR Manager`, `HR User` and `System Manager`, and add one `Payroll Access` rule per permlevel with the combined rights. `Employee` and `Employee Self Service` rules stay (own salary slip).
- [x] Patch `limit_payroll_records_to_payroll_access`, after `create_hr_access_roles`. It runs once, so later admin changes are kept.
- [x] Payroll reports need no change: all of them read Salary Slip or Payroll Entry and check its report permission.
- [x] Tests (5): HR roles cannot read payroll records, Payroll Access can, the Employee rule on Salary Slip stays, Payroll Settings stays with System Manager, a new HR rule moves with its rights, a second run changes nothing. The rule-move test fails when the function does nothing.
- [ ] Before the release: give `Payroll Access` to Hussien Said and Mohammed Saad, or they lose payroll access too.

## Phase 7: Employee Workspace Settings (design decision 15)

### Task 16: Settings DocTypes and defaults

- [x] Child DocTypes `Renewal Approval Level` (title, approver_role, approver_user) and `Expiry Reminder Recipient` (role, user).
- [x] Single DocType `Employee Workspace Settings` with `approval_levels` and `reminder_recipients`. Validate: at least one level, one of role or user per row, the approver can read Employee Reference.
- [x] Role `Renewal Approver` with read on Employee Reference (write removed by the review fix, 2026-12-17).
- [x] Patch `set_employee_workspace_settings`: role, default level and reminder role when empty, `approval_level = 1` on waiting renewals.

### Task 17: Approval levels

- [x] `Employee Reference.approval_level`. Submit sets level 1. Approve moves to the next level or makes the copy current at the last level. Only the current level's approver can approve or reject.
- [x] Bell notification to the users of the waiting level.
- [x] Page history and Desk form show Approve and Reject only to the current level's approver, and show which level waits.
- [x] Tests: three levels in order, wrong approver refused, user-level approver, reject at level 2, notification to the next level, settings validation, one default level works as before.

### Task 18: Reminder recipients and signatures

- [x] Write the reminder recipients into the 4 expiry notifications on settings save and after migrate.
- [x] Renewal form: one signature box per approval level.
- [x] Tests: recipients written, form shows the level titles.
- [x] Run `frappe-code-review`. Commit. Update user-guide.md.

## Phase 6: Release

### Task 14: Branch review and staging

- [x] Run Ruff and all sabaa tests for the changed modules. Record the results.
- [x] Run `frappe-code-review` on the full branch.
- [x] Deploy to staging (see `akwad-staging-deploy`). Drafts on 2026-11-29 and 2026-11-30. Migrate and restart are run by hand.
- [ ] Test end to end on staging with an HR User and an HR Manager.

### Task 15: Handover

- [x] Write `user-guide.md`: open the page, filter, edit, renew, approve, print, report.
- [ ] Give HR the list of missing employee and vehicle data from the Employee Master Info report.
- [x] Open a draft PR to `develop`: [#12](https://github.com/akwadqa/sabaa/pull/12).
