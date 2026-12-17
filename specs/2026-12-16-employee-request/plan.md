# Employee Request: Implementation Plan

Steps use checkboxes (`- [ ]`). Tick each step when it is done.

**Goal:** Employees, supervisors, HR, Accounts and the General Manager handle Employee Requests in Desk
with the same approval flow, cash advance link, notifications and print as HighClass.

**Architecture:** A new submittable DocType `Employee Request` in module Sabaa. The controller keeps the
form and the document events. The step map and role rules live in `approval_flow.py`, the cash advance
logic in `cash_advance.py`, access in `permissions.py`, messages in `employee_request_notifications.py`.
No Frappe Workflow.

**Tech Stack:** Frappe 15 / ERPNext 15 / HRMS 15, Python 3.10+, Desk form JavaScript, Jinja print format.

**Spec:** [design.md](design.md) · **Tests:** [test-plan.md](test-plan.md) · **Progress:** [progress.md](progress.md)

## Global Constraints

- Branch `feat/employee-request-approval` from `develop`. The PR targets `develop`. Its title is a
  Conventional Commit, scope `employee-request`.
- Ruff config in `pyproject.toml`: tabs, double quotes, line length 110, target `py310`.
- No fixtures, no Frappe Workflow, no raw SQL, no `frappe.db.commit()`.
- `ignore_permissions=True` only inside `apply_action`, after the role check, with a comment that names it.
- Custom fields only from patches with `create_custom_fields(..., update=True)` and `"module": "Sabaa"`.
- Every user string uses `_()` / `__()` with a literal. Arabic goes in `sabaa/locale/ar.po` in the same
  phase as the string.
- Tests: `bench --site <site> run-tests --app sabaa --module <dotted module>`. Each test creates and
  removes its own data. Tests send no real email.
- The source of truth for behaviour is the HighClass commit. Read the HighClass file before porting it,
  and do not copy its raw SQL or `None` permission returns.
- **Waits on** lines name the open question (see design.md) a task needs answered.
- Update [progress.md](progress.md) at the end of each phase.

## File Structure

See "What changes in Saba" in [design.md](design.md). Tests are `test_employee_request.py`,
`test_cash_advance.py` and `test_employee_request_notifications.py` next to the controller.

## Phases

### Phase 0: Bench and base (no behaviour yet)

- [x] Start the bench with sabaa installed (`akwad-start`). Confirm the Frappe, ERPNext and HRMS
  versions and write them in progress.md (closes the "inferred" note in decision 4).
- [x] Try on the bench the calls the port relies on. Record each as verified.

### Phase 1: DocType, Request Type, roles (tracer bullet)

**Waits on:** nothing (Q2 answered 2026-12-17).

- [x] `Request Type` DocType and the `Cash Advance` record.
- [x] `Employee Request` DocType JSON: base fields, flow fields, signatures, permissions per role.
- [x] Approval levels instead of fixed roles (Q2 answered 2026-12-17, design decision 0): `request_approval_levels` in Employee Workspace Settings, role `Employee Request Approver` (read) by patch, levels started from the renewal levels by patch.
- [x] Controller with `before_validate` (new = Draft), `validate_own_employee`, `before_submit`,
  `before_cancel`, `on_cancel`.
- [x] Test: an employee creates a Draft for themselves; cannot create for another employee.

### Phase 2: Approval flow

- [x] `approval_flow.py`: `STEPS`, constants, `acts_at_step`, `get_allowed_actions`.
- [x] `apply_action`, split into: check allowed, apply Reject, apply step, save or submit, add the
  comment. Each function does one thing.
- [x] Field locks: status, request fields after Draft, one comment per step.
- [x] `employee_request.js`: action buttons under **Actions**, Reject prompt, hidden Submit button,
  comment locks, rejection banner.
- [x] `employee_request_list.js`: indicator per status.
- [x] Tests: full flow with each signature; no step skipped; Accounts sends instead of approving;
  Reject needs a reason and clears signatures; status and request fields change only through the flow;
  each comment only at its step.

### Phase 3: Access

- [x] `permissions.py`: staff see all, employees only their own, no Employee record sees none.
  Explicit bool results.
- [x] Hooks in `hooks.py`.
- [x] Tests: list query and single record agree for staff, employee, user without Employee.

### Phase 4: Cash advance and Payment Entry

- [x] Patch `add_employee_request_field_to_payment_entry`.
- [x] `cash_advance.py` with Query Builder; `get_last_cash_advance` whitelisted, read check first.
- [x] Payment Entry `on_submit` / `on_cancel` handlers and hooks. Only `Approved` can be paid.
- [x] **Create > Payment Entry** button for Accounts users; `last_cash_advance` live in the form.
- [x] Tests: latest in 3 months, older ignored, itself ignored, other employee/type/cancelled/future
  ignored; pay sets Paid and cancel reverts; only Approved can be paid; request cancel waits for
  the payment.

### Phase 5: Notifications

- [x] `employee_request_notifications.py` with the texts in English and Arabic.
- [x] Recipients re-checked at send time; the actor is never notified; failure logged, not raised.
- [x] Tests: each step notifies the next party by email and bell; Arabic user gets Arabic only;
  reject reaches requester side and earlier signers; payment reaches the requester side.

### Phase 6: Print and workspace

**Waits on:** Q6, Q7.

- [x] Print format `Employee Request` with the QID from `Employee Reference` (rendered and checked in English).
- [x] Employee Request shortcut on the HR workspace (Q7: yes, as recommended).
- [x] Check the print in English with a screenshot. Arabic print: not yet.

### Phase 7: Translations and review

- [x] `ar.po` entries for every string, and a test that fails on a missing entry (`test_employee_request_translations.py`).
- [x] Run ruff, the Employee Request tests and Semgrep with the Frappe rules. The full `sabaa` suite and a fresh-site run are not done yet.
- [ ] Browser check as a real employee, HR user, Accounts user and the GM (phone and desktop width,
  English and Arabic).
- [ ] `frappe-code-review` and a fresh-session review against design.md.

## Delivery

Staging first (skill `akwad-delivery`), after the owner's go-ahead. `bench migrate`, compile the Arabic
catalogue (`bench compile-po-to-mo --app sabaa --locale ar --force`), restart. Assigning the new roles to
users is site data: the owner approves it.
