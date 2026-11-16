# Promotion Limits: Test Plan

This plan lists every check for the feature. The automated tests are written in the phase files. This file maps them to the requirement and adds the manual checks for staging.

## 1. How to run

- From `/home/work/saba-bench`, one module at a time: `bench --site sabaa.local run-tests --app sabaa --module <module>`. A full `--app` run is not used.
- Integration tests use `FrappeTestCase` with a savepoint per test. No test commits.
- Test data: company `Saba Trading Group`, price list `Standard Selling (Ministry)`, new test items from `make_test_item()`.

## 2. Requirement coverage

| Requirement | Tests |
|---|---|
| End after N days | `test_days_set_end_date`, `test_ends_promotion_after_last_day`, `test_keeps_promotion_on_last_day`, `test_draft_dated_after_end_date_uses_normal_price` |
| End after N units sold | `test_submit_adds_qty`, `test_crossing_sale_keeps_promotion_and_ends_rule`, `test_next_sale_after_end_has_no_promotion`, `test_one_total_across_items` |
| Whichever comes first | `test_skips_promotion_already_ended_by_quantity`, manual M2 and M3 |
| Inactive automatically | `test_crossing_sale_keeps_promotion_and_ends_rule` (`disable = 1`), `test_ends_promotion_after_last_day` |
| ERP and Mobile | Automated tests use the same server path as the Mobile endpoint (`set_missing_values`, `insert`, `submit`). Manual M4 and M5 check the real Mobile App. |
| Not per salesman | `test_one_total_across_items`. Manual M6 uses two salesmen. |

## 3. Automated tests per module

| Module | Count | Covers |
|---|---|---|
| `sabaa.sabaa.promotion.tests.test_fields` | 3 | Fields, types, status options, read-only system fields |
| `sabaa.sabaa.promotion.tests.test_setup` | 11 | Days to end date, rule type checks, limit below sold, status cannot be set by hand, reactivation |
| `sabaa.sabaa.promotion.tests.test_counter` | 14 | Submit, cancel, stock UOM, crossing sale, SO count, SO to SI once, returns, drafts, recalculation, multi-item total, plain rule, notification |
| `sabaa.sabaa.promotion.tests.test_expiry` | 5 | Daily end, last day kept, quantity-ended skipped, plain rule skipped, hook registered |
| `sabaa.sabaa.promotion.tests.test_guard` | 6 | Draft after end, draft dated after end, SO draft, message, active untouched, plain rule untouched |
| `sabaa.sabaa.promotion.tests.test_price_flag` | 3 | Promotion row skipped, manual discount flagged, plain rule flagged |
| `sabaa.sabaa.report.promotion_usage.test_promotion_usage` | 4 | Rows match counter, cancels excluded, remaining not negative, filter required |

## 4. Edge cases and where they are pinned

| Case | Expected | Pinned by |
|---|---|---|
| Two submits at the same moment at 98 of 100 | Total equals the sum of submitted rows | Row lock + `test_counter_recalculates_from_rows_not_delta`. Manual M6. |
| Sold in Ctn, 1 Ctn = 24 Pcs | Counted as 24 per Ctn | `test_count_uses_stock_qty` |
| Pre-Order SO invoiced later | Counted once | `test_invoice_from_sales_order_is_not_counted_again` |
| Cancel after the promotion ended | Total goes down, status stays ended | `test_cancel_after_end_keeps_promotion_ended` |
| Credit note for promotion goods | Not counted, total unchanged | `test_return_does_not_count` |
| Draft held over the end | Normal price on save or submit | `test_draft_submitted_after_end_uses_normal_price` |
| Limit lowered below sold | Save refused | `test_limit_cannot_go_below_sold` |
| Ended promotion enabled again with no change | Save refused | `test_ended_promotion_cannot_be_enabled_while_condition_holds` |
| Existing Pricing Rule without a promotion | No change in behavior | `test_rule_without_promotion_is_ignored`, `test_plain_rule_untouched`, `test_skips_plain_rule` |

## 5. Manual checks (staging, Phase 5)

Use one test item with a price in the Mobile App's default price list. Record document names in the progress file.

| ID | Steps | Expected |
|---|---|---|
| M1 | Create a promotion: 10% off, 2 days, limit 10 Pcs. | End date is start + 1 day. Status Active. Section "Promotion Limits" is clear on the form. |
| M2 | Desk: submit invoices for 4, then 7 Pcs. | Sold 4, then 11. Status "Ended - Quantity Reached". Rule disabled. Sales Manager gets a notification. |
| M3 | New promotion, 1 day, limit 1000. Run `bench --site <site> execute sabaa.sabaa.promotion.expiry.end_expired_promotions` the next day. | Status "Ended - Expired". Rule disabled. |
| M4 | Mobile App, Van Sales user: open the catalogue for the promoted item. | Price shows 10% off. |
| M5 | Mobile App, Van Sales user: sell 3 Pcs. Then Pre-Order user: order 2 Pcs. | Invoice and order rows carry the promotion at 10% off. Sold goes up by 5. |
| M6 | Two salesmen sell the last units at about the same time from the Mobile App. | Both sales succeed. Sold equals the sum in the Promotion Usage report. Status ends. |
| M7 | Desk: save a draft invoice while the promotion is active. End the promotion. Submit the draft. | Row uses the normal price. A message names the row. |
