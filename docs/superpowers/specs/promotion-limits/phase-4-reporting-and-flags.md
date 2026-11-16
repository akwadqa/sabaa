# Phase 4: Reporting and Flags

Read `plan-overview.md` and `design.md` sections 6.7 and 6.8 first.

The Mobile App needs no API change (Q8 = backend only). Phase 5 checks the Mobile flow on staging.

### Task 7: Skip promotion rows in the "under price list rate" flag

**Files:**
- Modify: `sabaa/override/sales_invoice_under_price_list.py`
- Create: `sabaa/sabaa/promotion/tests/test_price_flag.py`

**Interfaces:**
- Consumes: `get_promotion_rules` is per document. This task needs a per-row check, so add `get_row_promotion_rules(row, promotion_rules: set[str]) -> list[str]` to `transactions.py` and use it in both places.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionPriceFlag(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_price_flag")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_price_flag"))
		self.item = make_test_item()
		set_item_price(self.item, 10)

	def test_promotion_row_does_not_set_flag(self):
		make_promotion(self.item, discount_percentage=10)
		self.assertEqual(make_invoice(self.item, 5, submit=False).under_price_list_rate_detected, 0)

	def test_manual_discount_still_sets_flag(self):
		invoice = make_invoice(self.item, 5, submit=False)
		invoice.items[0].rate = 8
		invoice.save()
		self.assertEqual(invoice.under_price_list_rate_detected, 1)

	def test_plain_rule_still_sets_flag(self):
		make_promotion(self.item, is_promotion=0, discount_percentage=10)
		self.assertEqual(make_invoice(self.item, 5, submit=False).under_price_list_rate_detected, 1)
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_price_flag`
Expected: `test_promotion_row_does_not_set_flag` FAILS.

- [ ] **Step 3: Change `validate_under_price_list_rate`**

Get the document's promotion rules once with `get_promotion_rules(doc)`. Skip a row when `get_row_promotion_rules(row, rules)` is not empty. Change nothing else in this function. Report its broad `try/except` with `log_error` in the final message, because it is outside this task's scope.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/override/sales_invoice_under_price_list.py sabaa/sabaa/promotion
git commit -m "feat(promotion): skip promotion rows in the under price list flag"
```

### Task 8: Promotion Usage report

**Files:**
- Create: `sabaa/sabaa/report/promotion_usage/__init__.py`
- Create: `sabaa/sabaa/report/promotion_usage/promotion_usage.json` (Script Report, module Sabaa, ref DocType Pricing Rule, roles Sales Manager and Sales User)
- Create: `sabaa/sabaa/report/promotion_usage/promotion_usage.py`
- Create: `sabaa/sabaa/report/promotion_usage/promotion_usage.js`
- Create: `sabaa/sabaa/report/promotion_usage/test_promotion_usage.py`

**Interfaces:**
- Consumes: `Promotion` (Task 4). Add `Promotion.get_counted_rows(from_date=None, to_date=None) -> list[dict]` that uses the same filters as `get_sold_qty`, so the report and the counter cannot disagree.
- Produces: `execute(filters) -> tuple[list, list, None, None, list]` (columns, data, message, chart, report summary).

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionUsage(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_usage")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_usage"))
		self.item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])
		set_item_price(self.item, 10)
		self.rule = make_promotion(self.item, qty_limit=100)

	def test_rows_match_counter(self):
		make_invoice(self.item, 30)
		make_invoice(self.item, 1, uom="Ctn")
		columns, data, _, _, summary = execute({"promotion": self.rule.name})
		self.assertEqual(sum(row["stock_qty"] for row in data), 54)
		values = {s["label"]: s["value"] for s in summary}
		self.assertEqual((values["Sold"], values["Remaining"]), (54, 46))

	def test_cancelled_and_returns_are_excluded(self):
		invoice = make_invoice(self.item, 30)
		invoice.cancel()
		_, data, _, _, _ = execute({"promotion": self.rule.name})
		self.assertEqual(data, [])

	def test_remaining_never_negative(self):
		make_invoice(self.item, 105)
		_, _, _, _, summary = execute({"promotion": self.rule.name})
		self.assertEqual({s["label"]: s["value"] for s in summary}["Remaining"], 0)

	def test_promotion_filter_is_required(self):
		with self.assertRaises(frappe.ValidationError):
			execute({})
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.report.promotion_usage.test_promotion_usage`
Expected: FAIL. `ImportError`.

- [ ] **Step 3: Write the report**

Columns from `design.md` 6.8. Summary labels, exactly: `Quantity Limit`, `Sold`, `Remaining`, `Status`, `End Date`, `Ended On`. `Remaining = max(limit - sold, 0)`. In `promotion_usage.js`:
- Set the `promotion` filter `reqd: 1` with `get_query` returning `{filters: {is_promotion: 1}}`.
- Add a `formatter` that renders Link column values as `<a href="/app/{doctype-slug}/{name}" target="_blank" rel="noopener">`. This follows the Frappe below v16 rule for new reports.

- [ ] **Step 4: Migrate and run the tests to make sure they pass**

Run: `bench --site sabaa.local migrate`, then the command from Step 2. Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/report/promotion_usage sabaa/sabaa/promotion
git commit -m "feat(promotion): add Promotion Usage report"
```

- [ ] **Step 6: Phase gate**

Run `frappe-code-review` on the phase diff. Update the progress file.
