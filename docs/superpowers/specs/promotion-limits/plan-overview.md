# Promotion Limits Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Pricing Rule can be a promotion that ends automatically after a number of days or after a total quantity is sold, whichever comes first.

**Architecture:** A patch adds promotion fields to the standard Pricing Rule. A `Promotion` class in `sabaa/sabaa/promotion/` owns the counter, the end step and the notification. Thin hook functions call it from Pricing Rule `validate`, Sales Invoice and Sales Order `before_validate`, `on_submit` and `on_cancel`, and a daily scheduler job. ERPNext keeps the discount calculation, so ERP and Mobile sales behave the same.

**Tech Stack:** Frappe 15 / ERPNext 15, Python 3.10+, `frappe.qb`, Desk JS for one report.

**Spec:** `docs/superpowers/specs/promotion-limits/design.md` (read it with this plan). Test plan: `test-plan.md` in this folder.

**Phase files:** `phase-1-fields-and-setup.md` to `phase-5-validation-and-handover.md` in this folder. Progress: `docs/superpowers/progress/promotion-limits.md`.

## Global Constraints

- App `sabaa`, module `Sabaa`, branch `feat/promotion-limits`, worktree `/home/work/saba-bench/sabaa-promotion-limits`.
- To run code from the worktree, the bench must load it. Before the first test, ask the user how to point the bench at the worktree: switch `apps/sabaa` to the branch, or link it. Do not change `apps/sabaa` without asking, because it has uncommitted commission work.
- Ruff config in `sabaa/pyproject.toml`: tabs, double quotes, line length 110, target `py310`.
- No fixtures. Custom fields come from a patch with `create_custom_fields(..., ignore_validate=True, update=True)` and `"module": "Sabaa"`.
- No `frappe.db.commit()` / `frappe.db.rollback()` in app code. `frappe.qb` or ORM, no raw SQL strings.
- `ignore_permissions=True` only on the system updates in Tasks 4 to 6, each with a one-line comment.
- Status values, exactly: `Active`, `Ended - Expired`, `Ended - Quantity Reached`.
- Rule match in `pricing_rules` text uses the quoted name: `like f'%"{name}"%'`.
- Company for tests: `Saba Trading Group`. Currency QAR.
- Tests run from `/home/work/saba-bench`: `bench --site sabaa.local run-tests --app sabaa --module <dotted module>`. Integration tests use `FrappeTestCase` with a savepoint per test, as in `sabaa/sabaa/report/stock_ledger_quantity/test_stock_ledger_quantity.py`.
- If the site says "Testing is disabled", stop and ask the user before running `bench --site sabaa.local set-config allow_tests true`.
- After a patch or report JSON change: `bench --site sabaa.local migrate`.
- Commits: Conventional Commits with scope `promotion`, for example `feat(promotion): ...`. No AI co-author line.
- Run `frappe-code-review` before marking each phase done.

## File Structure

| File | Responsibility |
|---|---|
| `sabaa/patches/add_promotion_fields_to_pricing_rule.py` | Custom fields on Pricing Rule |
| `sabaa/sabaa/promotion/__init__.py` | Status constants |
| `sabaa/sabaa/promotion/promotion.py` | `Promotion` class: load, counter, end, notify |
| `sabaa/sabaa/promotion/setup.py` | Pricing Rule `validate` hook |
| `sabaa/sabaa/promotion/transactions.py` | SI / SO hooks: counter and guard, plus `get_promotion_rules` |
| `sabaa/sabaa/promotion/expiry.py` | Daily job |
| `sabaa/sabaa/promotion/tests/factories.py` | Test helpers |
| `sabaa/sabaa/promotion/tests/test_*.py` | Tests per module |
| `sabaa/sabaa/report/promotion_usage/` | Script report |
| `sabaa/override/sales_invoice_under_price_list.py` | Skip promotion rows (modify) |
| `sabaa/hooks.py` | doc_events and scheduler_events (modify) |

## Review Focus

1. Two salesmen submit invoices for the same promotion at the same moment, at 98 of 100. The stored total must equal the sum of the submitted rows (no lost update). Pinned by `test_counter_recalculates_from_rows_not_delta` in Task 4.
2. A Pre-Order Sales Order is invoiced later through SO → DN → SI. The quantity counts once. Pinned by `test_invoice_from_sales_order_is_not_counted_again` in Task 4.
3. A draft saved while the promotion is active is submitted after it ends. The row must use the normal price. Pinned by `test_draft_submitted_after_end_uses_normal_price` in Task 6.
4. A row sold in Ctn with conversion factor 24. The count uses stock quantity. Pinned by `test_count_uses_stock_qty` in Task 4.
5. A Pricing Rule without `is_promotion` must behave as before: no counter, no guard, no status. Pinned by `test_rule_without_promotion_is_ignored` in Task 4 and `test_plain_rule_untouched` in Task 6.

## Phases

| Phase | File | Tasks | Outcome |
|---|---|---|---|
| 1 | `phase-1-fields-and-setup.md` | 1, 2, 3 | Fields, status constants, setup validation |
| 2 | `phase-2-quantity-counter.md` | 4 | Counter on SI / SO submit and cancel, end at limit, notification |
| 3 | `phase-3-expiry-and-guards.md` | 5, 6 | Daily expiry, guard for ended rules on drafts |
| 4 | `phase-4-reporting-and-flags.md` | 7, 8 | Under-price flag skip, Promotion Usage report |
| 5 | `phase-5-validation-and-handover.md` | 9 | Staging checks for ERP and Mobile, user guide |
