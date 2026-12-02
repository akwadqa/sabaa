# Promotion Limits: Design

Status: decisions confirmed by the user on 16 Nov 2026. Sources: the answers saved in the analysis Artifact (https://claude.ai/artifact/BarJGt72JU18kamni8ubYm) and four follow-up answers in the conversation.

## 1. Intent

The original ticket asked for quantity limits on sales transactions per salesman. The client then gave the real requirement: a promotion with two end conditions.

- **Validity period:** the promotion ends after a set number of days, for example 7.
- **Sales quantity:** the promotion ends when a set quantity is sold under it, for example 100 units.

The promotion becomes inactive automatically when the first of the two conditions is met. Limits apply to the promotion, not to a salesman or a transaction. Sales from the ERP desk and from the Mobile App count toward the same limits.

The client describes a promotion like this: "item X price is Y for N days".

## 2. Goals, non-goals and anti-goals

Goals:

- A user creates a Sales Promotion with a start date, a number of days and item rows. Each row has an item, a UOM, a quantity limit and a promotion price.
- The system counts the quantity sold for each row from submitted documents.
- A row ends when its quantity is reached. The promotion ends when its days pass or when every row has reached its limit.
- A sale that would go over a row's remaining quantity is refused, in the ERP and the Mobile App.
- A linked return or a cancel gives quantity back and can reopen a row and the promotion while days are left.
- A user can extend a promotion by raising its days.

Non-goals:

- Limits per salesman or per transaction.
- Free-item (buy X, get Y) promotions.
- Changes to the Mobile App front-end or the Mobile APIs.
- Notifications when a promotion ends.
- Role permissions in code. Administrators set the roles from the desk.

Anti-goals (the feature fails if one of these happens, even when the code works):

- The sold quantity drifts from the real submitted documents, for example after a cancel, a return or two submits at the same moment.
- Two salesmen together sell more than a row's limit at the promotion price.
- An existing Pricing Rule changes its behavior.

## 3. Current state (verified on sabaa.local, 16 Nov 2026)

Data:

- 1 Pricing Rule (`PRLE-0001`, a test rule). 0 Promotional Schemes. 0 Coupon Codes.
- 0 Sales Order Item rows and 0 Sales Invoice Item rows carry `pricing_rules`.
- About 9,700 Sales Invoices. Most are direct invoices with `update_stock = 1`. Only 4 invoice rows have `so_detail`.
- 48 Sales Orders. They are the Pre-Order flow: the order is submitted (docstatus 1) in the workflow state "Waiting For Approval". A Sales Supervisor then approves or cancels it.
- Invoice rows are mostly in Ctn (21k rows). Item stock UOM is mostly Pcs.
- `tabItem Price` has 0 rows on the local copy, but 35k invoice rows have `price_list_rate`. The local copy is partial.

Code:

- All Mobile sales use `van_sales.van_sales.van_sales.api.orders.create_invoice` (`orders.py:364-480`). A Pre-Order user gets a Sales Order. Other users get a Sales Invoice with `update_stock = 1`. The endpoint calls `set_missing_values`, then `insert()`, `submit()` and `frappe.db.commit()`. It does not set `ignore_pricing_rule`. An exception in `submit()` returns an error to the app.
- Mobile returns use `van_sales/api/returns.py:create_return_order`. A linked return sets `sales_invoice_item` to the original row (`returns.py:215`). Desk returns set it too (`erpnext/controllers/sales_and_purchase_return.py:711`).
- ERPNext applies Pricing Rules on the server in `AccountsController.set_missing_item_details`. A rule with a rate or a discount replaces the rate that the app sent (`erpnext/controllers/taxes_and_totals.py:211-221`).
- A Pricing Rule item row can name a UOM. The rule then matches only rows in that UOM (`erpnext/accounts/doctype/pricing_rule/utils.py:130-146`).
- Pricing Rule has `valid_from`, `valid_upto` and `disable`. It has no counter for the quantity sold under the rule.
- A document row stores the applied rules in `pricing_rules` (a JSON list as text). The parent stores them in the `Pricing Rule Detail` table.
- On a server save, ERPNext reuses the rules already on a row and does not check `disable` or the dates again (`pricing_rule.py:493-497`).
- sabaa sets `under_price_list_rate_detected` on a Sales Invoice when a row rate is below the price list rate (`sabaa/override/sales_invoice_under_price_list.py`).
- sabaa has no `scheduler_events` yet.

## 4. Decisions

| Q | Question | Decision |
|---|---|---|
| Q1 | What counts as sold | Submitted Sales Invoice rows and submitted Sales Order rows that carry the row's rule. An invoice row made from a Sales Order (`so_detail` set) does not count again. |
| Q2 | Returns and cancels | Sales under a promotion that was cancelled and amended keep counting toward the amended promotion. A cancel of a sales document lowers the count. A return lowers the count only when its row links to a counted invoice row (`sales_invoice_item`). If days are left and the count goes below the limit, the row and the promotion become active again. |
| Q3 + Q4 | Unit and scope | A limit per item and UOM. Each promotion row is one item and one UOM. Sales in other UOMs of the item do not match the row. |
| Q5 | The sale that crosses the limit | Refused, in the ERP and the Mobile App. The message gives the remaining quantity. |
| Q6 | Promotion type | Price only: a fixed rate or a discount percentage. Free items are out of scope. |
| Q7 | Validity input | Start date plus a number of days. The system calculates the end date. A user can extend the promotion by raising the days. |
| Q8 | Mobile App | No Mobile change. |
| Q9 | Set up and notice | No notification. No role permissions in code. The DocType ships with System Manager only. Administrators add roles from the desk. |
| Q10 | Customers | All customers. |
| Q11 | Approach | B: a new Sales Promotion DocType that owns its Pricing Rules. |
| Q12 | Overlapping promotions | Allowed. ERPNext priority picks the rule. |
| Q13 | A draft holds an ended row | On save or submit, the row goes back to the normal price, and the user sees a message. |
| Q15 | Invoice made from a Sales Order after the promotion ended | Keeps the ordered promotion price (user decision, 16 Nov 2026). Delivery Notes made from the Sales Order keep it too. |
| Q16 | Delivery Note not made from a Sales Order | Out of scope (user decision, 17 Nov 2026). The flow is retired: 3 such notes since August 2026 on the local copy. Such a note gets ERPNext's normal pricing with no block and no count; its invoice is handled like any direct invoice. |
| Q14 | "Under price list rate" flag | Rows with a Sales Promotion rule do not set the flag. |

## 5. Approaches

| | Approach | For | Against |
|---|---|---|---|
| A | Custom fields on Pricing Rule | Least code | One rule has one limit. A limit per item and UOM needs one rule per row with no parent that ties them together. |
| **B (chosen)** | Sales Promotion DocType that owns one Pricing Rule per row | One form, one status, a limit per row, list by status | More code. The Pricing Rules must stay in step with the promotion. |
| C | Promotional Scheme plus counter | Slabs | To disable it, the scheme must be saved, which rewrites its rules. |

## 6. Design

### 6.1 DocTypes

**Sales Promotion** (new, module Sabaa, submittable, naming `SPROMO-.YYYY.-.#####`, title field `title`, track changes). The name does not clash with ERPNext ("Promotional Scheme") or Frappe.

| Fieldname | Type | Rule |
|---|---|---|
| `title` | Data | Mandatory, in list view, search field |
| `company` | Link Company | Mandatory, default user company |
| `status` | Select | `Draft`, `Active`, `Ended - Expired`, `Ended - Quantity Reached`, `Cancelled`. Read only, no copy, in list view and standard filter. |
| `valid_from` | Date | Mandatory, default today, allow on submit |
| `promotion_days` | Int | Mandatory, minimum 1, allow on submit |
| `valid_upto` | Date | Read only, allow on submit. `valid_from + promotion_days - 1`. |
| `price_list` | Link Price List | Optional. Empty means all selling price lists. Filter `selling = 1`. |
| `priority` | Int | Optional, copied to every rule (ERPNext Pricing Rule priority) |
| `ended_on` | Datetime | Read only, no copy |
| `items` | Table Sales Promotion Item | Mandatory |

**Sales Promotion Item** (child table).

| Fieldname | Type | Rule |
|---|---|---|
| `item_code` | Link Item | Mandatory, in list view. Filter `is_sales_item = 1`. |
| `uom` | Link UOM | Mandatory, in list view. Must be one of the item's UOMs. |
| `rate_or_discount` | Select | `Rate`, `Discount Percentage`. Mandatory. |
| `rate` | Currency | Mandatory when `Rate`. Greater than 0. |
| `discount_percentage` | Percent | Mandatory when `Discount Percentage`. Between 0 and 100, not 0. |
| `qty_limit` | Float | Mandatory, greater than 0, in list view, allow on submit |
| `qty_sold` | Float | Read only, no copy, in list view |
| `is_limit_reached` | Check | Read only, no copy |
| `pricing_rule` | Link Pricing Rule | Read only, no copy |

One item and UOM pair can appear only once in a promotion.

**Pricing Rule custom field** (patch): `sales_promotion` (Link Sales Promotion, read only, no copy, in standard filter), inserted after `title`.

### 6.2 Pricing Rule ownership

The promotion creates and changes its rules. A user does not edit them.

- On submit: create one Pricing Rule per row and store it in `pricing_rule`. Rule values:
  - `title`: `"{promotion title} - {item_code} {uom}"`
  - `apply_on = "Item Code"`, `items = [{item_code, uom}]`
  - `selling = 1`, `price_or_product_discount = "Price"`, `company`, `for_price_list = price_list`, `priority`
  - `rate_or_discount` and `rate` or `discount_percentage` from the row
  - `valid_from`, `valid_upto` from the promotion
  - `sales_promotion` = the promotion name
  - `disable = 0`
- On update after submit (days or limits changed): write `valid_from`, `valid_upto` to every rule, then run the status rules in 6.5.
- On cancel: set `disable = 1` on every rule. Keep the rules, because submitted documents link to them.
- A Pricing Rule `validate` hook refuses a change to a rule with `sales_promotion` set, unless `frappe.flags.from_sales_promotion` is set. Message: "This Pricing Rule belongs to Sales Promotion {name}. Change the promotion instead."

The promotion writes its rules with `ignore_permissions=True`, with a comment. The rules are system records that the promotion owns, and a user without Pricing Rule access must still be able to run a promotion.

### 6.3 Counting (Sales Invoice and Sales Order `on_submit` and `on_cancel`)

**Counted rows.** One shared rule decides which document rows count. A Sales Order row counts. A Sales Invoice row counts, except a row with `so_detail` (made from a Sales Order that was already counted, directly or through a Delivery Note). A return row counts only when its `sales_invoice_item` names a submitted, non-return Sales Invoice Item row that carries the rule, with or without `so_detail`. A return row's `qty` is negative. The block (6.4) and the draft guard (6.7) use the same rule.

**Which row.** A rule on a document row resolves to the live promotion row: follow `amended_from` forward from the rule's promotion through submitted and cancelled amendments, and take the matching `item_code` + `uom` row of the last submitted promotion (user decision, 16 Nov 2026: sales under a cancelled and amended promotion keep counting toward the amended one). Returns read their rules from the original row.

**Steps.** For each live row, sorted by (live promotion name, rule name):

1. Lock the parent Sales Promotion, then the row (`for_update`). Every writer takes locks in this order: promotion, rows, Pricing Rules.
2. Add the document's counted `qty` for this live row to the locked `qty_sold` on submit, and subtract it on cancel.
3. Store `qty_sold`, then run the status rules in 6.5 (`refresh_promotion`).

**Why a delta.** MariaDB runs REPEATABLE-READ. A SUM over the sales tables inside the request reads an old snapshot and misses sales committed in the meantime, so a recount from rows would lose counts. The locked `qty_sold` is a current read. A locking SUM would deadlock with the sale that holds the promotion lock.

**Full recount.** `PromotionRow.get_sold_qty()` sums all counted rows of every rule in the amendment chain. It runs when an amended promotion is submitted (no sale can hold its rows yet) and feeds the Promotion Usage report.

**Lock conflict.** With `innodb_snapshot_isolation = ON`, a sale that read before another sale committed fails when it takes the lock. The block and the count turn that error into: "Another sale of this promotion is being saved at the same time. Send the order again." (`PromotionLimitError`).

### 6.4 Block at the limit (Sales Invoice and Sales Order `before_submit`)

Skip returns. For each live row that the document touches, in the order of 6.3:

1. Lock the promotion and the row as in 6.3 step 1. The lock holds until the end of the transaction, so the count in `on_submit` runs under the same lock.
2. `remaining = qty_limit - qty_sold`.
3. Sum the document's counted `qty` (6.3 counted rows) on rows whose rules resolve to this live row. Invoice rows made from a Sales Order do not count, so invoicing a counted Pre-Order is never refused. If the sum is above `remaining`, refuse the submit with `frappe.throw(msg, exc=PromotionLimitError)`:
   "Only {remaining} {uom} of {item_code} are left at the promotion price in {promotion title}. Lower the quantity to {remaining} or less."

A Mobile sale gets the same message as an error. The salesman lowers the quantity and sends the order again.

### 6.5 Status rules

Row:

- `is_limit_reached = 1` when `qty_sold >= qty_limit`. Otherwise 0.
- The rule is disabled when the row has reached its limit, or the promotion is not `Active`. Otherwise the rule is enabled.

Promotion (checked after every count, on update after submit and in the daily job):

| From | To | When |
|---|---|---|
| Draft | Active | Submit |
| Active | Ended - Quantity Reached | Every row has reached its limit |
| Active | Ended - Expired | `valid_upto < today()` |
| Ended - Quantity Reached | Active | A row is below its limit and `valid_upto >= today()` (cancel, linked return, or a raised limit) |
| Ended - Expired | Active | `valid_upto >= today()` after the days are raised, and a row is below its limit |
| Draft, Active, Ended - * | Cancelled | Cancel |

`ended_on` is set when the promotion enters an Ended status and cleared when it becomes Active again. When both end conditions hold, `Ended - Expired` wins. The controller refuses any other change to `status`. A user cannot lower `qty_limit` below `qty_sold`.

### 6.6 Daily job

`sabaa.sabaa.promotion.expiry.end_expired_promotions` runs daily. It loads every `Active` promotion with `valid_upto < today()` and runs the status rules. New rows stop matching an expired rule at once because of the ERPNext date filter. The job makes the status and the rules match that state.

### 6.7 Guard for ended rows (Sales Invoice and Sales Order `before_validate`)

Skip returns, and skip Sales Invoice rows made from a Sales Order (6.3 counted rows: they keep the price they were ordered at). For each other row whose `pricing_rules` contains a Sales Promotion rule that is disabled, or whose `valid_upto` is before the document date (`posting_date` or `transaction_date`):

1. Remove that rule from the row `pricing_rules`, and remove the matching `Pricing Rule Detail` row.
2. When a stripped rule is Rate-type, get the normal price list rate again (`erpnext.stock.get_item_details.get_price_list_rate`, as ERPNext does when it removes a rate rule: the document's price list first, then the Selling Settings default when `fallback_to_default_price_list` is on) and set `price_list_rate`. A Rate-type rule writes its rate into `price_list_rate`, so keeping the old value would sell at the promotion price with no rule and no count. A Discount rule keeps `price_list_rate`. If a Rate-type row's item has no price, refuse the save (`PromotionLimitError`): "Row {idx} ({item_code}): the promotion has ended and the item has no price in price list {price_list}. Add an Item Price for this item, or remove the row and add it again."
3. Set `discount_percentage = 0`, `discount_amount = 0` and `rate = 0`. ERPNext then sets `rate` from `price_list_rate`, or applies another rule that matches (for example the amended promotion's rule).
4. Show one message that lists the changed rows: "Row {idx} ({item_code}): the promotion has ended for this row."

The block (6.4) also refuses with the retry message when the locked row's promotion is no longer Active, which closes the window between the guard's unlocked read and the lock.

### 6.7a Keep the ordered price (Sales Invoice and Delivery Note `before_validate`)

When ERPNext maps a Sales Order to a Sales Invoice or Delivery Note after the promotion ended, it looks for rules again, finds the rule disabled or out of date, and re-prices the row at the normal price. For each row with `so_detail` whose Sales Order Item carries a Sales Promotion rule that the row no longer carries:

1. Copy `pricing_rules`, `price_list_rate`, `rate`, `discount_percentage` and `discount_amount` from the Sales Order Item, and add the matching `Pricing Rule Detail` row.
2. Do this only when the row lacks the Sales Order row's promotion rule. Skip documents with `ignore_pricing_rule` set: that is how a user sets another price (ERPNext re-applies a rule's discount on every save while the row carries the rule).

The restore also works the other way: when the mapped row picked up a Sales Promotion rule that the Sales Order row does not carry (the order was placed at the normal price and invoiced during a promotion), the hook removes that rule and its `Pricing Rule Detail` row and copies the order row's price back. Rows made from an order never count, so a promotion price they did not order would be sold uncounted.

ERPNext's validate reuses rules that are already on a row without checking the end date, so the restored price stays. These rows do not count (6.3) and the guard (6.7) skips them. Plain Pricing Rules are left to ERPNext.

### 6.7b Update Items on a submitted Sales Order

ERPNext "Update Items" saves a submitted Sales Order as an update after submit, so the guard, the block and the count do not run. ERPNext saves and deletes the order rows one by one before it saves the order, so the checks sit on Sales Order Item: `before_update_after_submit` refuses a qty change and `before_cancel` refuses removing a row. Together they refuse a change of `qty`, or an added or removed row, on rows that carry a Sales Promotion rule: "Row {idx} ({item_code}) has a promotion price. Quantities on promotion rows cannot be changed with Update Items. Cancel and amend the order instead." Other rows keep working.

### 6.7c Returns keep the original price

A return made against an invoice (`is_return` and `return_against` set) gets `ignore_pricing_rule = 1` in `before_validate`, as ERPNext desk returns do. The Mobile return API copies the original rate, and an active promotion must not re-price the refund. On ERPNext 15.124.5 a return row's negative qty already stops rules from matching, so this is a safeguard against a future ERPNext change. Counting still reads the original row's rules (6.3).

### 6.8 "Under price list rate" flag

`validate_under_price_list_rate` skips a row when its `pricing_rules` contains a rule with `sales_promotion` set.

### 6.9 Promotion Usage report

A Script Report "Promotion Usage" in module Sabaa, ref DocType Sales Promotion:

- Filters: `sales_promotion` (Link, mandatory), `item_code` (optional).
- One row per counted document row: promotion row (item, UOM), document type, document, date, customer, qty (returns negative).
- Report summary: per promotion, limit total, sold total, status, end date, ended on.
- The Link columns open the linked form in a new browser tab (Frappe below v16 rule).
- The report JSON lists System Manager only. Administrators add roles from the desk.

## 7. Effects

- Existing Pricing Rules have no `sales_promotion`, so no existing behavior changes.
- A Mobile sale over a row's remaining quantity fails with the message from 6.4. The salesman must lower the quantity.
- When a Mobile sale gets a promotion, the server rate replaces the rate that the app sent.
- The Mobile catalogue asks for a price per item and UOM (`inventory.py:24-82`). A promotion row in Ctn therefore shows its price on the Ctn entry only.
- When a row reaches its limit, its rule is disabled, so the catalogue and new sales go back to the normal price for that item and UOM.
- Each submit and cancel with a promotion rule adds one lock and three sum queries per rule.
- A deploy needs `bench migrate` (DocTypes, patch, report) and `bench restart` (hooks, scheduler). Administrators then add roles to Sales Promotion and Promotion Usage from the desk.

## 8. Constraints

- App `sabaa`, module `Sabaa`, branch `feat/promotion-limits`. Ruff config in `pyproject.toml`: tabs, double quotes, line length 110, target py310.
- No fixtures. The custom field comes from a patch with `create_custom_fields(..., update=True)`.
- No Frappe `Workflow`. The status is a Select called `status` with controller rules.
- No `frappe.db.commit()` or `frappe.db.rollback()` in app code.
- Query builder (`frappe.qb`) or ORM. No raw SQL strings.
- `ignore_permissions=True` only for the rule writes in 6.2 and the system updates in 6.3 to 6.6, each with a comment.

## 9. Left to the builder

- Labels, descriptions and form layout (sections and columns) of the two DocTypes.
- List view indicator colors for `status`.
- Query builder details, inside the rules in 6.3.
