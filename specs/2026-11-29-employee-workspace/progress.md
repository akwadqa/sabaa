# Employee Workspace: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md)

Branch: `feat/employee-workspace` from `develop`.

## Status

| Phase | Status | Notes |
|---|---|---|
| 1. Data model | Done | |
| 2. Workspace API | Done | |
| 3. Desk Page | Done | Browser check done on sabaa.local, see below |
| 4. Notifications and print format | Done | Task 10 built from HR's format on 2026-11-30 |
| 5. Report, leave, permissions | Done | Tasks 11, 12, 13 and 13b done. Q11 answered 2026-12-01 |
| 8. Closing enhancements | Done | Photo, renewal form letter head, HR workspace shortcuts, Arabic. Not yet on staging |
| 6. Release | Started | Deployed to staging as a draft on 2026-11-29 and 2026-11-30. Migrate and restart for the 2026-11-30 deploy, and the staging test, are open. Draft PR #12 |

## Answers

The questions are in the [questions Artifact](https://claude.ai/artifact/48ZMjjLb74XPz9gokHUjZr). Answers read on 2026-11-29.

| # | Question | Answer |
|---|---|---|
| Q1 | Desk Page or Vue app | Desk Page |
| Q2 | Paper data stays in Employee Reference | Employee Reference only |
| Q3 | Paper types and Health Insurance rename | Add Health Card and Health Certificate. Rename Health Insurance to Insurance |
| Q4 | Last Vacation Entry Date = Return From Vacation | New field `custom_last_vacation_entry_date`. Follow-up: is it the same as Return From Vacation? |
| Q5 | Employee form layout | Leave the Employee form. Add only the new fields |
| Q6 | Fuel type mapping | Options Normal and Premium only. No data patch. Follow-up: HR sets the 60 vehicles |
| Q7 | Approval levels (HR) | One level: HR Manager approves. Follow-up: HR confirms |
| Q8 | Notification recipients (HR) | Default role HR Manager. Follow-up: HR confirms recipients |
| Q9 | Renewal print format (HR) | Shared on 2026-11-30: "Request for Renewal Qatar ID card". Task 10 |
| Q10 | Report columns | Overview fields and the six papers |
| Q11 | Work Accident Leave allocation (HR) | Answered 2026-12-01: a separate leave type outside the current policies. HR allocates the days by hand when an accident happens. Options in [design.md](design.md#work-accident-leave-and-the-current-policies) |
| Q12 | Page access | HR Manager and HR User |
| Q13 | Named users | Yes: Hussien Said, Ahmed Mostafa, Mohammed Saad |
| Q14 | HR workspace restriction method | sabaa sets the workspace roles after each migrate |
| Q15 | Payroll restriction scope | Only the Payroll workspace. **Corrected 2026-11-29:** the client means payroll record permissions: only Hussien Said and Mohammed Saad. Task 13b |
| Q16 | Remove "View Official Papers" | Remove the button. Keep the report |
| O5 | How to change reminders later | Keep them in code |
| O7 | Employee Master Sheet print format | Fix it in a separate task |
| O8 | When to deploy to staging | Now, as a draft |
| O10 | How other HR users open the page | The search bar is enough |

The open questions page now has two parts. For HR: H1–H10 (business decisions, including five new ones: the six-month limit, who signs the renewal form, renewal messages, who can fix a current paper, vehicle owner). For the team: T1 (leave policy setup, only if HR picks "up front") and T2 (Salary Payout access).

### HR answers (open questions page, 2026-11-30)

[Open questions Artifact](https://claude.ai/artifact/V9Sp7KUaMVpj64zJ3VfJXE). Read on 2026-12-01.

| # | Question | Answer | Built? |
|---|---|---|---|
| H1 | How employees get Work Accident Leave days | By hand when needed | Yes |
| H2 | Six-month limit | Per accident | Yes (one allocation per accident) |
| H3 | Holidays inside the leave | They count | Yes (`include_holiday = 1`) |
| H4 | Who approves a renewal | HR User > HR Manager > GM > Chairman. HR Manager can also create one | Settings: approval levels, chosen in Desk (Phase 7) |
| H5 | Who signs the printed form | HR Manager, GM, Chairman, Employee | Settings: one signature box per level (Phase 7) |
| H6 | Who gets a message about a renewal | Only the approval parties. Not all employees have a user | The waiting level gets a notification (Phase 7) |
| H7 | Who can fix a current paper without approval | Any HR user | Yes |
| H8 | Who gets the expiry reminders | HR Manager role, and also GM and Chairman | Settings: reminder recipients (Phase 7) |
| H9 | Last Vacation Entry Date vs Return From Vacation | Different dates | Yes (two fields) |
| H10 | Vehicle owner | A list, the same as the employee Sponsorship field (Place of Work and Sponsorship) | **No.** `custom_vehicle_owner` is a Data field |
| O5 | How to change reminders later | In code | Yes |
| O7 | Employee Master Sheet print format | Separate task | Not in this task |
| O8 | When to deploy to staging | Now | Yes |
| O10 | How other HR users open the page | Search bar | Yes |

## Log

- 2026-11-29: Branch made. Design, plan and test plan written. Questions sent to the user.
- 2026-11-29: Answers read. Design, plan and test plan updated. Q11 still open. Task comment written.
- 2026-11-29: Phases 1–3, Task 9, Task 11, Task 13 and the Task 12 leave type built on `feat/employee-workspace`. Q11 stays open.
- 2026-11-29: Review fixes on the page. Section links in the employee sidebar opened "Page not found" (the Frappe router reads every `#...` href as a route), so they are now buttons. The page owns its sidebar toggle and keeps the open or closed state when the user comes back from another page. The list has **Add Employee**: a dialog with the required fields, then the new employee opens in the page.
- 2026-11-29: Branch pushed to `upstream/feat/employee-workspace` (bd62043). Deployed to staging (`nameer-remote`, `sabaa.akwad.qa`) as draft label `employee-workspace`, 73 files, on top of staging's branch `feat/customer-group-ledger-summary` (17e7667). No branch switch and no overwrite. `bench migrate` and `bench restart` must be run by hand on the server (0 post-remote hooks).
- 2026-11-29: Migrate done on staging. The page first failed with `cannot import name 'APPROVER_ROLE'`: the web workers still had the old `employee_reference` module loaded, because they had not been restarted yet. After `bench restart` (14:44 UTC) the API answers. Staging checks: all 6 patches in Patch Log, page, report, 4 new notifications, leave type, 2 roles and the workspace roles exist. 175 Employee Reference rows are Approved and all have `employee_name`. `get_employees` returns 78 active employees (13 expired, 3 due in 30 days, 5 due in 60 days). `get_employee` loads all sections. No user has the two new roles yet. The browser test on staging is open.
- 2026-11-29: Task 13b built. Payroll records now open only to `Payroll Access`. On sabaa.local an HR User could read Salary Structure before the patch and cannot after it. 5 new tests pass. The questions page now has H1–H10 for HR only. H1 is the Work Accident Leave table again.
- 2026-11-30: Task 10 built. Print format `Document Renewal Form` on Employee Reference, from HR's approved format. "Print Renewal Form" is on the Document Renewal panel. 2 new tests pass. A PDF for Noorullah Asandeen's QID matches HR's layout. Follow-ups: no employee has Employee Number, so the form prints the ERP ID (for example EMP250036, not 85). Only 8 active employees have Nationality.
- 2026-11-30: Deployed to staging (`nameer-remote`, `sabaa.akwad.qa`) as draft label `employee-workspace`, 13 files: Task 13b, Task 10, the Add Employee date picker fix and the spec files. Staging stays on `feat/customer-group-ledger-summary` (17e7667). No overlaps, no overwrite. `bench migrate` and `bench restart` must be run by hand. After migrate, payroll records open only to `Payroll Access`, and no staging user has that role yet.
- 2026-12-01: Q11 answered: a separate leave type outside the current policies, allocated by hand when needed. No code change. On sabaa.local a manual allocation of 180 days submits with no policy, and 200 days is refused (rolled back). User guide has the steps.
- 2026-12-01: Phase 7 built (design decision 15): Employee Workspace Settings with approval levels (role or user per level), renewal messages to the waiting level, reminder recipients written into the 4 expiry notifications, one signature box per level on the renewal form, role `Renewal Approver`. Defaults keep the old behavior (HR Manager). 9 new tests pass. The level test fails when approval is one step. The 35 existing renewal, workspace, form and notification tests pass.
- 2026-12-01: Read HR's answers H1–H10. H4, H5, H6, H8 and H10 need new work (see the HR answers table).
- 2026-12-01: Draft PR opened: [#12](https://github.com/akwadqa/sabaa/pull/12).
- 2026-12-13: Closing enhancements after the user's staging test (design decision 16): photo Change and Remove in the employee sidebar, Sabaa letter head on the renewal form (Employee Workspace Settings, Letter Head), Employee Workspace and its settings at the top of the HR workspace, Arabic catalogue `sabaa/locale/ar.po` (228 entries). The page prints the renewal form in English for Arabic users too. 8 new tests. All 72 employee workspace tests pass on a fresh Frappe 15 + ERPNext + HRMS site (patches run by hand, `custom_hfdevice` added as a stand-in for the biometric app). Browser check as non-admin HR users in English and Arabic, at desktop and phone width. Deploy steps: migrate, `bench compile-po-to-mo --app sabaa --locale ar --force`, restart.
- 2026-12-13: Staging feedback 1: the list shows the Arabic name (`custom_full_name_ar`) in a new Full Name (Arabic) column after Full Name. 1 new test, shown to fail without the fix. All 23 list and record tests and the translation test pass. Browser check as non-admin HR users in English and Arabic, at desktop and phone width. Deploy: restart only (no migrate).
- 2026-12-13: Staging feedback 2: Employee Master Info shows a Days Left column after each of the six expiry dates: days from today, negative once expired, empty without a date, colored like its expiry date. Arabic label added. 1 new test, shown to fail without the fix; the 4 report tests pass. Browser check as non-admin HR users in English and Arabic, at desktop and phone width. Deploy: `bench compile-po-to-mo --app sabaa --locale ar --force`, restart (no migrate).
- 2026-12-13: Employee Master Info: the overview column headers (Employee, Full Name, Status and others) showed in English for Arabic users. They were translated once, when the server loaded the report, so the first user's language stuck. They are now lazy labels (`_lt`), translated for each request. 1 new test, shown to fail without the fix; the 5 report tests pass. Browser check: an English user, then an Arabic user on the same server, at desktop and phone width. Deploy: restart only.
- 2026-12-13: Staging feedback 3: the employee view shows the ID (the record name, the list's ID column) first in Overview. As on the Employee form, HR users with write access click the employee name at the top to rename: the dialog calls Frappe's own rename (`update_document_title`, no merge, not queued), then opens the new ID. No extra button (the user's choice). Frappe refuses an ID that already exists. 2 new tests (`can_rename`); 25 employee workspace tests and the translation test pass. Browser check as a non-admin HR user: renamed an employee and back, its papers followed; Arabic dialog at phone width.
- 2026-12-13: Staging feedback 4: ID is the first column of the list (it was the last). The user chose this over a column order setting. Browser check in English and Arabic, desktop and phone. Deploy: clear cache only.
- 2026-12-13: Staging feedback 5: Employee Master Info has **Pick Columns** (a button, and the ⋯ menu on a phone). Each user ticks the columns they want; the hidden ones are saved in that user's settings and the report marks them hidden. Frappe's own report view only removes a column until reload, or saves a copy of the report. 1 new test (one user's choice does not reach another), shown to fail without the fix; the 6 report tests pass. Browser check: hide columns, reload, the choice stays; the other user still sees all 32; nothing ticked is refused; Arabic dialog at phone width.
- 2026-12-13: Staging feedback 6: the **Employee Leave History** print format, opened by **Print Leave History** above the workspace's Leave History table. It follows HR's sheet (Leave_PF.pdf) and matches the layout of HR's sheet (one 6-column grid, summary and salary beside the leaves, A4 landscape, the sheet's Arabic wording, no leave type column) and prints in the print view's language: English, or Arabic right to left with Arabic names, values and ordinals ("First Leave" … "Twentieth Leave"). Decisions (Afnan, 2026-12-13): every approved, submitted Leave Application of any type; departure and arrival are its From and To dates; the "work start date" boxes are left out; the last header row shows the employee's Date of Joining and Relieving Date (both superseded on 2026-12-13, see feedback 7). Leave days are ERPNext's Total Leave Days, because single-day leaves would show 0 as arrival − departure. Days inside the country run from joining to today (or the relieving date). Entitled days = years of service × **Entitled Leave Days per Year** (new Employee Workspace Settings field, 15 by default, set by a patch). The salary block shows only to Payroll Access users. 9 new tests; the workspace, settings, renewal form, master info and translation tests pass. Browser check as HR users in English and Arabic: button, print and RTL, no salary block.
- 2026-12-13: Staging feedback 7: the leave history print now matches HR's sheet exactly. The last header row shows **Departure Date** and **Arrival Date** with empty boxes, and two **Work Start Date** boxes sit under the leaves, also empty. Decision (Afnan, 2026-12-13): print the labels now; what fills these boxes is decided later. 9 leave history tests pass. Screenshots of the print in English and Arabic. On staging (`sabaa.akwad.qa`) since 2026-12-13: merged into the staging checkout as 57de5e3, after a backup; app-only sync, Arabic catalogue compiled, cache cleared, web and workers restarted. The site prints the new labels in Arabic.
- 2026-12-13: Staging feedback 8: the **Print Leave History** button touched the Leave History table and sat lower than its heading. Both leave headings now share one height with a gap below; the two tables still start level. Browser check as HR users: English on a computer, Arabic on a phone in dark mode. On staging (merge 0fc3a78), cache cleared.
- 2026-12-13: Staging test data (approved by Afnan, 2026-12-13): EMP01 (Hussain Said, the employee on HR's sheet) got the sheet's 11 leaves as approved Annual Leave applications, From = departure and To = arrival, with 10 Annual Leave allocations, one per year (2015–2025). 21 records, one transaction, no email (staging mutes it). Backup first: `20261213_171205-sabaa_akwad_qa-partial-database.sql.gz` (leave tables). ERPNext counts both ends, so each leave prints 1 day more than the sheet (the owner's choice); EMP01's 4 earlier 2026 test leaves stay, so the print shows 15 leaves.
- 2026-12-13: Staging feedback 9: **Print Leave History** is a menu with **English** and **العربية**; HR picks the print's language before printing (Afnan, 2026-12-13). Each language is named in its own script. Browser check as HR users: English on a computer and Arabic on a phone in dark mode; each choice opens the print in that language (left to right, right to left), and the menu stays on the screen. On staging (merge 70b5829), cache cleared.
- 2026-12-13: `develop` (1.4.0) merged into `feat/employee-workspace` to clear PR #12's `patches.txt` conflict; every patch line kept, nothing removed. On staging (merge 551f2d7): staging already had develop's features, so only the version (1.4.0) and this file changed; no new patches. The other work on staging (staged and unstaged files) was set aside for the merge and restored. Cache cleared, web and workers restarted.
- 2026-12-13: Staging feedback 10: the ⋯ menu opened empty on a computer. Frappe's `page.add_button` also copies each button into the ⋯ menu as a phone-only item but shows the menu everywhere; the employee view now shows the menu on phones only (as Frappe's `add_inner_button` does), and switching views clears it, so the list no longer offers the last employee's All Employees and Print Master Sheet on a phone (verified in Frappe 15 `page.js`). Browser check as HR users: computer and phone, English and Arabic, employee, next employee and list. On staging (merge 93c5ac0), cache cleared.
- 2026-12-14: Staging feedback 11: the open boxes of the leave history print are filled from the last leave in the table (HR's answer, relayed by Afnan, 2026-12-14: "use the current value of the last entry"). **Departure Date** shows its From date, **Arrival Date** its To date, and both **Work Start Date** boxes its To date too (assumption: HR gave no separate rule for work start; one line in the template changes it). No approved leave leaves the boxes empty. 9 leave history tests pass on sabaa.localhost. Not yet on staging.
- 2026-12-16: Staging feedback 12: the **Work Start Date** boxes are removed from the leave history print (Afnan, 2026-12-16); it now ends on the **Total** row. Supersedes the work start part of feedback 7 and 11. Test updated. On staging (cherry-pick 6d67e86 of 135271d), print format reloaded, cache cleared.
- 2026-12-17: Review fix of the renewal approval (design decision 5 and Phase 7), branch `fix/employee-reference-approval`. Before it, any user with write permission could approve or reject a renewal with a plain save, or make any copy current; a waiting renewal could change after a level approved it; and `Renewal Approver` gave write access to every paper. Now only Approve and Reject decide and set the approval fields, a change to a waiting renewal sends it back to level 1, and approvers need only read. 8 new tests, the 7 regression tests shown to fail on `develop`. Employee Reference, settings and workspace tests pass on sabaa.localhost. Not verified: a browser check, and production data (whether any paper already has two current copies). Deploy: migrate (the Renewal Approver permission changes) and restart.
- 2026-12-17: Draft PR [#20](https://github.com/akwadqa/sabaa/pull/20). Merged into `staging` and deployed to staging (`develop.akwad.qa-ec2`, `sabaa.akwad.qa`) at `3c496d2`, with the Employee Request fix. Backup first: `20261217_164657-sabaa_akwad_qa-partial-database.sql.gz`. App-only sync (no pending patches), after_migrate hooks, Arabic catalogue compiled, cache cleared, web and workers restarted. **Verified:** server HEAD `3c496d2`, `/api/method/ping` 200, `Renewal Approver` now read 1 / write 0 on Employee Reference, the modules import, no new errors in `web.error.log`. The server keeps its local deletion of `hr_dashboard.json`, as before.

## Test results (2026-11-29, sabaa.local)

| Module | Result |
|---|---|
| `employee_workspace.test_paper_status` | 6 OK |
| `employee_workspace.test_workspace_fields` | 4 OK |
| `employee_workspace.test_employee_workspace` | 17 OK |
| `employee_workspace.test_expiry_notifications` | 5 OK |
| `doctype.employee_reference.test_employee_reference` | 11 OK |
| `report.employee_master_info.test_employee_master_info` | 3 OK |
| `workspace_access.test_workspace_access` | 2 OK |
| `employee_workspace.test_document_renewal_form` (2026-11-30) | 2 OK |
| `doctype.employee_workspace_settings.test_employee_workspace_settings` (2026-12-01) | 9 OK |
| `employee_workspace.test_employee_workspace` (2026-12-13, with 5 photo tests) | 22 OK |
| `employee_workspace.test_document_renewal_form` (2026-12-13) | 3 OK |
| `employee_workspace.test_translations` (2026-12-13) | 1 OK |
| `workspace_access.test_workspace_access` (2026-12-13) | 3 OK |
| `invoice_stamp.test_invoice_stamp` (existing) | 17 OK |
| `custom_html_block.test_custom_html_block_sync` (existing) | 3 OK |

Ruff and ESLint pass on the changed files.

## Manual checks (2026-11-29, sabaa.local, as Administrator)

| # | Check | Result |
|---|---|---|
| 1 | List shows active employees and filter counts | OK |
| 2 | Paper filter, second click clears it | OK |
| 3 | Filters stay in the URL | OK |
| 4 | Edit, "Not Saved", Save writes to Employee | OK |
| 5 | Leave with unsaved changes asks first | OK |
| 7 | Renew, Submit for Approval, Renew disabled while pending | OK |
| 9 | Approve: new expiry in Official Documents | OK |
| 15 | Phone width: no page scroll, filters open from the menu button | OK |
| 18 | Employee Master Info: Link columns open in a new tab | OK |
| 19 | Section buttons in the employee sidebar scroll to the section, the URL stays the same, and refresh works | OK |
| 20 | Sidebar toggle: closes and opens on desktop, opens as a menu on a phone, keeps its state after a visit to the HR workspace | OK |
| 21 | Add Employee: dialog with the required fields, Save opens the new employee in the page | OK |
| 22 | Add Employee dialog on a short screen and a phone: the date picker stays on screen, and closes when the dialog scrolls | OK |
| 6, 8, 10–14, 16, 17 | Not run in the browser. 6, 8, 10, 11, 13 are covered by automated tests | Open for staging |


## Task comment

Paste this on the task. It lists what HR must confirm or do.

```text
Employee Workspace: items for HR to confirm

1. Approval levels: we build one level now. HR User submits the renewal, HR Manager approves. Please confirm the levels and who signs.
2. Expiry reminders (60 and 30 days before): they go to all users with the HR Manager role for now. Please confirm who must get them, for employee papers and for Istimara.
3. Fuel type: the options are now Normal and Premium. The 60 vehicles still show the old value "Petrol". HR must pick Normal or Premium for each vehicle. A vehicle cannot be saved until it has one of the new values.
4. Last Vacation Entry Date: we add it as a new field. The Employee record already has "Return From Vacation". Please confirm if these are the same date. If yes, we merge them.
5. Document renewal form: built from the approved format. "Employee ID No." prints the Employee Number field. No employee has it now, so the form prints the ERP ID (for example EMP250036). Please fill Employee Number (for example 85) for each employee. Only 8 active employees have Nationality.
6. Work Accident Leave: agreed on 2026-12-01. The leave type stays outside the current leave policies. After an accident, HR makes a Leave Allocation (up to 180 days) for the employee.
7. Work Accident Leave counts holidays inside the leave (180 calendar days, about six months). Please confirm.
```

## Found during analysis

- The 4 Employee expiry notifications use fields that `remove_qid_passport_health_insurance_fields_from_employee` deleted. They cannot send. Task 9 replaces them.
- Only 11 of 75 active employees have a Leave Policy Assignment.
- The Payroll workspace has only the Administrator role now, and it is hidden (`is_hidden = 1`) for all users.
- The Employee Master Sheet print format still reads Employee fields that an earlier patch deleted (`custom_employee_qid`, `qid_expiry`, `driving_license`, `health_insurance_expiry` and others). Those parts print empty. Not changed in this task.
- Some employee images on sabaa.local are broken because the files are not on the local site.
