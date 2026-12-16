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

- [ ] Start the bench with sabaa installed (`akwad-start`). Confirm the Frappe, ERPNext and HRMS
  versions and write them in progress.md (closes the "inferred" note in decision 4).
- [ ] Try on the bench the calls the port relies on. Record each as verified.

### Phase 1: DocType, Request Type, roles (tracer bullet)

**Waits on:** Q2, Q3.

- [ ] `Request Type` DocType and the `Cash Advance` record.
- [ ] `Employee Request` DocType JSON: base fields, flow fields, signatures, permissions per role.
- [ ] `create_employee_request_roles` patch (pre model sync) for the roles the owner names in Q2 (none are created before the answer).
- [ ] Controller with `before_validate` (new = Draft), `validate_own_employee`, `before_submit`,
  `before_cancel`, `on_cancel`.
- [ ] Test: an employee creates a Draft for themselves; cannot create for another employee.

### Phase 2: Approval flow

- [ ] `approval_flow.py`: `STEPS`, constants, `acts_at_step`, `get_allowed_actions`.
- [ ] `apply_action`, split into: check allowed, apply Reject, apply step, save or submit, add the
  comment. Each function does one thing.
- [ ] Field locks: status, request fields after Draft, one comment per step.
- [ ] `employee_request.js`: action buttons under **Actions**, Reject prompt, hidden Submit button,
  comment locks, rejection banner.
- [ ] `employee_request_list.js`: indicator per status.
- [ ] Tests: full flow with each signature; no step skipped; Accounts sends instead of approving;
  Reject needs a reason and clears signatures; status and request fields change only through the flow;
  each comment only at its step.

### Phase 3: Access

- [ ] `permissions.py`: staff see all, employees only their own, no Employee record sees none.
  Explicit bool results.
- [ ] Hooks in `hooks.py`.
- [ ] Tests: list query and single record agree for staff, employee, user without Employee.

### Phase 4: Cash advance and Payment Entry

- [ ] Patch `add_employee_request_field_to_payment_entry`.
- [ ] `cash_advance.py` with Query Builder; `get_last_cash_advance` whitelisted, read check first.
- [ ] Payment Entry `on_submit` / `on_cancel` handlers and hooks. Only `Approved` can be paid.
- [ ] **Create > Payment Entry** button for Accounts users; `last_cash_advance` live in the form.
- [ ] Tests: latest in 3 months, older ignored, itself ignored, other employee/type/cancelled/future
  ignored; pay sets Paid and cancel reverts; only Approved can be paid; request cancel waits for
  the payment.

### Phase 5: Notifications

- [ ] `employee_request_notifications.py` with the texts in English and Arabic.
- [ ] Recipients re-checked at send time; the actor is never notified; failure logged, not raised.
- [ ] Tests: each step notifies the next party by email and bell; Arabic user gets Arabic only;
  reject reaches requester side and earlier signers; payment reaches the requester side.

### Phase 6: Print and workspace

**Waits on:** Q6, Q7.

- [ ] Print format `Employee Request` with the QID from `Employee Reference`.
- [ ] Employee Request shortcut on the HR workspace (if Q7 is yes).
- [ ] Check the print in English and Arabic with screenshots.

### Phase 7: Translations and review

- [ ] `ar.po` entries for every string; the test that fails on a missing entry covers this DocType.
- [ ] Run ruff, `bench --site <site> run-tests --app sabaa`, Semgrep with the Frappe rules.
- [ ] Browser check as a real employee, HR user, Accounts user and the GM (phone and desktop width,
  English and Arabic).
- [ ] `frappe-code-review` and a fresh-session review against design.md.

## Delivery

Staging first (skill `akwad-delivery`), after the owner's go-ahead. `bench migrate`, compile the Arabic
catalogue (`bench compile-po-to-mo --app sabaa --locale ar --force`), restart. Assigning the new roles to
users is site data: the owner approves it.
