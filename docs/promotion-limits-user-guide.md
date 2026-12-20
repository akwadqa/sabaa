# Sales Promotions: User Guide

A Sales Promotion sets a special price for items for a number of days. Each item row also has a quantity limit. The promotion stops automatically when its days end or when its quantity is sold, whichever comes first.

The promotion works the same for sales in the ERP and in the Mobile App.

## 1. Before you start

An administrator must give your role access, because the system gives access to System Manager only:

1. Open **Role Permission Manager**.
2. Give the sales roles that set up promotions access to **Sales Promotion** (read, write, create, submit, cancel, amend).
3. Give the roles that follow promotions access to the **Promotion Usage** report.

Each promoted item must have a price in the selling price list (Item Price). Without a price, the system cannot go back to the normal price when the promotion ends.

## 2. Create a promotion

1. Open **Sales Promotion** and click **New**.
2. Enter a **Title**, for example "Juice week".
3. Enter the **Valid From** date and the **Promotion Days**. The system calculates **Valid Upto**.
   - Example: Valid From 1 Dec, 7 days. The promotion is valid from 1 Dec to 7 Dec.
4. Optional: choose a **Price List** to limit the promotion to one price list, and a **Priority** from 1 to 20.
5. Add one row for each item and unit:
   - **Item** and **UOM**. The UOM list shows only the units of that item.
   - **Rate or Discount**: choose **Rate** for a fixed price, or **Discount Percentage**.
   - **Rate** or **Discount Percentage**.
   - **Quantity Limit**, in the row's UOM.
6. Click **Save**, then **Submit**.

Example:

| Item | UOM | Rate or Discount | Value | Quantity Limit |
|---|---|---|---|---|
| Orange Juice | Pcs | Rate | 8.00 | 100 |
| Orange Juice | Ctn | Discount Percentage | 10 | 10 |

The same item can have one row per UOM. Each row has its own limit. Sales in Pcs count only toward the Pcs row.

After you submit, the status is **Active** and the price applies to new sales.

## 3. How a promotion ends

| What happens | Result |
|---|---|
| A row's sold quantity reaches its limit | That row stops. The item in that UOM goes back to the normal price. Other rows continue. |
| All rows reach their limits | Status becomes **Ended - Quantity Reached**. |
| The last valid day passes | Status becomes **Ended - Expired** the next day. |
| You cancel the promotion | Status becomes **Cancelled**. All rows stop. |

Example: limit 100 Pcs, 7 days from 1 Dec.

- 95 Pcs are sold by 3 Dec. On 4 Dec a salesman sells 5 Pcs. The row reaches 100 and stops.
- If only 60 Pcs are sold by 7 Dec, the promotion ends on 8 Dec.

The **Quantity Sold** column on each row shows the quantity sold so far.

## 4. What counts as sold

- A submitted Sales Invoice counts.
- A submitted Sales Order counts (Pre-Order). The invoice made later from that order does not count again.
- A cancel gives the quantity back.
- A credit note (return) gives the quantity back only when it is made against the promoted invoice.
- If quantity comes back while days are left, the row and the promotion become **Active** again.

## 5. What a salesman sees

- The Mobile App shows the promotion price in the product list.
- If an order asks for more than is left on a row, the system refuses it with a message such as: "Only 5 Pcs of Orange Juice are left at the promotion price in Juice week. Lower the quantity to 5 or less." The salesman lowers the quantity and sends the order again.
- If two salesmen sell the last units at the same moment, one of them can get: "Another sale of this promotion is being saved at the same time. Send the order again." Send the order again.

## 6. Change a running promotion

- **Extend it:** open the submitted promotion, raise **Promotion Days**, and click **Update**. An expired promotion becomes Active again.
- **Raise a limit:** change **Quantity Limit** on a row and click **Update**. A row that reached its limit becomes active again.
- You cannot lower a limit below the quantity already sold.
- To add or remove items, cancel the promotion and click **Amend**. Sales already made keep counting toward the amended promotion.
- On a submitted Sales Order, **Update Items** cannot change the quantity of a promotion row. Cancel and amend the order instead.

Do not edit the Pricing Rules that a promotion creates. The system refuses those changes. Change the promotion instead.

## 7. Drafts and orders after the promotion ends

- A draft invoice or order saved while the promotion was active goes back to the normal price when you save or submit it after the promotion ended. A message names the changed rows.
- An invoice or delivery note made from a Sales Order keeps the price the customer ordered at, even after the promotion ended.
- To set a different price on a document made from an order, tick **Ignore Pricing Rule** on the document. This removes the ordered promotion price from every row of that document.

## 8. Promotion Usage report

Open the report from the **Promotion Usage** button on a submitted promotion, or from the report list.

- Choose the **Document Type**: **Sales Invoice** (the default), **Sales Order**, or leave it empty to see both.
  - Sales Invoice shows every submitted invoice that used the promotion, also invoices made from a Sales Order, and their credit notes.
  - Sales Order shows every submitted order that used the promotion.
  - Empty shows both. An order and the invoice made from it then both show, so the totals count that sale twice.
- Each row is one document row: document, date, customer, item, UOM, quantity, rate and value (quantity x rate). Credit notes show a negative quantity and value.
- The total row at the bottom adds up the quantity and the value.
- Document links open in a new tab.
- The summary shows the quantity limit, sold quantity, status, end date and end time for the whole promotion. The totals do not change when you filter by item or document type.
- The sold quantity in the summary counts a sale once: on the order when there is one, otherwise on the invoice. So it can differ from the quantity total of either view: the Sales Invoice view does not show orders that are not invoiced yet, and the Sales Order view does not show invoices made without an order.

## 9. Other effects

- Invoices with promotion rows do not set the **Under Price List Rate** flag. Manual discounts on other rows still set it.
- An invoice or delivery note made from a Sales Order keeps the order's price both ways: an order placed at the normal price does not get a promotion that started later.
- A free line sent by the Mobile App (rate 0) stays free. A promotion does not price it and does not count it toward the limit. On the desk, tick **Free Item** on the row for the same result.
- A credit note made against an invoice refunds the invoice price, even when a promotion is active.
- If you invoice more than the order quantity (over-billing allowance), the extra quantity is not counted toward the promotion.
- A cancelled promotion cannot be deleted from the desk, because it and its Pricing Rules link to each other. Keep it as a record.
