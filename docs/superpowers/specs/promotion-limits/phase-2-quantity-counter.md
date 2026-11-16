# Phase 2: Quantity Counter

Read `plan-overview.md` (Global Constraints, Review Focus) and `design.md` sections 6.3 and 6.4 first.

### Task 4: Count sold quantity and end at the limit

**Files:**
- Create: `sabaa/sabaa/promotion/promotion.py`
- Create: `sabaa/sabaa/promotion/transactions.py`
- Create: `sabaa/sabaa/promotion/tests/test_counter.py`
- Modify: `sabaa/sabaa/promotion/tests/factories.py`
- Modify: `sabaa/hooks.py` (`doc_events` for Sales Invoice and Sales Order: `on_submit`, `on_cancel`)

**Interfaces:**
- Consumes: constants (Task 1), `make_test_item`, `make_promotion` (Task 2).
- Produces in `promotion.py`:
  - `class Promotion` with `__init__(self, name: str, for_update: bool = False)`. It loads `title`, `disable`, `valid_upto`, `promotion_qty_limit`, `promotion_qty_sold`, `promotion_status` with one `frappe.db.get_value(..., as_dict=True, for_update=for_update)`.
  - `Promotion.is_active -> bool` (property): status is `STATUS_ACTIVE`.
  - `Promotion.get_sold_qty() -> float`: the sum from `design.md` 6.3 step 3.2, two `frappe.qb` queries.
  - `Promotion.refresh_sold_qty() -> float`: stores `get_sold_qty()` in `promotion_qty_sold`, then calls `end(STATUS_QTY_REACHED)` when active and the total is at or above the limit. Returns the total.
  - `Promotion.end(status: str) -> None`: `design.md` 6.4 steps 1 to 4.
- Produces in `transactions.py`:
  - `get_promotion_rules(doc) -> list[str]`: sorted names of rules with `is_promotion = 1` found in the rows' `pricing_rules`.
  - `update_promotion_counters(doc, method=None) -> None`: the hook for `on_submit` and `on_cancel`.
- Produces in `factories.py`:
  - `set_item_price(item_code: str, rate: float, uom: str = "Pcs") -> None` (price list `Standard Selling (Ministry)`).
  - `make_invoice(item_code: str, qty: float, uom: str | None = None, submit: bool = True, **fields) -> Document`. Company `Saba Trading Group`, the first enabled customer, `update_stock = 0`.
  - `make_sales_order(item_code: str, qty: float, submit: bool = True, **fields) -> Document`. Same defaults, `delivery_date = today()`.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionCounter(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_counter")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_counter"))
		self.item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])
		set_item_price(self.item, 10)
		self.rule = make_promotion(self.item, days=7, qty_limit=100)

	def _sold(self):
		return frappe.db.get_value("Pricing Rule", self.rule.name, "promotion_qty_sold")

	def test_submit_adds_qty(self):
		make_invoice(self.item, 30)
		self.assertEqual(self._sold(), 30)

	def test_count_uses_stock_qty(self):
		make_invoice(self.item, 2, uom="Ctn")
		self.assertEqual(self._sold(), 48)

	def test_cancel_subtracts_qty(self):
		invoice = make_invoice(self.item, 30)
		invoice.cancel()
		self.assertEqual(self._sold(), 0)

	def test_crossing_sale_keeps_promotion_and_ends_rule(self):
		make_invoice(self.item, 80)
		invoice = make_invoice(self.item, 25)
		self.assertTrue(invoice.items[0].pricing_rules)
		rule = frappe.db.get_value("Pricing Rule", self.rule.name,
			["disable", "promotion_status", "promotion_qty_sold", "promotion_ended_on"], as_dict=True)
		self.assertEqual((rule.disable, rule.promotion_status, rule.promotion_qty_sold),
			(1, STATUS_QTY_REACHED, 105))
		self.assertIsNotNone(rule.promotion_ended_on)

	def test_next_sale_after_end_has_no_promotion(self):
		make_invoice(self.item, 100)
		self.assertFalse(make_invoice(self.item, 5).items[0].pricing_rules)

	def test_cancel_after_end_keeps_promotion_ended(self):
		invoice = make_invoice(self.item, 100)
		invoice.cancel()
		rule = frappe.db.get_value("Pricing Rule", self.rule.name,
			["promotion_status", "promotion_qty_sold"], as_dict=True)
		self.assertEqual((rule.promotion_status, rule.promotion_qty_sold), (STATUS_QTY_REACHED, 0))

	def test_sales_order_counts(self):
		make_sales_order(self.item, 20)
		self.assertEqual(self._sold(), 20)

	def test_invoice_from_sales_order_is_not_counted_again(self):
		order = make_sales_order(self.item, 20)
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		invoice.submit()
		self.assertEqual(self._sold(), 20)

	def test_return_does_not_count(self):
		invoice = make_invoice(self.item, 30)
		make_invoice(self.item, -10, is_return=1, return_against=invoice.name)
		self.assertEqual(self._sold(), 30)

	def test_draft_does_not_count(self):
		make_invoice(self.item, 30, submit=False)
		self.assertEqual(self._sold(), 0)

	def test_counter_recalculates_from_rows_not_delta(self):
		make_invoice(self.item, 30)
		frappe.db.set_value("Pricing Rule", self.rule.name, "promotion_qty_sold", 999)
		make_invoice(self.item, 5)
		self.assertEqual(self._sold(), 35)

	def test_one_total_across_items(self):
		other = make_test_item()
		set_item_price(other, 10)
		self.rule.append("items", {"item_code": other})
		self.rule.save()
		make_invoice(self.item, 60)
		make_invoice(other, 40)
		self.assertEqual(frappe.db.get_value("Pricing Rule", self.rule.name, "promotion_status"),
			STATUS_QTY_REACHED)

	def test_rule_without_promotion_is_ignored(self):
		plain = make_promotion(make_test_item(), is_promotion=0)
		set_item_price(plain.items[0].item_code, 10)
		make_invoice(plain.items[0].item_code, 500)
		plain.reload()
		self.assertEqual((plain.promotion_qty_sold, plain.promotion_status, plain.disable), (0, None, 0))

	def test_end_notifies_sales_managers(self):
		make_invoice(self.item, 100)
		self.assertTrue(frappe.db.exists("Notification Log",
			{"document_type": "Pricing Rule", "document_name": self.rule.name}))
