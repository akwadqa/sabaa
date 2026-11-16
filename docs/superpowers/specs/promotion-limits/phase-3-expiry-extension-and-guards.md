# Phase 3: Expiry, Extension and Guards

Read `plan-overview.md` and `design.md` sections 6.5, 6.6 and 6.7 first.

### Task 6: Daily expiry and extension

**Files:**
- Create: `sabaa/sabaa/promotion/expiry.py`
- Create: `sabaa/sabaa/promotion/tests/test_expiry.py`
- Modify: `sabaa/hooks.py` (replace the commented `scheduler_events` block with a real one)

**Interfaces:**
- Consumes: `SalesPromotion.refresh_status()` (Task 3), factories (Tasks 2 and 4).
- Produces: `end_expired_promotions() -> list[str]` in `expiry.py`. It returns the names whose status changed.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionExpiry(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_expiry")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_expiry"))
		self.item = make_test_item()
		set_item_price(self.item, 10)

	def test_ends_promotion_after_last_day(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from=add_days(today(), -7))
		self.assertIn(promo.name, end_expired_promotions())
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), STATUS_EXPIRED)
		self.assertEqual(frappe.db.get_value("Pricing Rule", promo.items[0].pricing_rule, "disable"), 1)

	def test_keeps_promotion_on_last_day(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from=add_days(today(), -6))
		self.assertNotIn(promo.name, end_expired_promotions())

	def test_raising_days_reactivates_expired_promotion(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=1, valid_from=add_days(today(), -3))
		end_expired_promotions()
		promo.reload()
		promo.promotion_days = 10
		promo.save()
		self.assertEqual(promo.status, STATUS_ACTIVE)
		self.assertIsNone(promo.ended_on)
		self.assertEqual(frappe.db.get_value("Pricing Rule", promo.items[0].pricing_rule, "disable"), 0)

	def test_raising_limit_reactivates_quantity_ended_promotion(self):
		promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 10}])
		make_invoice(self.item, 10)
		promo.reload()
		promo.items[0].qty_limit = 20
		promo.save()
		self.assertEqual(promo.status, STATUS_ACTIVE)

	def test_expired_wins_over_quantity_reached(self):
		promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 10}], days=7,
			valid_from=add_days(today(), -6))
		make_invoice(self.item, 10)
		frappe.db.set_value("Sales Promotion", promo.name, "valid_upto", add_days(today(), -1))
		end_expired_promotions()
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), STATUS_EXPIRED)

	def test_job_is_registered_daily(self):
		self.assertIn("sabaa.sabaa.promotion.expiry.end_expired_promotions",
			frappe.get_hooks("scheduler_events")["daily"])
```

`test_expired_wins_over_quantity_reached` sets `valid_upto` directly to simulate the next day. The job must check both `Active` and `Ended - Quantity Reached` promotions with `valid_upto < today()`.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_expiry`
Expected: FAIL. `ImportError`.

- [ ] **Step 3: Write `end_expired_promotions` and register it**

One `frappe.get_all("Sales Promotion", {"docstatus": 1, "status": ["in", [STATUS_ACTIVE, STATUS_QTY_REACHED]], "valid_upto": ["<", today()]}, pluck="name")`. For each, `frappe.get_doc(...).refresh_status()`. Add `scheduler_events = {"daily": ["sabaa.sabaa.promotion.expiry.end_expired_promotions"]}` to `hooks.py`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (6 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/hooks.py
git commit -m "feat(promotion): end expired promotions daily and reopen on extension"
```

### Task 7: Guard ended rows on drafts

**Files:**
- Modify: `sabaa/sabaa/promotion/transactions.py`
- Create: `sabaa/sabaa/promotion/tests/test_guard.py`
- Modify: `sabaa/hooks.py` (`before_validate` for Sales Invoice and Sales Order)

**Interfaces:**
- Consumes: `get_promotion_rules`, `get_row_promotion_rules` (Task 4), factories.
- Produces: `drop_ended_promotions(doc, method=None) -> None` in `transactions.py`.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionGuard(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_guard")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_guard"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.promo = make_sales_promotion([{"item_code": self.item, "qty_limit": 10}])

	def test_draft_submitted_after_row_end_uses_normal_price(self):
		draft = make_invoice(self.item, 5, submit=False)
		self.assertEqual(draft.items[0].rate, 9)
		make_invoice(self.item, 10)
		draft.reload()
		draft.submit()
		self.assertEqual((draft.items[0].rate, draft.items[0].discount_percentage), (10, 0))
		self.assertFalse(draft.items[0].pricing_rules)

	def test_draft_dated_after_end_date_uses_normal_price(self):
		draft = make_invoice(self.item, 5, submit=False)
		draft.set_posting_time = 1
		draft.posting_date = add_days(self.promo.valid_upto, 1)
		draft.save()
		self.assertEqual(draft.items[0].rate, 10)

	def test_sales_order_draft_is_guarded(self):
		order = make_sales_order(self.item, 5, submit=False)
		self.promo.cancel()
		order.reload()
		order.save()
		self.assertEqual(order.items[0].rate, 10)

	def test_user_sees_message_with_row(self):
		draft = make_invoice(self.item, 5, submit=False)
		self.promo.cancel()
		draft.reload()
		frappe.clear_messages()
		draft.save()
		self.assertIn("Row 1", str(frappe.local.message_log))

	def test_active_row_untouched(self):
		draft = make_invoice(self.item, 5, submit=False)
		draft.save()
		self.assertEqual(draft.items[0].rate, 9)

	def test_plain_rule_untouched(self):
		other = make_test_item()
		set_item_price(other, 10)
		plain = frappe.get_doc({"doctype": "Pricing Rule", "title": "Plain", "apply_on": "Item Code",
			"items": [{"item_code": other}], "selling": 1, "company": "Saba Trading Group",
			"rate_or_discount": "Discount Percentage", "discount_percentage": 10}).insert()
		draft = make_invoice(other, 5, submit=False)
		frappe.db.set_value("Pricing Rule", plain.name, "disable", 1)
		draft.save()
		self.assertIn(plain.name, draft.items[0].pricing_rules)
```

`test_plain_rule_untouched` pins the current ERPNext behavior for plain rules (the stale rule stays). The guard must not change it.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_guard`
Expected: the first 4 tests FAIL. The rate stays 9.

- [ ] **Step 3: Write `drop_ended_promotions` and register it**

Do `design.md` 6.7 steps 1 to 3. Return at once for `doc.is_return`. Skip rows that do not count under the shared predicate from Phase 2 (`row_counts` in `transactions.py`): a Sales Invoice row made from a Sales Order keeps the promotion price it was ordered at, even after the promotion ends (Phase 2 final review, I2). Add a test: SO submitted while active, promotion ends, invoice made from the SO keeps the promotion rate. Get the document date from `doc.get("posting_date") or doc.get("transaction_date")`. Read the rules' `disable` and `valid_upto` in one `frappe.get_all`. Write the new `pricing_rules` with `frappe.as_json(remaining)`, or `""` when none remain. Show one `frappe.msgprint` for the whole document. Register it as the first `before_validate` entry for `Sales Invoice` (before the excise hook) and as `before_validate` for `Sales Order`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (6 tests). Then run `test_counter`, `test_block` and `test_expiry` again. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/hooks.py
git commit -m "feat(promotion): return draft rows with ended promotions to the normal price"
```

- [ ] **Step 6: Phase gate**

Run `frappe-code-review` on the phase diff. Update the progress file.
