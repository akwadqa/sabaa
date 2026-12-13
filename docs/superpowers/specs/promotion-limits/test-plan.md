# Promotion Limits: Test Plan

This plan lists every check for the feature. The automated tests are written in the phase files. This file maps them to the requirement and adds the manual checks for staging.

## 1. How to run

- From `/home/work/saba-bench`, one module at a time: `bench --site sabaa.local run-tests --app sabaa --module <module>`. A full `--app` run is not used.
- Integration tests use `FrappeTestCase` with a savepoint per test. No test commits.
- Test data: company `Saba Trading Group`, price list `Standard Selling (Ministry)`, new test items from `make_test_item()` with Pcs and Ctn (24).

## 2. Requirement coverage

| Requirement | Tests |
|---|---|
| End after N days | `test_days_set_end_date`, `test_ends_promotion_after_last_day`, `test_keeps_promotion_on_last_day`, `test_draft_dated_after_end_date_uses_normal_price` |
| End after N units sold, per item and UOM | `test_submit_counts_on_matching_uom_row_only`, `test_row_reaching_limit_disables_its_rule_only`, `test_all_rows_reached_ends_promotion`, `test_next_sale_after_row_end_has_normal_price` |
| Whichever comes first | `test_expired_wins_over_quantity_reached`, manual M2 and M3 |
| Inactive automatically | `test_row_reaching_limit_disables_its_rule_only`, `test_ends_promotion_after_last_day` |
| Block the crossing sale | `test_sale_over_remaining_is_refused_with_remaining_in_message`, `test_sale_equal_to_remaining_is_allowed`, `test_rows_of_same_rule_in_one_document_are_summed`, `test_sales_order_is_blocked_too` |
| Returns and cancels give quantity back and reopen | `test_cancel_subtracts`, `test_linked_return_lowers_count`, `test_linked_return_reopens_promotion`, `test_standalone_return_is_ignored` |
| Extension | `test_raising_days_moves_rule_end_date`, `test_raising_days_reactivates_expired_promotion`, `test_raising_limit_reactivates_quantity_ended_promotion` |
| Price as rate or discount | `test_submit_creates_one_rule_per_row`, `test_rate_row_needs_rate` |
| ERP and Mobile | Automated tests use the same server path as the Mobile endpoint (`set_missing_values`, `insert`, `submit`). Manual M4 to M6 check the real Mobile App. |
| Not per salesman | Counts are per promotion row. Manual M6 uses two salesmen. |

## 3. Automated tests per module

Counts as of Phase 5 (17 Nov 2026), 112 tests in total.

| Module | Count | Covers |
|---|---|---|
| `sabaa.sabaa.doctype.sales_promotion.test_sales_promotion` | 27 | Schema, permissions, setup checks, status rules and `get_status`, row add/remove after submit, priority, title length, currency, `refresh_promotion`, UOM link query |
| `sabaa.sabaa.promotion.tests.test_rules` | 11 | One rule per row, sync only on change, cancel disables, extension moves end date, owned rule edit refused, plain rule editable |
| `sabaa.sabaa.promotion.tests.test_counter` | 22 | Delta count per UOM row, cancel, row and promotion end, SO count, SO to SI once, linked returns (also of SO invoices), standalone returns, amendment chains, lock conflict |
| `sabaa.sabaa.promotion.tests.test_block` | 11 | Over remaining refused, equal allowed, rows summed incl. amended rules, SO blocked, SO invoice not blocked, returns, locked read, promotion ended under the lock |
| `sabaa.sabaa.promotion.tests.test_expiry` | 7 | Daily end, last day kept, reopen by days and by limit, expired wins, hook registered |
| `sabaa.sabaa.promotion.tests.test_guard` | 14 | Draft after row end, after end date, SO draft, message, active untouched, plain rule untouched, SO invoice keeps rate, Rate rule re-price, no price refused, Discount keeps typed price, fallback list, drift case |
| `sabaa.sabaa.promotion.tests.test_price_flag` | 3 | Promotion row skipped, manual discount flagged, mixed rows |
| `sabaa.sabaa.promotion.tests.test_ordered_price` | 8 | SO to SI and SO to DN to SI keep the ordered price after the end, ignore-pricing-rule edit kept, plain rule left to ERPNext, changed UOM not restored, plain rule of the order row not copied, an order at normal price does not pick up a later promotion (SI and DN) |
| `sabaa.sabaa.promotion.tests.test_update_items` | 3 | Update Items refuses qty change and row removal on promotion rows; plain rows still work |
| `sabaa.sabaa.promotion.tests.test_return_price` | 2 | Returns against an invoice keep the original rate and still lower the count |
| `sabaa.sabaa.report.promotion_usage.test_promotion_usage` | 4 | Rows match counter with returns, cancels excluded, filter required, read permission checked |

