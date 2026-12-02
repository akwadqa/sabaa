# Promotion Limits: Progress

Spec: `docs/superpowers/specs/promotion-limits/design.md`. Plan: `docs/superpowers/specs/promotion-limits/plan-overview.md`.
Branch: `feat/promotion-limits`. Analysis Artifact with the saved answers: https://claude.ai/artifact/BarJGt72JU18kamni8ubYm

## Status

| Phase | Tasks | Status | Tests | Review |
|---|---|---|---|---|
| 1 DocTypes and owned rules | 1, 2, 3 | Done (bb470c7..86424b0) | test_sales_promotion 25 OK, test_rules 10 OK | Task reviews + final review (frappe-code-review) clean after 1 fix wave |
| 2 Count and block | 4, 5 | Done (ddfc799..1feb0a2) | test_counter 22, test_block 10 OK | Task reviews + final review (frappe-code-review) clean after 1 fix wave |
| 3 Expiry, extension and guards | 6, 7 | Done (4daf30e..a09fcd0) | test_guard 10, test_expiry 6 OK | Task reviews + final review (frappe-code-review) after 1 fix wave; 1 Important carried to Phase 4 Task 8 |
| 4 Reporting, flags, form and ordered price | 8, 9, 10 | Done (75b4b3b..e97047a) | 102 tests in 9 modules OK | Task reviews + final review (frappe-code-review) clean after 1 fix wave |
| 5 Validation and handover | 11 | Local steps done (lint, whole-branch review + fix wave, browser check, user guide). Staging deploy and manual checks M1-M9 pending. | 112 tests in 11 modules OK | Whole-branch review clean after 1 fix wave |

## Decisions

- 16 Nov 2026: Decisions come from the user's saved Artifact answers: Q1 A, Q2 B, Q3 B, Q4 B, Q5 C, Q6 C, Q7 A (can be extended), Q8 A, Q9 B (no permissions in code), Q10 A, Q11 B, Q12 A, Q13 A, Q14 A.
- 16 Nov 2026: Follow-up answers: a limit per item and UOM; free items removed (price only); block in ERP and Mobile; only linked returns lower the count.

## Log

- 16 Nov 2026: First spec written with the recommended answers (commit be54917).
- 16 Nov 2026: Spec rewritten with the user's answers: Sales Promotion DocType (approach B).

## Phase 1 notes (16 Nov 2026)

Rulings:
- `prevent_manual_edit` raises `PromotionSetupError`.
- `items` stays allow_on_submit so `qty_limit` can be raised in the grid; the controller refuses added or removed rows after submit.
- Amending a promotion restarts its sold quantity. The refusal message says so. Open question for the user before Phase 2: count across the `amended_from` chain instead?
- Lock order is parent Sales Promotion, then rows, then Pricing Rules. Later phases call `refresh_promotion(name)`.

Deviations from the plan:
- `company` has no `:Company` default (it broke inserts on this site).
- `on_submit` calls `refresh_status()`, so a promotion submitted with past dates is Ended - Expired at once.
- Added: `priority` 0-20 check, rule title truncated to 140, rule `currency` from the price list or company, indexes on `Sales Promotion Item.pricing_rule` and `Pricing Rule.sales_promotion`.

Deferred minor findings (triage before the PR):
- ruff not installed: run `ruff check` and `ruff format` before the PR (expected: import order I001 in `test_sales_promotion.py`).
- Rule title clamp when the " - item uom" suffix alone is over 140 characters.
- `getdate(None)` in the `sync()` date compare (harmless now: dates are always set).
- Extra `allow_on_submit` on read-only system fields (harmless).
- `from_sales_promotion` flag is reset to False, not restored (no nesting today).
- Tests for `ended_on` retention to add with Phase 3.

