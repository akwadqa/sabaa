# Promotion Usage: Document Type Filter and Value: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md)

Branch: `claude/tender-ride-hwu57s` from `develop`. Draft PR #22 to `develop`.

**Next step:** Afnan checks the filter and the total row on staging in the browser.

## Status

| Step | Status | Notes |
|---|---|---|
| 1. Spec | Done | Draft, not yet approved |
| 2. Counter | Done | On staging since 2026-12-20 |
| 3. Report | Done | On staging since 2026-12-20 |
| 4. Tests | Done | 8 report tests pass locally |
| 5. Docs and PR | Draft PR open, on staging | Browser check on staging to do |

## 2026-12-20: spec

- Done: design, plan and progress from the request. The report showed only the rows the counter counts, so invoices made from a Sales Order never appeared.

## 2026-12-20: filter, Rate and Value, total row

- Done: the counter's `_get_queries` takes `invoices_from_orders`; `get_sold_qty` does not pass it, so the count is unchanged. `get_document_rows(document_type)` replaces `get_counted_rows` and adds rate and currency. The report has the Document Type filter (Sales Invoice by default, Sales Order), Rate and Value columns in the document currency, rows sorted by date and document across the promotion's rows, and a total row. Frappe keeps `add_total_row` from the database for a standard report, so the patch `enable_promotion_usage_total_row` turns it on.
- Verified on a local bench (Frappe 15, ERPNext 15, a test site with a Saba-like company, price list and item group added): 8 report tests pass (4 new). The promotion tests still pass: counter 22, block 11, expiry 7, rules 11, ordered price 8, free line 3, price flag 3, return price 2, update items 3. `test_guard` has 4 errors from the test site's data (no price list `Cash Market`, a due date check); `develop` without this change has the same 4. Through `frappe.desk.query_report.run` with sample data (an order of 20 invoiced in full, a direct invoice of 30, a credit note of 5, rate 9): the Sales Invoice view shows the three invoices with Total Qty 45 and Value 405; the Sales Order view shows the order with 20 and 180. After `migrate` the patch turned the total row on. ruff and prettier pass.
- Not verified: the screen in a browser (the local bench has no built assets). Arabic labels.

## 2026-12-20: on staging

- Done: as Afnan asked. Staging (develop.akwad.qa, `saba-bench`, site `sabaa.akwad.qa`) runs the `staging` branch. The first merge try stopped on `patches.txt`, because staging also added patches at its end; commit 3902186 moves this patch higher, and the branch then merges cleanly with `staging` and `develop`. Backup first: `20261220_142137-sabaa_akwad_qa-database.sql.gz`. Merged on the server as a8f0a90; the uncommitted deleted `hr_dashboard` workspace file was not touched. Then the report reloaded, the patch `enable_promotion_usage_total_row` run, cache cleared, `saba-bench` web and workers restarted.
- Verified on staging: the report has the total row on and the patch is in the Patch Log. Through the report API on SPROMO-2026-00001: the Sales Invoice view shows 2 rows (Total Qty 3, Value 140), the Sales Order view 3 rows (Qty 30, Value 2120). Ping answers 200.
- Not verified: the screen in the browser.
- Later the same day, as Afnan asked, the server's `staging` was pushed to GitHub from the server (fast-forward `6377612..a8f0a90`).

## 2026-12-20: empty Document Type shows both

- Done: as Afnan asked, the Document Type filter has an empty option that shows Sales Invoices and Sales Orders together. The default stays Sales Invoice. The filter is no longer required; a missing value also shows both. With both, an order and the invoice made from it each show, so the totals count that sale twice (design decision 1, user guide).
- Verified: 8 report tests pass locally (the default-view test is replaced by one for the empty option). ruff and prettier pass.
- On staging since 2026-12-20: backup `20261220_143331-sabaa_akwad_qa-database.sql.gz`, merged on the server as 440c8c2 (the deleted `hr_dashboard` file untouched), cache cleared, `saba-bench` web and workers restarted, `staging` pushed to GitHub (`a8f0a90..440c8c2`). Through the report API on SPROMO-2026-00001: empty shows 5 rows (Qty 33, Value 2260), Sales Invoice 2 (3, 140), Sales Order 3 (30, 2120). Ping answers 200.
- Not verified: the screen in the browser.

## 2026-12-20: required filter, no Rate total

- Done: as Afnan asked after checking staging. (1) The empty Document Type option is removed and the filter is required again: with both types, SPROMO-2026-00005 showed an order and its invoice and a total of 10 instead of 5. (2) The total row summed Rate on staging although the column had `disable_total`. Cause: frappe-datatable 1.22 sets each column's `column` link from the wrong list, so Frappe's `report_column_total` never sees the flag. The report's JS now wraps the `columnTotal` hook to return an empty Rate total, and its formatter leaves the Rate cell empty in the total row.
- Verified: 8 report tests pass locally (the default-view test is back: empty or missing shows invoices only). ruff and prettier pass.
- On staging since 2026-12-20, as Afnan asked, without a backup (Afnan: not needed for this change): merged on the server as 174de9d (the deleted `hr_dashboard` file untouched), cache cleared, `saba-bench` web and workers restarted, `staging` pushed to GitHub (`440c8c2..174de9d`). On SPROMO-2026-00005, every Document Type value (empty included) gives 1 row with Qty 5 and Value 100. The served report script has the new hook and only the two options. Ping answers 200.
- Not verified: the total row in a browser (the JS change).
