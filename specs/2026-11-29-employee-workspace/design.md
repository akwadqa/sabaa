# Employee Workspace: Design

**Status:** Answers received 2026-11-29 from the [questions Artifact](https://claude.ai/artifact/48ZMjjLb74XPz9gokHUjZr). Q11 (Work Accident Leave) answered on 2026-12-01.

**Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md)

## Why

HR at Saba works in the standard Employee form. That form is long, the official papers sit in a separate report, and HR cannot see which papers expire soon. HR asked for one page that shows each employee, their papers and their renewals.

The client will use a new Desk page, "Employee Workspace", for daily work. The Employee DocType stays the database behind the page. HR does not need to open the Employee form.

The approved layout is **Option D** in the design canvas: [Option D list](https://claude.ai/artifact/HCRdQt9gZwWrJ5d4eUmi7j#artboard-EmployeeDesk) and [Option D employee](https://claude.ai/artifact/HCRdQt9gZwWrJ5d4eUmi7j#artboard-EmployeeDeskRecord).

## What exists now

| Item | State |
|---|---|
| Official papers | `Employee Reference` DocType. One record per paper copy. `is_current` marks the valid copy. `previous_reference` links a renewal to the old copy. Live data: 70 QID, 19 Passport, 6 Health Insurance, 4 Driving License, 8 Sponsorship. |
| Paper fields on Employee | Removed by `remove_qid_passport_health_insurance_fields_from_employee`. Data was moved into `Employee Reference`. |
| Renewal | `make_renewal()` makes a new copy at once. There is no approval. |
| "View Official Papers" button | On Employee. Opens the `Employee References` report. |
| Expiry notifications | 4 notifications on Employee (QID, Passport, Health Insurance, Driving License), 30 days before. **They are broken.** They use fields that the removal patch deleted. |
| Employee Master Sheet | Standard print format in sabaa. |
| HR Dashboard | Standard workspace in sabaa. The `HR` and `Payroll` workspaces are in `akwad_erpnext_fixes`. |
| Vehicle | ERPNext `Vehicle`. Custom field `vehicle_type`. `fuel_type` options are Petrol, Diesel, Natural Gas, Electric. All 60 vehicles are Petrol. Employee links to Vehicle with `license_plate`. |
| Leave types | Annual, Casual, Sick, Unpaid. Two leave policies. |
| Frontend | sabaa has no Vue frontend. Desk only. |

## Decisions

The user answered the questions on 2026-11-29. Each decision names its question. Items marked **Follow-up** go in the task comment for HR to confirm (see [progress.md, Task comment](progress.md#task-comment)).

1. **Desk Page, not a Vue app (Q1).** The page is a Frappe Desk Page `employee-workspace` in module Sabaa, at `/app/employee-workspace`. Option D copies the Desk list view and the Desk form, so Desk controls and Desk CSS variables match it.
2. **One owner for paper data: `Employee Reference` (Q2).** We do not add paper number and expiry fields back on Employee. The page, the report and the notifications read the current copy of each paper from `Employee Reference`.
3. **Paper types (Q3).** The page shows six papers: QID, Passport, Health Card, Health Certificate, Insurance, Driving License. We add `Health Card` and `Health Certificate` to the `document` options. A patch renames `Health Insurance` to `Insurance` on the 6 records. Sponsorship and Contract Document stay in the options but do not show in the Official Documents table.
4. **Renewal approval with a `status` field (Q7).** `Employee Reference` gets `status`: Draft, Pending Approval, Approved, Rejected. No Frappe `Workflow`. The controller enforces the transitions. On Approve, the new copy becomes current and the old copy stops being current, in one transaction. Existing records get `Approved` by patch. One approval level: HR User submits, HR Manager approves. **Follow-up:** HR confirms the levels and signatories. If HR wants two levels, `status` gets one more state.
5. **"Correct" without approval.** HR can fix a typing mistake on a current or old copy without a new approval, as Option D shows. The change shows in the document version history (`track_changes` is on). A change to a renewal that waits for approval sends it back to level 1, so every approver approves the copy as it is (review fix, 2026-12-17).
    - Only Approve and Reject decide a renewal. A plain save, from the form or the REST API, cannot set Approved or Rejected or change `is_current`, `approval_level`, `approved_by`, `approved_on`, `rejection_reason` or `previous_reference` (review fix, 2026-12-17: before it, any user with write permission could approve).
6. **Overview fields (Q4).** New custom fields on Employee: `custom_full_name_ar` (Data) and `custom_last_vacation_entry_date` (Date). The existing `custom_return_from_vacation` field stays as it is. **Follow-up:** check with HR whether "Return From Vacation" and "Last Vacation Entry Date" are the same date. If yes, we merge them later. The other fields exist: `department`, `designation`, `nationality`, `date_of_birth`, `date_of_joining`, `cell_number`, `bank_name`, `iban`, `current_address`, emergency contact fields, `reports_to`, `company_email`, `attendance_device_id`, `custom_hfdevice`, `holiday_list`, `default_shift`, approvers, `salary_mode`, `bank_ac_no`, `payroll_cost_center`.
7. **Employee form layout (Q5).** The client uses the page, so we do not rearrange the Employee form tabs. We only add the two new fields.
8. **Vehicle (Q6).** New custom fields on Vehicle: `custom_vehicle_owner`, `custom_istimara_no`, `custom_istimara_expiry`. A Property Setter changes `fuel_type` options to `Normal` and `Premium`. There is no data patch. The 60 vehicles keep the old value `Petrol` until HR changes them. The page shows the vehicle from `Employee.license_plate` and saves vehicle fields on the Vehicle record.
   - Effect: Frappe refuses to save a Select field with a value that is not in its options. A vehicle that still has `Petrol` cannot be saved until HR picks Normal or Premium. The page shows an empty fuel type for these vehicles, so HR must pick one before Save.
   - **Follow-up:** HR sets the fuel type on the 60 vehicles.
9. **Notifications (Q8).** We delete the 4 broken Employee notifications. We add standard Notifications (module Sabaa, not fixtures):
   - `Employee Paper Expiry 60 Days` and `Employee Paper Expiry 30 Days` on `Employee Reference`, `expiry_date`, condition: current, approved, and the employee is Active.
   - `Vehicle Istimara Expiry 60 Days` and `Vehicle Istimara Expiry 30 Days` on `Vehicle`, `custom_istimara_expiry`.
   - Default recipients: role HR Manager. **Follow-up:** HR confirms the recipients.
   - A standard notification cannot be edited on a site without developer mode. To change the recipients, we change the notification JSON in sabaa, or an administrator disables it and makes a copy.
   - A notification condition cannot read the database. So `Employee Reference` keeps a copy of `employee_name` and `employee_status`. An Employee `on_update` hook updates the copy when the name or status changes.
10. **Renewal print format (Q9).** Print format `Document Renewal Form` on `Employee Reference`. Built from HR's approved format "Request for Renewal Qatar ID card". The form prints the pending new copy, or the current copy when nothing is pending. Date is the day the copy was made. From and Till are the copy's issue and expiry dates. For QID the wording is HR's text. For other papers the paper name replaces "Qatar ID card", and the QID row shows the employee's current QID. Employee ID No. is the Employee Number field, or the ERP employee ID when it is empty.
11. **Employee Master Info report (Q10).** Script Report in sabaa. One row per employee: overview fields, and the number and expiry date of each of the six papers, with a status color. No vehicle columns. Link columns open the record in a new browser tab (Frappe 15 rule). The page's "Export" uses the same query.
12. **Leave (Q11).** Patch creates Leave Type `Work Accident Leave`: paid (`is_lwp = 0`), `max_leaves_allowed` and `max_continuous_days_allowed` = 180, `include_holiday = 1` so 180 days are about six calendar months. **Follow-up:** HR confirms that holidays inside the leave count. The page Leave section is read-only: balance per leave type and leave history from approved Leave Applications. Leave Ledger, Employee Leave Balance and Employee Leave Balance Summary are standard HRMS reports. We only check them. **Q11 answer (2026-12-01):** the leave type stays outside the current leave policies. When an accident happens, HR makes a Leave Allocation of up to 180 days for that employee. The leave type refuses more than 180 days in one period. No code and no policy change. See [Work Accident Leave and the current policies](#work-accident-leave-and-the-current-policies).
13. **Permissions (Q12–Q15).**
    - Page `employee-workspace`: roles HR Manager and HR User (Q12).
    - Named users (Q13): Mr. Husein = Hussien Said (`hussien@sabagroup.net`). Mr. Ahmed Mustapha = Ahmed Mostafa (`hr@sabagroup.net`). Mr. Saad = Mohammed Saad (`msaad@sabagroup.net`).
    - HR workspace and HR Dashboard (Q14): new role `HR Dashboard Access`, given to Hussien Said and Ahmed Mostafa. HR Dashboard belongs to sabaa, so its JSON gets the role. The `HR` workspace belongs to `akwad_erpnext_fixes`. sabaa sets its roles in an `after_migrate` hook, so an update of that app does not undo the limit. No change in `akwad_erpnext_fixes`.
    - Payroll (Q15): only the Payroll workspace is limited. New role `Payroll Access`, given to Hussien Said and Mohammed Saad. The same `after_migrate` hook sets the Payroll workspace roles. Payroll DocType permissions do not change, so HR users with a payroll role can still open payroll documents by link or from the search bar.
    - Role assignment to users is site data. We do it on the site during handover, not in code.
14. **"View Official Papers" button (Q16).** We remove the button from Employee. We keep the `Employee References` report.

15. **Employee Workspace Settings (H4, H5, H6, H8; 2026-12-01).** The approvers and the reminder recipients are chosen in Desk, not fixed in code. The user asked for this after HR named the GM and the Chairman, who have no roles on production.
    - Single DocType `Employee Workspace Settings` (module Sabaa). Roles System Manager and HR Manager can edit it.
    - **Approval Levels** (child `Renewal Approval Level`): one row per level, in order. Each row has a Title (for example "General Manager") and either an Approver Role or an Approver User, not both.
    - A renewal waits at level 1 after Submit. Approve at the last level makes the copy current, as before. Approve at an earlier level moves it to the next level. Reject is allowed at any level. Only the approver of the current level can approve or reject.
    - `Employee Reference.approval_level` (Int, read-only) holds the waiting level. `approved_by` and `approved_on` keep the last approval. Earlier approvals show in the version history (`track_changes` is on).
    - An approver needs only read permission on Employee Reference: Approve and Reject check the level, then save the approval without the write check. Role `Renewal Approver` has read on it, for approvers who have no HR role (GM, Chairman), so they cannot edit the papers (review fix, 2026-12-17). Saving the settings fails when a level's role or user cannot read Employee Reference.
    - **Renewal messages (H6):** when a renewal waits at a level, the users of that level get a bell notification (and an email when their notification settings allow it). Nobody else gets one.
    - **Reminder Recipients** (child `Expiry Reminder Recipient`): roles and users. A standard Notification cannot be saved on a site without developer mode, so saving the settings, and each migrate, write these into the recipient rows of the 4 expiry notifications. Users go in as CC emails.
    - **Signatures (H5):** the Document Renewal Form prints one signature box per approval level, with its Title, below the employee's boxes.
    - A patch fills the settings when they are empty: one level "HR Manager" (role HR Manager) and the reminder role HR Manager. The behavior is the same as before until someone edits the settings. Renewals that wait now get level 1.

16. **Closing enhancements (2026-12-13).** The user asked for these after testing on staging.
    - **Photo:** the photo in the employee sidebar opens Change and Remove, as on the Employee form. Change uploads an image as a private file attached to the employee (field `image`). Remove clears the field and deletes the file. The photo saves at once, through `set_employee_image`, which checks write permission and accepts only a file attached to this employee.
    - **Letter head:** Employee Workspace Settings has **Letter Head** (section Renewal Form). A patch fills it with `Sabaa`, the default letter head that sabaa creates. Print Renewal Form passes it to the print view, and the format prints the letter head and its footer. The page prints the form in English, as Desk does (`default_print_language`), because it is HR's English letter.
    - **HR workspace:** sabaa adds the shortcuts Employee Workspace and Employee Workspace Settings to the top of the `HR` workspace after each migrate, like the workspace roles, and only when they are missing. Frappe hides the settings shortcut from users who cannot read the settings.
    - **Arabic:** `sabaa/locale/ar.po` translates every label, section, button and message of the page, the settings and Employee Reference. Words whose usual Arabic is wrong here ("Leave", "Designation", "Clear filters", "Correct", "Open", "Make", and three field labels) use the translation context `Employee Workspace`, so other screens keep their wording. The catalogue must be compiled on each server (`bench compile-po-to-mo --app sabaa --locale ar --force`). A test fails when a page string has no Arabic entry.

### Work Accident Leave and the current policies

The user asked why we cannot add the new leave type to the current policies. Staging data on 2026-11-29 gives the reason.

- The site has two submitted Leave Policies. One gives 21 days of Annual Leave, the other 30. Both also give Sick (14), Casual (3) and Unpaid (100) Leave.
- 15 employees have a submitted Leave Policy Assignment (7 and 8). The assignments made 29 Leave Allocations. These employees have 21 approved Leave Applications.
- The leave types table of a submitted Leave Policy cannot change (no allow on submit). To change it, HR must cancel and amend the policy.
- Frappe blocks the cancel while submitted assignments link to the policy, and an assignment cannot be cancelled while its allocations are submitted.
- An assignment makes its allocations once, at submit (`leaves_allocated = 1`).
- One employee can have only one submitted assignment for the same dates (`validate_policy_assignment_overlap`). A second policy only for Work Accident Leave cannot go to the 15 employees.
- A policy gives its days at assignment time. With a policy, every assigned employee shows 180 Work Accident days, with or without an accident.

**Decision (2026-12-01): option 1.** The options that were considered:

1. **HR allocates days per accident (recommended).** One Leave Allocation of up to 180 days for the injured employee. No change to policies or current data.
2. **Rebuild the current policies.** Cancel the 29 allocations, the 15 assignments and the 2 policies. Amend the policies with Work Accident Leave, then assign the 15 employees again. All their allocations are made again. The 21 approved leaves count against the new allocations, so HR must check every balance.
3. **A new policy for new assignments.** The 15 current employees keep their policy and still need option 1 until their assignment ends.

## Implementation notes

- The page code is in `sabaa/public/js/employee_workspace/`. The page entry script loads it with `frappe.require`, so each view stays in its own file.
- `akwad_frappe_fixes` collapses every page sidebar by default. The page opens its sidebar, because the filters are there. On a phone, the sidebar opens from the menu button.
- The Payroll workspace is hidden on the site (`is_hidden = 1`) for all users. The role limit is still set on it. If HR uses another payroll workspace, such as "Salary Payout", that workspace is not limited.
- Most employees on the site have no paper copies yet, so their Papers column shows "Not Recorded".

## Page behavior (Option D)

### List view

- Breadcrumb `HR / Employee Workspace`.
- Left sidebar filters: **Papers** (Expired, Due in 30 Days, Due in 60 Days, with counts) and **Department** (with counts). A second click on a filter clears it.
- Filter bar: ID, Full Name, Designation, Status (default Active), Clear filters, Nearest Expiry sort.
- Columns: Full Name, Status, Department, Designation, Nationality, QID Expiry, Passport Expiry, Papers (worst status of the six papers), ID.
- Page size 20, 100, 500. Count text "12 of 75 active employees".
- Empty state with a Clear filters button.
- Click a row to open the employee.

Paper status rule, from the expiry date and today:

| Status | Rule | Color |
|---|---|---|
| Expired | expiry < today | red |
| Due in 30 Days | today ≤ expiry ≤ today + 30 | orange |
| Due in 60 Days | today + 30 < expiry ≤ today + 60 | yellow |
| Valid | expiry > today + 60 | green |
| Pending Approval | a renewal waits for approval | blue |
| Not Recorded | no current copy | gray |

### Employee view

- Header: name, status, "Not Saved" when there are changes, ID, previous and next employee, Print Master Sheet, Save.
- Left rail: avatar, Arabic name, designation, section links. The Official Documents link shows the count of papers that need action.
- Sections in one scroll, each one can collapse: Overview, Official Documents, Document Renewal, Vehicle, Leave, Address and Contact, Attendance and Shift, Approvers, Salary.
- Save writes only the changed Employee fields in one request. The server accepts only an allow-list of fields. The server checks write permission on Employee.
- If someone else saved the employee after the page loaded, Save fails with a clear message and the page reloads the record.

### Document Renewal

- Select a paper. The panel shows its status, Print Renewal Form and Renew (or Add Copy when there is no copy).
- **Current Copy:** reference number, issue date, expiry date, receiving date, place of issue, attachment. "Update Current Copy" corrects it.
- **New Copy** (after Renew): old document number (read-only), the same fields, new attachment. "Submit for Approval" makes an `Employee Reference` in Pending Approval. The current copy stays valid until approval.
- **History:** all copies of this paper with status and approval. Approve and Reject show only for a user who can approve. "Correct" edits a row.
- Renew is disabled while a renewal for the same paper is pending.

## Out of scope

- Custody transfer and allocation. HR uses the standard Asset Movement.
- Leave Encashment Provision report.
- Changes to the Employee form layout, except the two new fields.
- Data entry for missing employee and vehicle data. HR does this after the release.

## Risks

- **Leave Policy change:** see [Work Accident Leave and the current policies](#work-accident-leave-and-the-current-policies).
- **Payroll workspace limit:** the two named users must have `Payroll Access` before the release, or they lose the Payroll workspace. The limit hides the workspace only. It does not block payroll documents.
- **HR workspace in another app:** `HR` belongs to `akwad_erpnext_fixes`. sabaa sets its roles after each migrate. If that app renames the workspace, the hook must change too.
- **Approval levels not confirmed:** if HR wants two levels, `status` gets one more state. The controller and tests change.
- **Old fuel type values:** vehicles that still have `Petrol` cannot be saved until HR picks a new value.
