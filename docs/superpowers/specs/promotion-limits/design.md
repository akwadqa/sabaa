# Promotion Limits: Design

Status: draft with recommended answers. The open questions are in the analysis Artifact (https://claude.ai/artifact/BarJGt72JU18kamni8ubYm). Where a client answer differs from a recommended answer below, update this file, the plan and the test plan.

## 1. Intent

The original ticket asked for quantity limits on sales transactions per salesman. The client then gave the real requirement: a promotion with two end conditions.

- **Validity period:** the promotion ends after a set number of days, for example 7.
- **Sales quantity:** the promotion ends when a set total quantity is sold under it, for example 100 units.

The promotion becomes inactive automatically when the first of the two conditions is met. The limit is one total for the promotion. It is not a limit per salesman or per transaction. Sales from the ERP desk and from the Mobile App count toward the same total.

## 2. Goals, non-goals and anti-goals

Goals:

- A Sales Manager sets up a promotion with a number of days and a quantity limit.
- The system counts the quantity sold under the promotion from submitted documents.
- The system ends the promotion on the first condition met, and records the reason and the time.
- A document cannot get the promotion discount after the promotion has ended.
- ERP and Mobile sales behave the same.

Non-goals:

- Limits per salesman or per transaction.
- Changes to the Mobile App front-end. Its code is not in our repositories.
- Changes to how ERPNext calculates a discount.
- Free-item (product discount) promotions. See Q6.

Anti-goals (the feature fails if one of these happens, even when the code works):

- The total sold drifts from the real submitted documents, for example after a cancel or two submits at the same moment.
- A Mobile sale fails or is blocked because of the promotion.
- An existing Pricing Rule without a promotion changes its behavior.

## 3. Current state (verified on sabaa.local, 16 Nov 2026)

Data:

- 1 Pricing Rule (`PRLE-0001`, a test rule). 0 Promotional Schemes. 0 Coupon Codes.
- 0 Sales Order Item rows and 0 Sales Invoice Item rows carry `pricing_rules`.
- 25 Sales Invoice Item rows have `is_free_item = 1`. Users set them by hand, with no rule.
- About 9,700 Sales Invoices. Most are direct invoices with `update_stock = 1`. Only 4 invoice rows have `so_detail`.
- 48 Sales Orders. They are the Pre-Order flow: the order is submitted (docstatus 1) in the workflow state "Waiting For Approval". A Sales Supervisor then approves or cancels it.
- Invoice rows are mostly in Ctn (21k rows). Item stock UOM is mostly Pcs.
- `tabItem Price` has 0 rows on the local copy, but 35k invoice rows have `price_list_rate`. The local copy is partial.

Code:

- All Mobile sales use `van_sales.van_sales.van_sales.api.orders.create_invoice` (`orders.py:364-480`). A Pre-Order user gets a Sales Order. Other users get a Sales Invoice with `update_stock = 1`. The endpoint calls `set_missing_values`, then `insert()`, `submit()` and `frappe.db.commit()`. It does not set `ignore_pricing_rule`.
- ERPNext applies Pricing Rules on the server in `AccountsController.set_missing_item_details`. A rule with a discount percentage replaces the rate that the app sent (`erpnext/controllers/taxes_and_totals.py:211-215`).
- The Mobile catalogue price comes from `van_sales/api/inventory.py:_get_uom_prices_map`. It calls `apply_price_list_on_item` with qty 1 and no customer.
- Pricing Rule ends on a date (`valid_from`, `valid_upto`) and has a `disable` flag. It has no counter for the total quantity sold under the rule. `min_qty` and `max_qty` apply to one row. `is_cumulative` sums all sales of the item, not only the sales under the rule.
- A document row stores the applied rules in `pricing_rules` (a JSON list as text). The parent stores them in the `Pricing Rule Detail` table.
- On a server save, ERPNext reuses the rules already on a row and does not check `disable` or the dates again (`pricing_rule.py:493-497`). A draft can keep a rule after the rule ends.
- sabaa sets `under_price_list_rate_detected` on a Sales Invoice when a row rate is below the price list rate (`sabaa/override/sales_invoice_under_price_list.py`).
- sabaa has no `scheduler_events` yet.

## 4. Decisions (recommended answers)

| Q | Question | Decision |
|---|---|---|
| Q1 | What counts as sold | Submitted Sales Invoice rows and submitted Sales Order rows that carry the rule. An invoice row made from a Sales Order (`so_detail` set) does not count again. |
| Q2 | Returns and cancels | Returns (`is_return = 1`) do not count. A cancel lowers the total. An ended promotion stays ended. |
| Q3 | Unit | The item stock UOM. The count uses the row field `stock_qty`. |
| Q4 | Scope | One total across all items of the promotion. |
| Q5 | The sale that crosses the limit | The whole row keeps the promotion. The total can go above the limit. The promotion ends after that submit. |
| Q6 | Promotion type | Price discount only (`price_or_product_discount = "Price"`). |
| Q7 | Validity input | Start date (`valid_from`) plus a number of days. The system calculates `valid_upto = valid_from + days - 1`. To extend, raise the days. |
| Q8 | Mobile App | Backend only. No API change. |
| Q9 | Set up and notice | Users with the Sales Manager role set up promotions. They get a system notification when a promotion ends. |
| Q10 | Customers | All customers. Customer conditions on a promotion are not blocked, but the Mobile catalogue does not show their price. |
| Q11 | Approach | A: add promotion fields to Pricing Rule. |
| Q12 | Overlapping promotions | Allowed. ERPNext priority picks the rule. Only the rules on a row count for that row. |
| Q13 | A draft holds an ended promotion | On save or submit, the row goes back to the normal price, and the user sees a message. |
| Q14 | "Under price list rate" flag | Rows with a promotion rule do not set the flag. |

## 5. Approaches

| | Approach | For | Against |
|---|---|---|---|
| **A (chosen)** | Custom fields on Pricing Rule, plus hooks and a daily job | Least code. One record is the promotion. ERPNext applies it in ERP and Mobile. | The fields sit on a standard form. |
| B | New "Sales Promotion" DocType that owns a Pricing Rule | A dedicated form and a list by status | About twice the code. Two records must stay in step. |
| C | Promotional Scheme plus a counter | Slabs | To disable it, the scheme must be saved, which rewrites its rules. "What counts" is unclear with slabs. |

## 6. Design

### 6.1 Fields on Pricing Rule

A patch adds a "Promotion Limits" section with these custom fields. The section comes before the validity section (`insert_after: "apply_recursion_over"`).

| Fieldname | Type | Rule |
|---|---|---|
| `promotion_limits_section` | Section Break | Label "Promotion Limits", collapsible |
| `is_promotion` | Check | Turns the promotion on for this rule |
| `promotion_days` | Int | Mandatory when `is_promotion` is set. Minimum 1. |
| `promotion_qty_limit` | Float | Mandatory when `is_promotion` is set. Greater than 0. Label "Quantity Limit (Stock UOM)". |
| `promotion_column_break` | Column Break | |
| `promotion_qty_sold` | Float | Read only, no copy |
| `promotion_status` | Select | `Active`, `Ended - Expired`, `Ended - Quantity Reached`. Read only, no copy, in list view and standard filter. |
| `promotion_ended_on` | Datetime | Read only, no copy |

The status field is called `promotion_status`, not `status`. A field called `status` on a standard DocType can clash with core code that reads `doc.status`.

### 6.2 Promotion setup (Pricing Rule `validate`)

When `is_promotion` is set:

1. `selling` must be 1, `price_or_product_discount` must be `Price`, and `apply_on` must not be `Transaction`.
2. `valid_from` is mandatory. The system sets `valid_upto = add_days(valid_from, promotion_days - 1)`.
3. `promotion_qty_limit` cannot go below `promotion_qty_sold`.
4. Status rules:
   - A new promotion, or one with no status, gets `Active`.
   - An ended promotion goes back to `Active` only when `valid_upto >= today()`, `promotion_qty_sold < promotion_qty_limit`, and the user cleared `disable`. Otherwise the save is refused.
   - A user cannot set `promotion_status` by hand. The field is read only, and the server keeps the stored value.
5. When the user clears `is_promotion`, the promotion fields stay as a record. Counting and expiry stop for that rule.

### 6.3 Counter (Sales Invoice and Sales Order `on_submit` and `on_cancel`)

1. Get the promotion rules on the document: read every row's `pricing_rules` with `erpnext.accounts.doctype.pricing_rule.utils.get_applied_pricing_rules`, and keep the rules with `is_promotion = 1`.
2. Skip the document when it has no promotion rules. Also skip returns (`is_return = 1`).
3. For each rule, in name order:
   1. Lock the rule row: `frappe.db.get_value("Pricing Rule", name, [...], for_update=True)`.
   2. Recalculate the total from the source rows. Do not add or subtract a delta. The total is the sum of `stock_qty` over:
      - Sales Invoice Item rows where the parent has `docstatus = 1` and `is_return = 0`, the row `so_detail` is empty, and the row `pricing_rules` contains `"<rule name>"` (with the quotes).
      - Sales Order Item rows where the parent has `docstatus = 1` and the row `pricing_rules` contains `"<rule name>"`.
   3. Store the total in `promotion_qty_sold`.
   4. If the status is `Active` and the total is at or above the limit, end the promotion with the reason "Quantity Reached".

The lock in name order serializes two submits on the same promotion. A recalculation makes the result correct after any cancel, amendment or retry.

### 6.4 Ending a promotion

`Promotion.end(status)` does these steps with `frappe.db.set_value`, so that the Pricing Rule `validate` does not run again:

1. Set `disable = 1`.
2. Set `promotion_status` to the given status.
3. Set `promotion_ended_on = now_datetime()`.
4. Send a system notification to all enabled users with the Sales Manager role. Use `frappe.desk.doctype.notification_log.notification_log.enqueue_create_notification`. The subject is "Promotion {title} ended: {reason}".

### 6.5 Expiry (daily job)

`sabaa.sabaa.promotion.expiry.end_expired_promotions` runs daily. It ends every rule with `is_promotion = 1`, `promotion_status = "Active"` and `valid_upto < today()` with the status `Ended - Expired`. New rows stop matching an expired rule at once because of the ERPNext date filter. The job makes the status and the `disable` flag match that state.

### 6.6 Guard for ended promotions (Sales Invoice and Sales Order `before_validate`)

For each row whose `pricing_rules` contains a rule with `is_promotion = 1` and either `disable = 1` or `valid_upto` before the document date (`posting_date` or `transaction_date`):

1. Remove that rule from the row `pricing_rules`.
2. Set `discount_percentage = 0`, `discount_amount = 0` and `rate = 0`. ERPNext then sets `rate` from `price_list_rate` in `calculate_taxes_and_totals`.
3. Show one message that lists the changed rows: "Promotion {title} has ended. Row {idx} ({item_code}) now uses the normal price."

The hook runs before ERPNext's `validate`. ERPNext then finds no rule on the row and looks for rules again. The ended rule does not match because it is disabled or out of date.

### 6.7 "Under price list rate" flag

`validate_under_price_list_rate` skips a row when its `pricing_rules` contains a rule with `is_promotion = 1`.

### 6.8 Promotion Usage report

A Script Report "Promotion Usage" in module Sabaa:

- Filters: `promotion` (Link Pricing Rule, filtered to `is_promotion = 1`), `from_date`, `to_date`.
- One row per counted document row: promotion, document type, document, date, customer, item, qty, UOM, stock qty.
- Report summary for the selected promotion: limit, sold, remaining, status, end date, ended on.
- The Link columns open the linked form in a new browser tab (Frappe below v16 rule).
- Roles: Sales Manager, Sales User.

## 7. Effects

- Existing rules have `is_promotion = 0`, so no existing behavior changes.
- When a Mobile sale gets a promotion with a discount percentage, the server rate replaces the rate that the app sent.
- The Mobile catalogue shows the promotion price only for promotions without customer conditions.
- Mobile free lines (rate 0) are not linked to a rule. Free items are out of scope (Q6).
- Each submit and cancel with a promotion rule adds one lock and two sum queries per rule. Documents without a promotion run one indexed lookup only.
- A deploy needs `bench migrate` (patch, report) and `bench restart` (hooks, scheduler).

## 8. Constraints

- App `sabaa`, module `Sabaa`, branch `feat/promotion-limits`. Ruff config in `pyproject.toml`: tabs, double quotes, line length 110, target py310.
- No fixtures. Custom fields come from a patch with `create_custom_fields(..., update=True)`.
- No `frappe.db.commit()` or `frappe.db.rollback()` in app code.
- Query builder (`frappe.qb`) or ORM. No raw SQL strings.
- No `ignore_permissions=True` except for the system updates in 6.3 to 6.5, each with a comment.

## 9. Left to the builder

- Exact labels and descriptions of the fields.
- The notification text wording, inside the subject pattern in 6.4.
- Query builder details, inside the rules in 6.3.
