# Employee Workspace: Test Plan

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md) · **Progress:** [progress.md](progress.md)

Automated tests run from `/home/work/saba-bench`:

```bash
bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.employee_workspace.test_paper_status
bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.employee_workspace.test_employee_workspace
bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.doctype.employee_reference.test_employee_reference
```

Run each module on its own. The full sabaa suite fails on site data.

## Automated tests

| Area | Test | Task |
|---|---|---|
| Fields | Employee and Vehicle custom fields exist. `fuel_type` options are Normal and Premium. | 1 |
| Fields | A vehicle with `Petrol` keeps its value after migrate. The fields patch runs twice without change. | 1 |
| Paper status | Boundaries: today, +30, +31, +60, +61, no date, pending. | 2 |
| Paper status | `worst()` picks Expired over Due in 30 over Due in 60 over Valid. | 2 |
| Approval | Draft → Pending Approval → Approved is allowed. Approved → Draft is refused. | 3 |
| Approval | Approve sets the new copy current and the old copy not current. | 3 |
| Approval | Reject keeps the current copy current. | 3 |
| Approval | A second pending renewal for the same employee and paper is refused. | 3 |
| Approval | A user without the approver role cannot approve. | 3 |
| Approval | Status patch sets Approved on old records. A second run changes nothing. | 3 |
| Read API | Filters by name, department, designation, status and paper status. | 4 |
| Read API | Filter counts match the rows. | 4 |
| Read API | A user limited by User Permission sees only allowed employees. | 4 |
| Read API | An employee with no papers shows six "Not Recorded" rows. | 4 |
| Write API | Save writes allowed fields only. An unknown field is refused. | 5 |
| Write API | A stale `modified` value is refused. | 5 |
| Write API | A user without write permission on Employee is refused. | 5 |
| Write API | Submit, then approve, changes the paper status from Due to Valid. | 5 |
| Write API | Correct changes the copy and keeps its status. | 5 |
| Write API | Saving a vehicle that still has `Petrol` gives the message to pick Normal or Premium. | 5 |
| Notifications | Current approved copy at +60 and +30 days sends. Superseded, pending and Left employee do not. | 9 |
| Notifications | Istimara at +60 and +30 days sends. | 9 |
| Print | Document Renewal Form renders for pending and approved copies. | 10 |
| Report | Filters and paper columns return the right rows. | 11 |
| Leave | Work Accident Leave exists with the agreed settings. | 12 |
| Permissions | After `apply_workspace_roles()`, HR and HR Dashboard have only `HR Dashboard Access`, and Payroll has only `Payroll Access`. A second run changes nothing. | 13 |
| Permissions | A user without the role does not get the HR, HR Dashboard or Payroll workspace in the sidebar. | 13 |

## Manual checks (browser)

Record each result with the date in [progress.md](progress.md).

1. Open `/app/employee-workspace` as HR User. The list shows active employees and filter counts.
2. Click "Due in 30 Days". Only those employees show. Click it again. The filter clears.
3. Refresh the browser. The filters stay.
4. Open an employee. Change the mobile number. "Not Saved" shows. Click Save. The change is on the Employee record.
5. Change a field and click Back. The page asks before it leaves.
6. Open the same employee in two tabs. Save in tab 1, then in tab 2. Tab 2 shows an error and reloads.
7. Renew the Health Certificate. Submit for Approval. The status shows Pending Approval. Renew is disabled.
8. As HR User: Approve and Reject do not show.
9. As HR Manager: Approve. The new expiry date shows in Official Documents and the list.
10. Reject a second renewal with a reason. The current copy does not change.
11. Correct a typing mistake on an old copy. The version history shows the change.
12. Print Renewal Form and Print Master Sheet. Both open the right print format.
13. Change the vehicle owner and Istimara expiry. The change is on the Vehicle record. Open a vehicle that still has `Petrol`: the fuel type is empty, and Save asks for Normal or Premium.
14. The Leave section shows balances, including Work Accident Leave.
15. At phone width (390 px), the list scrolls inside its box and the form sections stack.
16. Keyboard only: Tab reaches the filters, the rows, every section link and every button.
17. The Employee form no longer shows "View Official Papers".
18. Employee Master Info report: Link columns open in a new tab.
19. Click the photo, Change, upload an image. The photo shows at once. Remove deletes it. In Arabic, the menu opens under the photo.
20. Print Renewal Form: the Sabaa letter head is on top, and the form is in English for an Arabic user too.
21. The HR workspace shows Employee Workspace and Employee Workspace Settings first. An HR User without access to the settings does not see the settings shortcut.
22. As a user with language Arabic: every label, section, button and message of the page is in Arabic, right to left.

## Staging checks

1. Migrate runs without errors.
2. The 4 old notifications are gone. The 4 new notifications are enabled.
3. Run the daily notification job once. Check the Email Queue for the expected recipients.
4. Hussien Said and Ahmed Mostafa see the HR and HR Dashboard workspaces. Hussien Said and Mohammed Saad see the Payroll workspace. Another HR user sees none of them.
5. Run migrate a second time. The workspace roles stay the same, and the HR shortcuts are not added twice.
6. Compile the Arabic catalogue (`bench compile-po-to-mo --app sabaa --locale ar --force`) and check the page as an Arabic user.
