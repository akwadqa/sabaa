# Phase 4: Reporting, Flags and Form

Read `plan-overview.md` and `design.md` sections 6.8 and 6.9 first.

The Mobile App needs no API change (Q8). Phase 5 checks the Mobile flow on staging.

### Task 8: Skip promotion rows in the "under price list rate" flag

> **Carried from the Phase 3 final review (controller ruling):** in the same task, change the Phase 3 guard (`drop_ended_promotions` / `get_normal_price_list_rate` in `transactions.py`) to `design.md` 6.7 step 2: re-fetch the price only when a stripped rule is Rate-type, keep `price_list_rate` for Discount rules, mirror ERPNext's fallback (document price list, then the Selling Settings default when `fallback_to_default_price_list` is on), and use the new refusal message. Tests: a Discount row with a typed `price_list_rate` and no Item Price saves after its rule is stripped; a Rate row with no price is refused with the new message; a Rate row whose document price list lacks the item but the default list has it, with the fallback on, gets the default price. Commit it separately (`fix(promotion): ...`).

**Files:**
- Modify: `sabaa/override/sales_invoice_under_price_list.py`
- Create: `sabaa/sabaa/promotion/tests/test_price_flag.py`

**Interfaces:**
- Consumes: nothing from Phase 2 except the rule that a promotion rule has `sales_promotion` set.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionPriceFlag(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_price_flag")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_price_flag"))
		self.item = make_test_item()
		set_item_price(self.item, 10)

	def test_promotion_row_does_not_set_flag(self):
		make_sales_promotion([{"item_code": self.item}])
		self.assertEqual(make_invoice(self.item, 5, submit=False).under_price_list_rate_detected, 0)

	def test_manual_discount_still_sets_flag(self):
		invoice = make_invoice(self.item, 5, submit=False)
		invoice.items[0].rate = 8
		invoice.save()
		self.assertEqual(invoice.under_price_list_rate_detected, 1)
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_price_flag`
Expected: `test_promotion_row_does_not_set_flag` FAILS.

- [ ] **Step 3: Change `validate_under_price_list_rate`**

Read the rules of all rows once (`get_applied_pricing_rules` on each row's `pricing_rules`), then find which of them have `sales_promotion` set with one `frappe.get_all("Pricing Rule", {"name": ["in", names], "sales_promotion": ["is", "set"]}, pluck="name")`. Skip a row when any of its rules is in that set. Do not use `get_promotion_rules(doc)` here: it returns live rules only and drops rows made from a Sales Order, which would miss rows that carry a pre-amendment rule (Phase 2 final fix note). Change nothing else in this function. Its broad `try/except` with `log_error` is outside this task. Report it in the final message.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/override/sales_invoice_under_price_list.py sabaa/sabaa/promotion
git commit -m "feat(promotion): skip promotion rows in the under price list flag"
```

### Task 9: Promotion Usage report and form polish

**Files:**
- Create: `sabaa/sabaa/report/promotion_usage/{__init__.py, promotion_usage.json, promotion_usage.py, promotion_usage.js, test_promotion_usage.py}`
- Modify: `sabaa/sabaa/promotion/counter.py`
- Modify: `sabaa/sabaa/doctype/sales_promotion/sales_promotion.js`, `sales_promotion_list.js`

**Interfaces:**
- Consumes: `PromotionRow` (Task 4). Add `PromotionRow.get_counted_rows() -> list[dict]` that uses the same filters as `get_sold_qty`, so the report and the counter cannot disagree.
- Produces: `execute(filters) -> tuple[list, list, None, None, list]` (columns, data, message, chart, report summary).

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionUsage(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_usage")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_usage"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 100}])

	def test_rows_match_counter_including_returns(self):
		invoice = make_invoice(self.item, 30)
		make_return(invoice, 5)
		_, data, _, _, summary = execute({"sales_promotion": self.promo.name})
		self.assertEqual(sum(row["qty"] for row in data), 25)
		values = {s["label"]: s["value"] for s in summary}
		self.assertEqual((values["Sold"], values["Quantity Limit"]), (25, 100))

	def test_cancelled_documents_are_excluded(self):
		make_invoice(self.item, 30).cancel()
		_, data, _, _, _ = execute({"sales_promotion": self.promo.name})
		self.assertEqual(data, [])

	def test_promotion_filter_is_required(self):
		with self.assertRaises(frappe.ValidationError):
			execute({})
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.report.promotion_usage.test_promotion_usage`
Expected: FAIL. `ImportError`.

- [ ] **Step 3: Write the report and the form scripts**

- Report columns and filters from `design.md` 6.9. Summary labels, exactly: `Quantity Limit`, `Sold`, `Status`, `End Date`, `Ended On`. The JSON lists `System Manager` only.
- `promotion_usage.js`: mark `sales_promotion` `reqd: 1`. Add a `formatter` that renders Link values as `<a href="/app/{doctype-slug}/{name}" target="_blank" rel="noopener">` (Frappe below v16 rule for new reports).
- `sales_promotion.js`: filter `uom` to the item's UOMs, and toggle `rate` and `discount_percentage` by `rate_or_discount`. On a submitted promotion, add a "Promotion Usage" button that opens the report with the filter set.
- `sales_promotion_list.js`: status indicators (`Active` blue, `Ended - Quantity Reached` orange, `Ended - Expired` gray, `Draft` red, `Cancelled` gray).

- [ ] **Step 4: Migrate and run the tests to make sure they pass**

Run: `bench --site sabaa.local migrate`, then the command from Step 2. Expected: PASS (3 tests).

- [ ] **Step 5: Check the form in the browser**

Open `/app/sales-promotion/new` on sabaa.local. Create a promotion with one Rate row and one Discount row, submit it, and open the report from the button. Expected: the right price field shows per row, the UOM list has only the item's UOMs, the list shows the status color.

- [ ] **Step 6: Commit**

```bash
git add sabaa/sabaa/report/promotion_usage sabaa/sabaa/promotion sabaa/sabaa/doctype/sales_promotion
git commit -m "feat(promotion): add Promotion Usage report and form helpers"
```

- [ ] **Step 7: Phase gate**

Run `frappe-code-review` on the phase diff. Update the progress file.