Local environment:
- `apps/sabaa` is on `feat/promotion-limits`. The commission work is in local commit 31d0244 on `feat/sales-commission-v2` (not pushed, includes the untracked CLAUDE.md).
- Migrate on this branch removed the Commission DocType records from sabaa.local (tables and rows kept). To restore: check out `feat/sales-commission-v2` and run `bench --site sabaa.local migrate`.

## Phase 2 notes (16 Nov 2026)

Rulings:
- Rules are processed in (live promotion, rule) order: one global lock order (promotion, rows, Pricing Rules).
- Linked returns lower the count also when the original invoice row came from a Sales Order.
- Sales under a cancelled and amended promotion count toward the live amended row (user decision). Cancels and returns of those sales recount the live row, through cancelled intermediate amendments.
- Counting is a delta under the promotion lock (submit adds, cancel subtracts). A recount from the sales tables reads an old REPEATABLE-READ snapshot and loses counts. The full recount runs only when an amended promotion is submitted.
- A lock conflict during block or count shows "Another sale of this promotion is being saved at the same time. Send the order again."
- One counted-row rule for count, block and the Phase 3 guard: invoice rows made from a Sales Order do not count and are never blocked.
- The block test calls the block directly, so it proves the block takes the lock.
- Parked: a sale on a draft that still carries a cancelled promotion's rule, overlapping an amended promotion's submit, can drift the count. Phase 3's guard closes this path.

To check on production before go-live:
- MariaDB `innodb_snapshot_isolation`. When ON, two overlapping sales of one promotion row: the second gets the "send again" message. When OFF, both pass and the count stays right.

