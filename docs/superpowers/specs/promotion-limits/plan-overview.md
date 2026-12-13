# Promotion Limits Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Sales Promotion sets a price per item and UOM for a number of days, with a quantity limit per row, and ends automatically on whichever condition comes first.

**Architecture:** A new submittable DocType `Sales Promotion` (child `Sales Promotion Item`) owns one ERPNext Pricing Rule per row. ERPNext applies the price in ERP and Mobile sales. Hooks on Sales Invoice and Sales Order block a sale over the remaining quantity, recount each row on submit and cancel (linked returns included), and return draft rows with ended rules to the normal price. A daily job ends expired promotions.

**Tech Stack:** Frappe 15 / ERPNext 15, Python 3.10+, `frappe.qb`, Desk JS for the form and one report.

**Spec:** `docs/superpowers/specs/promotion-limits/design.md` (read it with this plan). Test plan: `test-plan.md` in this folder.

**Phase files:** `phase-1-doctypes-and-rules.md` to `phase-5-validation-and-handover.md` in this folder. Progress: `docs/superpowers/progress/promotion-limits.md`.

## Global Constraints

- App `sabaa`, module `Sabaa`, branch `feat/promotion-limits`, worktree `/home/work/saba-bench/sabaa-promotion-limits`.
- To run code from the worktree, the bench must load it. Before the first test, ask the user how to point the bench at the worktree: switch `apps/sabaa` to the branch, or link it. Do not change `apps/sabaa` without asking, because it has uncommitted commission work.
- Ruff config in `sabaa/pyproject.toml`: tabs, double quotes, line length 110, target `py310`.
- No fixtures. No Frappe `Workflow`. The Pricing Rule custom field comes from a patch with `create_custom_fields(..., ignore_validate=True, update=True)` and `"module": "Sabaa"`.
- No role permissions in code (user decision Q9). DocType and report JSON list `System Manager` only.
- No notifications (user decision Q9).
- Price only: `rate_or_discount` is `Rate` or `Discount Percentage`. No free items.
- No `frappe.db.commit()` / `frappe.db.rollback()` in app code. `frappe.qb` or ORM, no raw SQL strings.
- `ignore_permissions=True` only on the rule writes and the system updates named in `design.md` 8, each with a one-line comment.
- Status values, exactly: `Draft`, `Active`, `Ended - Expired`, `Ended - Quantity Reached`, `Cancelled`.
- Rule match in `pricing_rules` text uses the quoted name: `like f'%"{name}"%'`.
- Company for tests: `Saba Trading Group`. Price list `Standard Selling (Ministry)`. Currency QAR.
- Tests run from `/home/work/saba-bench`: `bench --site sabaa.local run-tests --app sabaa --module <dotted module>`. Integration tests use `FrappeTestCase` with a savepoint per test, as in `sabaa/sabaa/report/stock_ledger_quantity/test_stock_ledger_quantity.py`.
- If the site says "Testing is disabled", stop and ask the user before running `bench --site sabaa.local set-config allow_tests true`.
- After a DocType, patch or report JSON change: `bench --site sabaa.local migrate`.
- Commits: Conventional Commits with scope `promotion`, for example `feat(promotion): ...`. No AI co-author line.
- Run `frappe-code-review` before marking each phase done.

## File Structure

| File | Responsibility |
|---|---|
| `sabaa/sabaa/doctype/sales_promotion/` | Parent DocType: JSON, controller `SalesPromotion`, form JS, list JS, tests |
| `sabaa/sabaa/doctype/sales_promotion_item/` | Child DocType JSON and empty controller |
| `sabaa/patches/add_sales_promotion_field_to_pricing_rule.py` | Custom field `sales_promotion` on Pricing Rule |
| `sabaa/sabaa/promotion/__init__.py` | Status constants, `PromotionLimitError` |
| `sabaa/sabaa/promotion/rules.py` | `PromotionRules`: create, sync, enable and disable the owned Pricing Rules. Pricing Rule edit guard. |
| `sabaa/sabaa/promotion/counter.py` | `PromotionRow`: lock, count, remaining |
| `sabaa/sabaa/promotion/transactions.py` | SI / SO hooks: block, count, guard. `get_promotion_rules(doc)`. |
| `sabaa/sabaa/promotion/expiry.py` | Daily job |
| `sabaa/sabaa/promotion/tests/factories.py` | Test helpers |
| `sabaa/sabaa/promotion/tests/test_*.py` | Tests per module |
| `sabaa/sabaa/report/promotion_usage/` | Script report |
| `sabaa/override/sales_invoice_under_price_list.py` | Skip promotion rows (modify) |
| `sabaa/hooks.py` | doc_events and scheduler_events (modify) |

## Review Focus

1. Two salesmen submit sales for the same promotion row at the same moment, at 98 of 100, for 2 each. One must succeed and the other must be refused. Pinned by `test_block_uses_locked_count` in Task 5 and manual check M6.
2. A Pre-Order Sales Order is invoiced later through SO → DN → SI. The quantity counts once. Pinned by `test_invoice_from_sales_order_is_not_counted_again` in Task 4.
3. A linked return after the promotion ended on quantity, with days left. The row and the promotion become Active again. A standalone return changes nothing. Pinned by `test_linked_return_reopens_promotion` and `test_standalone_return_is_ignored` in Task 4.
4. A user raises the days on an expired promotion. It becomes Active and its rules get the new end date. Pinned by `test_raising_days_reactivates_expired_promotion` in Task 6.
5. An existing Pricing Rule without `sales_promotion` behaves as before: no block, no count, no guard. Pinned by `test_plain_rule_is_ignored` in Task 4 and `test_plain_rule_untouched` in Task 7.

## Phases

| Phase | File | Tasks | Outcome |
|---|---|---|---|
| 1 | `phase-1-doctypes-and-rules.md` | 1, 2, 3 | DocTypes, setup validation, owned Pricing Rules |
| 2 | `phase-2-count-and-block.md` | 4, 5 | Count per row (with linked returns), block at the limit, status rules |
| 3 | `phase-3-expiry-extension-and-guards.md` | 6, 7 | Daily expiry, extension, guard for ended rows on drafts |
| 4 | `phase-4-reporting-and-flags.md` | 8, 9, 10 | Under-price flag skip, Promotion Usage report, ordered price kept on documents made from a Sales Order |
| 5 | `phase-5-validation-and-handover.md` | 11 | Staging checks for ERP and Mobile, user guide |