## 4. Edge cases and where they are pinned

| Case | Expected | Pinned by |
|---|---|---|
| Two sales at the same moment at 98 of 100, 2 each | One succeeds, one is refused | Row lock in `before_submit` (`test_block_uses_locked_count`). Manual M6. |
| Same item in Pcs and Ctn rows | Each UOM counts on its own row | `test_submit_counts_on_matching_uom_row_only` |
| Pre-Order SO invoiced later | Counted once | `test_invoice_from_sales_order_is_not_counted_again` |
| Linked return after the end, days left | Row and promotion Active again | `test_linked_return_reopens_promotion` |
| Return with no link to a promoted row | No change | `test_standalone_return_is_ignored` |
| Draft held over the end | Normal price on save or submit | `test_draft_submitted_after_row_end_uses_normal_price` |
| Limit lowered below sold | Save refused | `test_limit_cannot_go_below_sold` |
| User edits an owned Pricing Rule | Save refused | `test_manual_edit_of_owned_rule_is_refused` |
| Invoice or Delivery Note made from a Sales Order after the promotion ended | Keeps the ordered promotion price, not counted | `test_ordered_price` |
| Existing Pricing Rule without a promotion | No change in behavior | `test_plain_rule_is_ignored`, `test_plain_rule_untouched`, `test_plain_rule_can_still_be_edited` |

## 5. Manual checks (staging, Phase 5)

Use one test item with Pcs and Ctn prices in the Mobile App's default price list. Record document names in the progress file.

| ID | Steps | Expected |
|---|---|---|
| M1 | Create a promotion, 2 days: row 1 item Pcs, rate 8, limit 10. Row 2 item Ctn, 10% off, limit 2. Submit. | End date is start + 1 day. Status Active. Two Pricing Rules exist, each linked to the promotion. |
| M2 | Desk: invoice 10 Pcs, then 2 Ctn. | Row 1 ends after the first invoice, row 2 after the second. Status "Ended - Quantity Reached". |
| M3 | New promotion, 1 day. Run `bench --site <site> execute sabaa.sabaa.promotion.expiry.end_expired_promotions` the next day. Then raise the days to 5. | Status "Ended - Expired", then Active again with a new end date. |
| M4 | Mobile App, Van Sales user: open the catalogue for the promoted item. | Pcs shows rate 8. Ctn shows 10% off. |
| M5 | Mobile App, Van Sales user: sell 3 Pcs. Pre-Order user: order 2 Pcs. Then try to sell 6 Pcs. | The first two pass at the promotion price. The third fails with "Only 5 Pcs ... are left". |
| M6 | Two salesmen sell the last 2 Pcs, 2 each, at about the same time from the Mobile App. | One sale passes, one fails with the remaining-quantity message. |
| M7 | Desk: make a credit note against the M2 Pcs invoice for 3 Pcs while days are left. | Row 1 sold goes from 10 to 7. Promotion Active again. |
| M8 | Desk: save a draft invoice while row 1 is active. End row 1 with another invoice. Submit the draft. | The row uses the normal price. A message names the row. |
| M9 | Desk: Pre-Order Sales Order for 2 Pcs while row 1 is active. End the promotion (cancel it or let it expire). Make an invoice from the order, and separately a Delivery Note and then an invoice from that note. Then try to change the UOM of one draft invoice row to Ctn and save. | Both invoices and the note keep the ordered promotion rate. Row 1 sold does not change. ERPNext refuses the UOM change on a row made from the order ("UOM must be equal to ..."). (Q15, design 6.7a.) |
| M10 | Browser: create a promotion and check the form; open the Promotion Usage report from the submitted promotion; click a document link; open the Sales Promotion list. | The UOM list shows only the item's UOMs. Rate or Discount % shows by the row's type. The report opens with the promotion filter set. Links open in a new tab. List colors: Active blue, Ended - Quantity Reached orange, Ended - Expired gray, Draft red, Cancelled gray. |
