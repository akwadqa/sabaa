# Promotion Usage: Document Type Filter and Value

**Status:** Draft, waiting for Afnan's review.

**Plan:** [plan.md](plan.md) · **Progress:** [progress.md](progress.md)

**Related:** Sales Promotion with quantity and validity limits (`2dd41eb`, PR #13). Its spec is in `docs/superpowers/specs/promotion-limits/`.

## Why

The request (2026-12-20), for the **Promotion Usage** report:

1. Add a **Document Type** filter (Sales Order / Sales Invoice) and show Sales Invoices in the report. Default: Sales Invoice.
2. Add a **Value** column (Qty x Rate) with a total.

Today the report lists the rows that the promotion counter adds up. The counter counts a sale once: on the Sales Order when there is one, otherwise on the Sales Invoice. So an invoice made from a Sales Order never shows in the report. A user who sells through orders sees only orders, and cannot follow the invoices of a promotion. The report also shows quantities only, not what the promotion sold for.

This is a fix to the report. The counter, the limit check and the promotion status do not change.

## Current behaviour

`PromotionRow.get_counted_rows()` in `sabaa/sabaa/promotion/counter.py` returns, for one promotion row (item and UOM), the rows of:

| Query | Rows |
|---|---|
| sold | Submitted Sales Invoices, not returns, with the promotion's rule, **not made from a Sales Order** (`so_detail` empty) |
| ordered | Submitted Sales Orders with the promotion's rule |
| returned | Submitted credit notes linked to a submitted invoice row that has the promotion's rule |

The report shows all three together, sorted by date and document.

## Decisions

1. **Document Type filter.** Select field `document_type` with the options Sales Invoice and Sales Order, required, default Sales Invoice. It sits after the Sales Promotion filter. An empty option that showed both types was tried on staging and removed (Afnan, 2026-12-20): an order and the invoice made from it both showed, so the total counted the sale twice (SPROMO-2026-00005: 10 instead of 5). The server treats a missing value as Sales Invoice.
2. **Sales Invoice rows.** Every submitted Sales Invoice row (not a return) whose `pricing_rules` holds one of the promotion row's rules, **including invoices made from a Sales Order**, plus the submitted credit notes linked to such a row (negative quantity). The rules are those of the promotion and of the promotions it was amended from, as the counter uses.
3. **Sales Order rows.** Every submitted Sales Order row with one of the rules, as today.
4. **Rate and Value columns.** After Qty: **Rate** (the row's selling rate in the document currency) and **Value** = Qty x Rate. A credit note has a negative quantity, so its value is negative and lowers the total. Both columns are Currency in the document's currency.
5. **Total row.** The report turns on Frappe's total row. Qty and Value are summed; the Rate cell of the total row is empty. Frappe's `disable_total` does not work here: frappe-datatable 1.22 links each column to the wrong `column` object, so Frappe's check never sees the flag, and staging showed a summed Rate. The report's JS therefore wraps the `columnTotal` hook (`get_datatable_options`) to return an empty Rate total, and its formatter leaves the Rate cell empty in the total row (the row without data). The Export menu builds its total on the server, which still sums Rate; a Frappe limit we accept. Frappe keeps `add_total_row` from the database when it syncs a standard report, so a patch, `enable_promotion_usage_total_row`, turns it on for sites where the report exists.
6. **Summary unchanged.** Quantity Limit, Sold, Status, End Date and Ended On stay as they are. Sold is the counter's figure for the whole promotion. It is not the Qty total of either view: the Sales Order view does not show direct invoices, and the Sales Invoice view does not show orders that are not invoiced yet.
7. **Counter unchanged.** `get_sold_qty` keeps its queries. The report reads the same queries through a new method with one switch that keeps invoices made from orders. The old `get_counted_rows` is replaced, since the report was its only caller.

## Out of scope

- Value in company currency (`base_rate`). Saba sells in QAR only; if a second currency appears, a Base Value column can follow.
- Delivery Notes and POS Invoices. The counter does not count them.
- Arabic labels: the report's existing strings have none yet; this follows the promotion feature's translation work.

## Risks

- An invoice made from an order now shows in the Sales Invoice view although the counter counted the order. That is the point of the view, and decision 6 explains why its total can differ from Sold.
- Over-billing: an invoice that bills more than its order shows its full quantity. The counter does not count the extra quantity (promotion user guide, section 9).
