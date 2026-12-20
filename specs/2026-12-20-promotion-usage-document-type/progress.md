# Promotion Usage: Document Type Filter and Value: Progress

**Spec:** [design.md](design.md) · **Plan:** [plan.md](plan.md)

Branch: `claude/tender-ride-hwu57s` from `develop`. Draft PR #22 to `develop`.

**Next step:** Afnan reviews the spec and the draft PR, then a browser check on staging.

## Status

| Step | Status | Notes |
|---|---|---|
| 1. Spec | Done | Draft, not yet approved |
| 2. Counter | Done | On the draft PR; not yet on a server |
| 3. Report | Done | On the draft PR; not yet on a server |
| 4. Tests | Done | 8 report tests pass locally |
| 5. Docs and PR | Draft PR open | Browser check waits for staging |

## 2026-12-20: spec

- Done: design, plan and progress from the request. The report showed only the rows the counter counts, so invoices made from a Sales Order never appeared.

## 2026-12-20: filter, Rate and Value, total row

- Done: the counter's `_get_queries` takes `invoices_from_orders`; `get_sold_qty` does not pass it, so the count is unchanged. `get_document_rows(document_type)` replaces `get_counted_rows` and adds rate and currency. The report has the Document Type filter (Sales Invoice by default, Sales Order), Rate and Value columns in the document currency, rows sorted by date and document across the promotion's rows, and a total row. Frappe keeps `add_total_row` from the database for a standard report, so the patch `enable_promotion_usage_total_row` turns it on.
- Verified on a local bench (Frappe 15, ERPNext 15, a test site with a Saba-like company, price list and item group added): 8 report tests pass (4 new). The promotion tests still pass: counter 22, block 11, expiry 7, rules 11, ordered price 8, free line 3, price flag 3, return price 2, update items 3. `test_guard` has 4 errors from the test site's data (no price list `Cash Market`, a due date check); `develop` without this change has the same 4. Through `frappe.desk.query_report.run` with sample data (an order of 20 invoiced in full, a direct invoice of 30, a credit note of 5, rate 9): the Sales Invoice view shows the three invoices with Total Qty 45 and Value 405; the Sales Order view shows the order with 20 and 180. After `migrate` the patch turned the total row on. ruff and prettier pass.
- Not verified: the screen in a browser (the local bench has no built assets). Arabic labels.
