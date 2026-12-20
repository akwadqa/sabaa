# Promotion Usage: Document Type Filter and Value: Plan

Steps use checkboxes (`- [ ]`). Tick each step when it is done.

**Goal:** The Promotion Usage report shows either the Sales Invoices or the Sales Orders of a promotion, default Sales Invoice, with Rate and Value (Qty x Rate) columns and a total row.

**Spec:** [design.md](design.md) · **Progress:** [progress.md](progress.md)

## Constraints

- App `sabaa`, module `Sabaa`. Branch `claude/tender-ride-hwu57s` from `develop`, draft PR to `develop`.
- Conventional Commits, type `fix`, scope `promotion-usage`.
- No change to how the counter counts (`get_sold_qty`), the limit check or the promotion status.
- `FrappeTestCase`, ruff with tabs, prettier for JavaScript.

## Files

| File | Change |
|---|---|
| `sabaa/sabaa/promotion/counter.py` | `_get_queries(invoices_from_orders=False)`; `get_document_rows(document_type)` replaces `get_counted_rows` and adds rate and currency |
| `sabaa/sabaa/report/promotion_usage/promotion_usage.py` | Document Type filter, Rate and Value columns, value per row |
| `sabaa/sabaa/report/promotion_usage/promotion_usage.js` | Document Type filter, default Sales Invoice |
| `sabaa/sabaa/report/promotion_usage/promotion_usage.json` | `add_total_row: 1` |
| `sabaa/patches/enable_promotion_usage_total_row.py`, `sabaa/patches.txt` | Turn on the total row on sites where the report exists |
| `sabaa/sabaa/report/promotion_usage/test_promotion_usage.py` | Tests below |
| `docs/promotion-limits-user-guide.md` | Section 8 |

## Steps

### 1. Spec

- [x] Write design, plan and progress.

### 2. Counter

- [x] `_get_queries` takes `invoices_from_orders`; with `True` the invoice query drops the `so_detail` condition. `get_sold_qty` calls it without the switch.
- [x] `get_document_rows(document_type)`: Sales Invoice gives sales and credit notes, Sales Order gives orders; each row has rate and currency.

### 3. Report

- [x] Filter `document_type` (Select: Sales Invoice, Sales Order; required, default Sales Invoice) in the JS; the server treats a missing value as Sales Invoice and refuses any other value.
- [x] Columns Rate and Value (Currency, options `currency`); the Rate cell of the total row is empty (JS hook and formatter).
- [x] Value = Qty x Rate, rounded to the precision of Sales Invoice Item `amount`.
- [x] `add_total_row: 1` in the report JSON, and a patch for existing sites.

### 4. Tests

- [x] An invoice made from a Sales Order shows in the Sales Invoice view; the order shows only in the Sales Order view.
- [x] An empty or missing Document Type shows Sales Invoices only.
- [x] Value = Qty x Rate on each row; a credit note's value is negative.
- [x] The summary's Sold does not change with the filter.
- [x] An unknown Document Type is refused.
- [x] The existing report tests and the promotion counter tests still pass.

### 5. Docs and PR

- [x] User guide section 8.
- [x] ruff and prettier.
- [x] Draft PR to `develop`: PR #22.
- [ ] Browser check on a site with promotion data (staging, with Afnan's go-ahead).