Deferred minor findings:
- Lock wait timeout (1205) is not turned into the "send again" message.
- The "send again" message also shows on a desk cancel.
- Delta matches rows by rule only. The recount also filters by item and UOM (differs only if a row's UOM is changed after the rule was applied).
- `sync()` silently skips a row whose Pricing Rule is missing.
- Sold and ordered sums read the item's whole history (bound by valid_from later if slow).
- No tests for live-row fallbacks (draft at the chain end, an intermediate amendment without the row).

## Phase 3 notes (16 Nov 2026)

Rulings:
- The daily job calls `refresh_promotion(name)` (locked, current reads) and also checks Ended - Quantity Reached promotions so that Expired wins.
- The guard skips invoice rows made from a Sales Order (shared counted-row rule).
- When the guard strips a rule it re-fetches the normal price. Phase 3 re-fetched for every stripped row. The re-review showed that a row with no price then can never be saved, so Phase 4 Task 8 narrows this to Rate-type rules, mirrors ERPNext's fallback, and fixes the message.
- Guard message: "Row {idx} ({item_code}): the promotion has ended for this row."
- The block refuses with the "send again" message when the locked row's promotion is no longer Active.
- The Phase 2 parked drift case is closed by the guard and pinned by a test.

Open question for the user:
- ERPNext re-prices a Sales Order's rows when the invoice is made after the promotion ended, so a Pre-Order invoiced late gets the normal price. The count stays on the safe side (the Sales Order quantity is counted). Should invoices made from a Sales Order keep the ordered promotion price?

Deferred minor findings:
- The daily job has no per-promotion failure isolation (one bad promotion rolls back the run; the date filter still stops expired prices).
- The guard checks `valid_upto` only, not `valid_from` (backdated drafts).
- A row with no `price_list_rate` (no Item Price) is a site-data issue; Item Price is empty on the local copy.

## Phase 4 notes (16 Nov 2026)

Decisions and rulings:
- User decision Q15: invoices and delivery notes made from a Sales Order keep the ordered promotion price after the promotion ends (design 6.7a). The restore runs once, only for the same item and UOM, adds only the Sales Promotion rules, and is skipped when "Ignore Pricing Rule" is ticked (ERPNext re-applies a rule's discount on every save, so ticking it is how a user sets another price).
- Guard (carried from Phase 3): re-fetches the price only for Rate rules, mirrors ERPNext's default-price-list fallback, and tells the user to add an Item Price or re-add the row.
- Under-price flag skips rows that carry a Sales Promotion rule (matched by rule owner, not live rule).
- Promotion Usage report: rows come from the same queries as the counter; summary "Sold" is the stored live count; Link columns open in a new tab.

Not verified yet (Phase 5):
- Browser check of the form, report button, new-tab links and list colors (no web server ran locally). Manual check M10.
- Staging Selling Settings `maintain_same_sales_rate` (affects M9) and MariaDB `innodb_snapshot_isolation` (affects M6).

Deferred minor findings (for the PR):
- `validate_under_price_list_rate` keeps its pre-existing broad try/except.
- A promotion row with a manual price below the promotion price is not flagged (by design).
- Summary Sold/Limit are promotion totals even with the item filter. Say so in the user guide.
- Ticking "Ignore Pricing Rule" drops the ordered price for every row of that document.
- `test_ordered_price` needs a Driver record (site data).

## Phase 5 notes (17 Nov 2026)

- Lint: ruff 0.8.1 (pinned in .pre-commit-config.yaml, run with uvx) on the branch's Python files. One new finding fixed (import order, b55e3b4). Five lint and two format findings in `hooks.py` and `sales_invoice_under_price_list.py` existed before this branch and were left alone.
- Browser check M10 done locally (bench serve): UOM list shows only the item's UOMs; Rate / Discount % toggle; submit gives status Active and one Pricing Rule; "Promotion Usage" button opens the report with the filter set; links open in a new tab and escape text; names with "/" open the right form; list colors match. Test records removed afterwards.
- Found during M10: a cancelled Sales Promotion cannot be deleted from the desk (it and its Pricing Rules link to each other). Documented in the user guide.
- Whole-branch review (opus): C1 order-mapped rows can pick up a promotion the order never had (uncounted); C2 Sales Order "Update Items" changes qty without count; I1 Mobile returns re-priced by an active promotion; I2 direct Delivery Notes outside the design (user question); minors: expiry job lock order, prevent_manual_edit can be bypassed by clearing the link, report lacks a read permission check, over-billing allowance not counted.

Rulings:
- C1: the ordered-price restore works both ways on rows made from a Sales Order: it also removes a Sales Promotion rule the order row does not carry and copies back the order row's price.
- C2: on a submitted Sales Order, "Update Items" may not change qty, add or remove rows that carry a Sales Promotion rule; the message tells the user to cancel and amend.
- I1: returns made against an invoice set Ignore Pricing Rule, as ERPNext desk returns do, so the refund uses the original price.
- M1-M3: expiry job processes promotions in name order; prevent_manual_edit also checks the stored value; the report checks read permission on the promotion.
- Fix wave: c01248b (C1), ef65c9c (C2, hooks on Sales Order Item because ERPNext saves rows before the order), 0b7af42 (I1 safeguard; not reproducible on 15.124.5), 1396da1 (M1), f25559b (M2), 938f379 (M3). 11 modules, 112 tests OK.
- Parked: Update Items can still change a promotion row's UOM or conversion factor (C2 blocks qty, add and remove). Rare; one more check if wanted.
- Parked: C1 copies back the four price fields, not margin fields (margins are unlikely on promotion items).
- User decision (17 Nov 2026): Delivery Notes not made from a Sales Order are out of scope (Q16 in the design).
- User decision (17 Nov 2026), Option A: a free line (rate 0) is never priced or counted by a promotion. Found with the mobile app code (`akwadqa/sabaa_app`): the app sends a paid line plus a free line of the same item and UOM, and the promotion priced the free line at the promotion rate and counted it. Fix in `van_sales` (branch `fix/free-line-skips-pricing-rule`): `_build_doc_items` sets `is_free_item` on rate 0 rows, and ERPNext skips Pricing Rules on free items. No change in this app. Tests: `promotion/tests/test_free_line.py` (3, failed before the fix). Also found: the app shows a fixed "Failed to create invoice" toast and drops the server message (app change, not done here).
