# Employee Workspace: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md) · **Tests:** [test-plan.md](test-plan.md)

Branch: `feat/employee-workspace` from `develop`.

## Status

| Phase | Status | Notes |
|---|---|---|
| 1. Data model | Ready | |
| 2. Workspace API | Not started | |
| 3. Desk Page | Not started | |
| 4. Notifications and print format | Partly blocked | Task 10 waits on the renewal format file |
| 5. Report, leave, permissions | Partly blocked | Task 12 waits on Q11 |
| 6. Release | Not started | |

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
| Q9 | Renewal print format (HR) | The user has the approved format and will share it |
| Q10 | Report columns | Overview fields and the six papers |
| Q11 | Work Accident Leave allocation (HR) | **Open.** The user asked why the current policies cannot take the new type. Explanation and options in [design.md](design.md#work-accident-leave-and-the-current-policies) |
| Q12 | Page access | HR Manager and HR User |
| Q13 | Named users | Yes: Hussien Said, Ahmed Mostafa, Mohammed Saad |
| Q14 | HR workspace restriction method | sabaa sets the workspace roles after each migrate |
| Q15 | Payroll restriction scope | Only the Payroll workspace |
| Q16 | Remove "View Official Papers" | Remove the button. Keep the report |

## Log

- 2026-11-29: Branch made. Design, plan and test plan written. Questions sent to the user.
- 2026-11-29: Answers read. Design, plan and test plan updated. Q11 still open. Task comment written.

## Task comment

Paste this on the task. It lists what HR must confirm or do.

```text
Employee Workspace: items for HR to confirm

1. Approval levels: we build one level now. HR User submits the renewal, HR Manager approves. Please confirm the levels and who signs.
2. Expiry reminders (60 and 30 days before): they go to all users with the HR Manager role for now. Please confirm who must get them, for employee papers and for Istimara.
3. Fuel type: the options are now Normal and Premium. The 60 vehicles still show the old value "Petrol". HR must pick Normal or Premium for each vehicle. A vehicle cannot be saved until it has one of the new values.
4. Last Vacation Entry Date: we add it as a new field. The Employee record already has "Return From Vacation". Please confirm if these are the same date. If yes, we merge them.
5. Document renewal form: waiting for the approved format.
6. Work Accident Leave: the current leave policies are submitted and cannot take a new leave type. Proposed: HR makes a Leave Allocation (up to 180 days) for each employee after an accident.
```

## Found during analysis

- The 4 Employee expiry notifications use fields that `remove_qid_passport_health_insurance_fields_from_employee` deleted. They cannot send. Task 9 replaces them.
- Only 11 of 75 active employees have a Leave Policy Assignment.
- The Payroll workspace has only the Administrator role now.
