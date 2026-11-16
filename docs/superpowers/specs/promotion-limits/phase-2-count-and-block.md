# Phase 2: Count and Block

Read `plan-overview.md` (Global Constraints, Review Focus) and `design.md` sections 6.3, 6.4 and 6.5 first.

### Task 4: Count sold quantity per row

**Files:**
- Create: `sabaa/sabaa/promotion/counter.py`
- Create: `sabaa/sabaa/promotion/transactions.py`
- Create: `sabaa/sabaa/promotion/tests/test_counter.py`
- Modify: `sabaa/sabaa/promotion/tests/factories.py`
- Modify: `sabaa/hooks.py` (`on_submit`, `on_cancel` for Sales Invoice and Sales Order)

**Interfaces:**
- Consumes: `SalesPromotion.refresh_status()` (Task 3), factories (Task 2).
- Produces in `counter.py`:
  - `class PromotionRow` with `__init__(self, pricing_rule: str, for_update: bool = False)`. Finds the row's `parent` with a plain read, then, when `for_update`, locks the parent first (`frappe.db.get_value("Sales Promotion", parent, "name", for_update=True)`) and reads the Sales Promotion Item row (`name`, `parent`, `item_code`, `uom`, `qty_limit`, `qty_sold`) with `for_update=True`. Loads the promotion `title` too. Lock order parent → row is a Phase 1 ruling (final review): never lock the row before the parent.
  - `PromotionRow.remaining -> float` (property): `max(qty_limit - qty_sold, 0)`.
  - `PromotionRow.get_rule_names() -> list[str]`: the `pricing_rule` of every Sales Promotion Item with this row's `item_code` and `uom` in this promotion and in each promotion up the `amended_from` chain (`design.md` 6.3 step 4).
  - `PromotionRow.get_sold_qty() -> float`: the sum from `design.md` 6.3 step 2.2 over all rules from `get_rule_names()`, with `frappe.qb` (one `like` per rule, combined with OR).
  - `PromotionRow.refresh() -> None`: stores `qty_sold` on the child row, then calls `refresh_promotion(parent)` from `sabaa.sabaa.doctype.sales_promotion.sales_promotion` (Phase 1 fix wave: locks the parent with `for_update`, reads current rows, sets `is_limit_reached`, status and rules, writing only changes).
- Produces in `transactions.py`:
  - `get_promotion_rules(doc) -> list[str]`: sorted names of rules with `sales_promotion` set, from the rows (sales) or from the original rows named in `sales_invoice_item` (returns).
  - `get_row_promotion_rules(row, promotion_rules: set[str]) -> list[str]`.
  - `update_promotion_counts(doc, method=None) -> None`: the `on_submit` and `on_cancel` hook. For each rule, `PromotionRow(rule, for_update=True).refresh()`.
- Also in this task (user decision on amendments):
  - `SalesPromotion.on_submit` recounts every row when `amended_from` is set: `PromotionRow(row.pricing_rule, for_update=True).refresh()` for each row, after `create()`.
  - Change the row add/remove refusal message in `sales_promotion.py` to: "Rows cannot be added to or removed from a submitted Sales Promotion. Cancel and amend it instead. Sales already made keep counting toward the amended promotion." Update the test that checks the message, if any.