```

`make_sales_invoice` is `erpnext.selling.doctype.sales_order.sales_order.make_sales_invoice`. For `test_end_notifies_sales_managers`, make sure one enabled user with the Sales Manager role exists in `setUp`. `enqueue_create_notification` runs the job at once when `frappe.flags.in_test` is set (`notification_log.py:155-160`), so the log row exists when the test checks.

`plain.promotion_status` must be `None` or `""`. Compare with `assertFalse` if the field default is an empty string.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_counter`
Expected: FAIL. `promotion_qty_sold` stays 0.

- [ ] **Step 3: Write `Promotion` in `promotion.py`**

`get_sold_qty` uses `frappe.qb.DocType` for `Sales Invoice`, `Sales Invoice Item`, `Sales Order` and `Sales Order Item`. Use `Sum(stock_qty)` with the filters from `design.md` 6.3 step 3.2. Treat a null `so_detail` and an empty one the same (`IfNull(so_detail, "") == ""`). `end` writes with `frappe.db.set_value(..., update_modified=True)`. Send the notification with `enqueue_create_notification(users, {"type": "Alert", "document_type": "Pricing Rule", "document_name": name, "subject": ..., "from_user": "Administrator"})`. Outside tests, the job runs after the commit, so a rolled-back submit sends nothing. Find the users with `frappe.get_all("Has Role", {"role": "Sales Manager", "parenttype": "User"}, pluck="parent")`, then keep the enabled ones.

- [ ] **Step 4: Write `get_promotion_rules` and `update_promotion_counters` in `transactions.py`, and register the hooks**

`update_promotion_counters` returns at once for `doc.is_return`. For each name from `get_promotion_rules(doc)`, it calls `Promotion(name, for_update=True).refresh_sold_qty()`. Register the hook for both `on_submit` and `on_cancel` of `Sales Invoice` and `Sales Order`. Keep the existing Sales Invoice entries in `hooks.py`.

- [ ] **Step 5: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (14 tests). Then run Phase 1 tests again: `--module sabaa.sabaa.promotion.tests.test_setup`. Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/hooks.py
git commit -m "feat(promotion): count sold quantity and end promotion at the limit"
```

- [ ] **Step 7: Phase gate**

Run `frappe-code-review` on the phase diff. Pay attention to the lock order and the query filters. Update the progress file.
