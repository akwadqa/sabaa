# Phase 3: Expiry and Guards

Read `plan-overview.md` and `design.md` sections 6.5 and 6.6 first.

### Task 5: Daily expiry job

**Files:**
- Create: `sabaa/sabaa/promotion/expiry.py`
- Create: `sabaa/sabaa/promotion/tests/test_expiry.py`
- Modify: `sabaa/hooks.py` (replace the commented `scheduler_events` block with a real one)

**Interfaces:**
- Consumes: `Promotion.end(status)` (Task 4), `make_promotion` (Task 2).
- Produces: `end_expired_promotions() -> list[str]` in `expiry.py`. It returns the names it ended.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionExpiry(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_expiry")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_expiry"))
		self.item = make_test_item()

	def test_ends_promotion_after_last_day(self):
		rule = make_promotion(self.item, days=7, valid_from=add_days(today(), -7))
		self.assertIn(rule.name, end_expired_promotions())
		rule.reload()
		self.assertEqual((rule.disable, rule.promotion_status), (1, STATUS_EXPIRED))

	def test_keeps_promotion_on_last_day(self):
		rule = make_promotion(self.item, days=7, valid_from=add_days(today(), -6))
		self.assertNotIn(rule.name, end_expired_promotions())

	def test_skips_promotion_already_ended_by_quantity(self):
		rule = make_promotion(self.item, days=1, valid_from=add_days(today(), -5))
		frappe.db.set_value("Pricing Rule", rule.name, "promotion_status", STATUS_QTY_REACHED)
		end_expired_promotions()
		self.assertEqual(frappe.db.get_value("Pricing Rule", rule.name, "promotion_status"),
			STATUS_QTY_REACHED)

	def test_skips_plain_rule(self):
		rule = make_promotion(self.item, is_promotion=0, valid_from=add_days(today(), -30))
		frappe.db.set_value("Pricing Rule", rule.name, "valid_upto", add_days(today(), -1))
		self.assertNotIn(rule.name, end_expired_promotions())

	def test_job_is_registered_daily(self):
		self.assertIn("sabaa.sabaa.promotion.expiry.end_expired_promotions",
			frappe.get_hooks("scheduler_events")["daily"])
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_expiry`
Expected: FAIL. `ImportError`.

- [ ] **Step 3: Write `end_expired_promotions` and register it**

Use one `frappe.get_all("Pricing Rule", {"is_promotion": 1, "promotion_status": STATUS_ACTIVE, "valid_upto": ["<", today()]}, pluck="name")`. Then call `Promotion(name, for_update=True).end(STATUS_EXPIRED)` for each name. Add `scheduler_events = {"daily": ["sabaa.sabaa.promotion.expiry.end_expired_promotions"]}` to `hooks.py`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (5 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/hooks.py
git commit -m "feat(promotion): end expired promotions with a daily job"
```

### Task 6: Guard ended promotions on drafts

**Files:**
- Modify: `sabaa/sabaa/promotion/transactions.py`
- Create: `sabaa/sabaa/promotion/tests/test_guard.py`
- Modify: `sabaa/hooks.py` (`before_validate` for Sales Invoice and Sales Order)

**Interfaces:**
- Consumes: `get_promotion_rules` (Task 4), factories (Tasks 2 and 4).
- Produces: `drop_ended_promotions(doc, method=None) -> None` in `transactions.py`.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionGuard(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_guard")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_guard"))
		self.item = make_test_item()
		set_item_price(self.item, 10)
		self.rule = make_promotion(self.item, discount_percentage=10)

	def test_draft_submitted_after_end_uses_normal_price(self):
		draft = make_invoice(self.item, 5, submit=False)
		self.assertEqual(draft.items[0].rate, 9)
		Promotion(self.rule.name).end(STATUS_QTY_REACHED)
		draft.reload()
		draft.submit()
		row = draft.items[0]
		self.assertEqual((row.rate, row.discount_percentage), (10, 0))
		self.assertNotIn(self.rule.name, row.pricing_rules or "")

	def test_draft_dated_after_end_date_uses_normal_price(self):
		draft = make_invoice(self.item, 5, submit=False)
		draft.posting_date = add_days(self.rule.valid_upto, 1)
		draft.set_posting_time = 1
		draft.save()
		self.assertEqual(draft.items[0].rate, 10)

	def test_sales_order_draft_is_guarded(self):
		order = make_sales_order(self.item, 5, submit=False)
		Promotion(self.rule.name).end(STATUS_EXPIRED)
		order.reload()
		order.save()
		self.assertEqual(order.items[0].rate, 10)

	def test_user_sees_message_with_row(self):
		draft = make_invoice(self.item, 5, submit=False)
		Promotion(self.rule.name).end(STATUS_QTY_REACHED)
		draft.reload()
		frappe.clear_messages()
		draft.save()
		self.assertIn("Row 1", " ".join(frappe.get_message_log()[-1].values()))

	def test_active_promotion_untouched(self):
		draft = make_invoice(self.item, 5, submit=False)
		draft.save()
		self.assertEqual(draft.items[0].rate, 9)

	def test_plain_rule_untouched(self):
		plain_item = make_test_item()
		set_item_price(plain_item, 10)
		plain = make_promotion(plain_item, is_promotion=0, discount_percentage=10)
		draft = make_invoice(plain_item, 5, submit=False)
		frappe.db.set_value("Pricing Rule", plain.name, "valid_upto", add_days(today(), -1))
		draft.save()
		self.assertIn(plain.name, draft.items[0].pricing_rules)
```

`test_plain_rule_untouched` pins the current ERPNext behavior for plain rules (the stale rule stays). The guard must not change it.

If `frappe.get_message_log()` returns a different shape on this Frappe version, read `frappe.local.message_log` and check the `message` key.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_guard`
Expected: the first 4 tests FAIL. The rate stays 9.

- [ ] **Step 3: Write `drop_ended_promotions` and register it**

Do `design.md` 6.6 steps 1 to 3. Get the document date from `doc.get("posting_date") or doc.get("transaction_date")`. Read all promotion rules of the document in one `frappe.get_all` with `disable` and `valid_upto`. Write the new `pricing_rules` back with `frappe.as_json(remaining)`, or `""` when none remain. Remove the matching `Pricing Rule Detail` rows (`doc.pricing_rules`, `child_docname == row.name`). Show one `frappe.msgprint` for the whole document. Register the hook as the first `before_validate` entry for `Sales Invoice` (before the excise hook) and as `before_validate` for `Sales Order`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (6 tests). Then run `test_counter` and `test_setup` again. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/hooks.py
git commit -m "feat(promotion): return rows with ended promotions to the normal price"
```

- [ ] **Step 6: Phase gate**

Run `frappe-code-review` on the phase diff. Update the progress file.