- Produces in `factories.py`:
  - `make_invoice(item_code: str, qty: float, uom: str = "Pcs", submit: bool = True, **fields) -> Document`. Company `Saba Trading Group`, the first enabled customer, `update_stock = 0`.
  - `make_sales_order(item_code: str, qty: float, uom: str = "Pcs", submit: bool = True, **fields) -> Document`, `delivery_date = today()`.
  - `make_return(invoice: Document, qty: float, linked: bool = True) -> Document`. A submitted credit note for `qty` (positive number) of the first row. When `linked`, use `erpnext.accounts.doctype.sales_invoice.sales_invoice.make_sales_return`. Otherwise build a standalone `is_return` invoice with no `return_against` and no `sales_invoice_item`.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionCounter(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_counter")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_counter"))
		self.item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])
		set_item_price(self.item, 10)
		set_item_price(self.item, 240, uom="Ctn")
		self.promo = make_sales_promotion([
			{"item_code": self.item, "qty_limit": 100},
			{"item_code": self.item, "uom": "Ctn", "qty_limit": 10},
		])

	def _row(self, idx=0):
		return frappe.db.get_value("Sales Promotion Item", self.promo.items[idx].name,
			["qty_sold", "is_limit_reached"], as_dict=True)

	def _status(self):
		return frappe.db.get_value("Sales Promotion", self.promo.name, "status")

	def test_submit_counts_on_matching_uom_row_only(self):
		make_invoice(self.item, 30)
		make_invoice(self.item, 2, uom="Ctn")
		self.assertEqual((self._row(0).qty_sold, self._row(1).qty_sold), (30, 2))

	def test_cancel_subtracts(self):
		make_invoice(self.item, 30).cancel()
		self.assertEqual(self._row(0).qty_sold, 0)

	def test_row_reaching_limit_disables_its_rule_only(self):
		make_invoice(self.item, 100)
		self.assertEqual(self._row(0).is_limit_reached, 1)
		self.assertEqual(frappe.db.get_value("Pricing Rule", self.promo.items[0].pricing_rule, "disable"), 1)
		self.assertEqual(frappe.db.get_value("Pricing Rule", self.promo.items[1].pricing_rule, "disable"), 0)
		self.assertEqual(self._status(), STATUS_ACTIVE)

	def test_all_rows_reached_ends_promotion(self):
		make_invoice(self.item, 100)
		make_invoice(self.item, 10, uom="Ctn")
		self.assertEqual(self._status(), STATUS_QTY_REACHED)
		self.assertIsNotNone(frappe.db.get_value("Sales Promotion", self.promo.name, "ended_on"))

	def test_next_sale_after_row_end_has_normal_price(self):
		make_invoice(self.item, 100)
		self.assertFalse(make_invoice(self.item, 5).items[0].pricing_rules)

	def test_sales_order_counts(self):
		make_sales_order(self.item, 20)
		self.assertEqual(self._row(0).qty_sold, 20)

	def test_invoice_from_sales_order_is_not_counted_again(self):
		order = make_sales_order(self.item, 20)
		invoice = frappe.get_doc(make_sales_invoice(order.name))
		invoice.insert()
		invoice.submit()
		self.assertEqual(self._row(0).qty_sold, 20)

	def test_linked_return_lowers_count(self):
		invoice = make_invoice(self.item, 30)
		make_return(invoice, 10)
		self.assertEqual(self._row(0).qty_sold, 20)

	def test_linked_return_reopens_promotion(self):
		invoice = make_invoice(self.item, 100)
		make_invoice(self.item, 10, uom="Ctn")
		make_return(invoice, 5)
		self.assertEqual(self._status(), STATUS_ACTIVE)
		self.assertEqual(frappe.db.get_value("Pricing Rule", self.promo.items[0].pricing_rule, "disable"), 0)

	def test_standalone_return_is_ignored(self):
		make_invoice(self.item, 30)
		make_return(make_invoice(self.item, 1), 1, linked=False)
		self.assertEqual(self._row(0).qty_sold, 31)

	def test_draft_does_not_count(self):
		make_invoice(self.item, 30, submit=False)
		self.assertEqual(self._row(0).qty_sold, 0)

	def test_counter_recalculates_from_rows_not_delta(self):
		make_invoice(self.item, 30)
		frappe.db.set_value("Sales Promotion Item", self.promo.items[0].name, "qty_sold", 999)
		make_invoice(self.item, 5)
		self.assertEqual(self._row(0).qty_sold, 35)

	def test_amended_promotion_keeps_counting(self):
		make_invoice(self.item, 30)
		self.promo.reload()
		self.promo.cancel()
		amended = frappe.copy_doc(self.promo)
		amended.amended_from = self.promo.name
		amended.insert()
		amended.submit()
		row = frappe.db.get_value("Sales Promotion Item", amended.items[0].name, "qty_sold")
		self.assertEqual(row, 30)
		make_invoice(self.item, 5)
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", amended.items[0].name, "qty_sold"), 35)

	def test_plain_rule_is_ignored(self):
		other = make_test_item()
		set_item_price(other, 10)
		frappe.get_doc({"doctype": "Pricing Rule", "title": "Plain", "apply_on": "Item Code",
			"items": [{"item_code": other}], "selling": 1, "company": "Saba Trading Group",
			"rate_or_discount": "Discount Percentage", "discount_percentage": 5}).insert()
		make_invoice(other, 500)
		self.assertEqual(self._row(0).qty_sold, 0)
```

`make_sales_invoice` is `erpnext.selling.doctype.sales_order.sales_order.make_sales_invoice`.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_counter`
Expected: FAIL. `qty_sold` stays 0.

- [ ] **Step 3: Write `PromotionRow`, the transaction helpers, and register the hooks**

`get_sold_qty` runs three `frappe.qb` sums (invoice rows, order rows, linked return rows). Treat a null `so_detail` and an empty one the same. For the return sum, join the return row's `sales_invoice_item` to the original Sales Invoice Item and match the rule on the original row. Write the child row with `frappe.db.set_value` and the comment "system counter, user does not edit". Register `update_promotion_counts` on `on_submit` and `on_cancel` for `Sales Invoice` and `Sales Order`. Keep the existing Sales Invoice hooks.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (14 tests). Then run `test_rules` and `test_sales_promotion` again. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/hooks.py
git commit -m "feat(promotion): count sold quantity per promotion row with linked returns"
```

### Task 5: Block a sale over the remaining quantity

**Files:**
- Modify: `sabaa/sabaa/promotion/transactions.py`
- Create: `sabaa/sabaa/promotion/tests/test_block.py`
- Modify: `sabaa/hooks.py` (`before_submit` for Sales Invoice and Sales Order)

**Interfaces:**
- Consumes: `PromotionRow` (Task 4), `get_promotion_rules`, `get_row_promotion_rules` (Task 4), `PromotionLimitError` (Task 1).
- Produces: `block_over_limit(doc, method=None) -> None` in `transactions.py`.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionBlock(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_block")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_block"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 100}])

	def test_sale_over_remaining_is_refused_with_remaining_in_message(self):
		make_invoice(self.item, 95)
		with self.assertRaisesRegex(PromotionLimitError, "Only 5"):
			make_invoice(self.item, 10)

	def test_sale_equal_to_remaining_is_allowed(self):
		make_invoice(self.item, 95)
		make_invoice(self.item, 5)
		self.assertEqual(frappe.db.get_value("Sales Promotion Item", self.promo.items[0].name, "qty_sold"), 100)

	def test_rows_of_same_rule_in_one_document_are_summed(self):
		make_invoice(self.item, 95)
		invoice = make_invoice(self.item, 3, submit=False)
		invoice.append("items", {"item_code": self.item, "qty": 3, "uom": "Pcs"})
		invoice.save()
		with self.assertRaises(PromotionLimitError):
			invoice.submit()

	def test_sales_order_is_blocked_too(self):
		make_invoice(self.item, 95)
		with self.assertRaises(PromotionLimitError):
			make_sales_order(self.item, 10)

	def test_return_is_never_blocked(self):
		invoice = make_invoice(self.item, 100)
		make_return(invoice, 10)

	def test_block_uses_locked_count(self):
		with patch("sabaa.sabaa.promotion.transactions.PromotionRow", wraps=PromotionRow) as row_cls:
			make_invoice(self.item, 5)
		self.assertTrue(any(c.kwargs.get("for_update") for c in row_cls.call_args_list))
```

`patch` is `unittest.mock.patch`. A real two-session race is not possible inside one test transaction. `test_block_uses_locked_count` pins that the block reads the count under the row lock, and manual check M6 tests the race on staging.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_block`
Expected: the refusal tests FAIL. The invoice submits.

- [ ] **Step 3: Write `block_over_limit` and register it**

Return at once for `doc.is_return`. For each rule from `get_promotion_rules(doc)`, open `PromotionRow(rule, for_update=True)` and compare the document's summed `qty` on rows with that rule to `remaining`. Use the message from `design.md` 6.4, with `frappe.throw(msg, exc=PromotionLimitError)`. Format quantities with `frappe.format(value, {"fieldtype": "Float"})`. Register it as `before_submit` for `Sales Invoice` and `Sales Order`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2, then `test_counter` again. Expected: PASS (6 and 14 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/hooks.py
git commit -m "feat(promotion): block sales over the remaining promotion quantity"
```

- [ ] **Step 6: Phase gate**

Run `frappe-code-review` on the phase diff. Pay attention to the lock order, the query filters and the return join. Update the progress file.
