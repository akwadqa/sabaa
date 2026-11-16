# Phase 1: Fields and Setup

Read `plan-overview.md` (Global Constraints) and `design.md` sections 6.1 and 6.2 first.

### Task 1: Promotion fields on Pricing Rule

**Files:**
- Create: `sabaa/patches/add_promotion_fields_to_pricing_rule.py`
- Create: `sabaa/sabaa/promotion/__init__.py`
- Create: `sabaa/sabaa/promotion/tests/__init__.py`
- Create: `sabaa/sabaa/promotion/tests/test_fields.py`
- Modify: `sabaa/patches.txt` (add to `[pre_model_sync]`)

**Interfaces:**
- Produces: constants in `sabaa.sabaa.promotion`: `STATUS_ACTIVE = "Active"`, `STATUS_EXPIRED = "Ended - Expired"`, `STATUS_QTY_REACHED = "Ended - Quantity Reached"`, `PROMOTION_STATUSES = (STATUS_ACTIVE, STATUS_EXPIRED, STATUS_QTY_REACHED)`.
- Produces: Pricing Rule fields from `design.md` 6.1.

- [ ] **Step 1: Write the failing test**

```python
class TestPromotionFields(FrappeTestCase):
	def test_fields_exist_with_expected_types(self):
		meta = frappe.get_meta("Pricing Rule")
		expected = {
			"is_promotion": "Check",
			"promotion_days": "Int",
			"promotion_qty_limit": "Float",
			"promotion_qty_sold": "Float",
			"promotion_status": "Select",
			"promotion_ended_on": "Datetime",
		}
		for fieldname, fieldtype in expected.items():
			self.assertEqual(meta.get_field(fieldname).fieldtype, fieldtype)

	def test_status_options_match_constants(self):
		options = frappe.get_meta("Pricing Rule").get_field("promotion_status").options.split("\n")
		self.assertEqual(tuple(o for o in options if o), PROMOTION_STATUSES)

	def test_system_fields_are_read_only(self):
		meta = frappe.get_meta("Pricing Rule")
		for fieldname in ("promotion_qty_sold", "promotion_status", "promotion_ended_on"):
			self.assertTrue(meta.get_field(fieldname).read_only)
			self.assertTrue(meta.get_field(fieldname).no_copy)
```

- [ ] **Step 2: Run the test to make sure it fails**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_fields`
Expected: FAIL. `get_field` returns `None`.

- [ ] **Step 3: Write the patch `execute()` in `sabaa/patches/add_promotion_fields_to_pricing_rule.py`**

Use `create_custom_fields({"Pricing Rule": [...]}, ignore_validate=True, update=True)`. Fields and properties from `design.md` 6.1, in this order, the first with `insert_after: "apply_recursion_over"`, each next one after the one before. Set `depends_on: "is_promotion"` on all fields after `is_promotion`, `mandatory_depends_on: "is_promotion"` on `promotion_days` and `promotion_qty_limit`, and `in_list_view` and `in_standard_filter` on `promotion_status`. Do not catch exceptions. A failed patch must stop the migrate.

- [ ] **Step 4: Add the constants to `sabaa/sabaa/promotion/__init__.py`, add the patch to `patches.txt`, and migrate**

Run: `bench --site sabaa.local migrate`
Expected: finishes with no error.

- [ ] **Step 5: Run the test to make sure it passes**

Run: the command from Step 2. Expected: PASS (3 tests).

- [ ] **Step 6: Commit**

```bash
git add sabaa/patches/add_promotion_fields_to_pricing_rule.py sabaa/patches.txt sabaa/sabaa/promotion
git commit -m "feat(promotion): add promotion limit fields to Pricing Rule"
```

### Task 2: Days to end date and rule type checks

**Files:**
- Create: `sabaa/sabaa/promotion/setup.py`
- Create: `sabaa/sabaa/promotion/tests/factories.py`
- Create: `sabaa/sabaa/promotion/tests/test_setup.py`
- Modify: `sabaa/hooks.py` (`doc_events["Pricing Rule"]["validate"]`)

**Interfaces:**
- Consumes: constants from Task 1.
- Produces: `validate_promotion(doc, method=None) -> None` in `setup.py`.
- Produces: `class PromotionSetupError(frappe.ValidationError)` in `setup.py`. Every refusal in this module uses `frappe.throw(msg, exc=PromotionSetupError)`.
- Produces in `factories.py`:
  - `make_test_item(stock_uom="Pcs", uoms=None) -> str` (item code).
  - `make_promotion(item_code: str, days=7, qty_limit=100.0, discount_percentage=10.0, valid_from=None, **fields) -> Document` (a saved Pricing Rule, `selling=1`, `apply_on="Item Code"`, company `Saba Trading Group`, `valid_from` defaults to `today()`).

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionSetup(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_setup")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_setup"))
		self.item = make_test_item()

	def test_days_set_end_date(self):
		rule = make_promotion(self.item, days=7, valid_from="2026-12-01")
		self.assertEqual(str(rule.valid_upto), "2026-12-07")

	def test_one_day_promotion_ends_on_start_date(self):
		rule = make_promotion(self.item, days=1, valid_from="2026-12-01")
		self.assertEqual(str(rule.valid_upto), "2026-12-01")

	def test_new_promotion_is_active(self):
		self.assertEqual(make_promotion(self.item).promotion_status, STATUS_ACTIVE)

	def test_rejects_product_discount(self):
		with self.assertRaises(PromotionSetupError):
			make_promotion(self.item, price_or_product_discount="Product", free_item=self.item, free_qty=1)

	def test_rejects_buying_rule(self):
		with self.assertRaises(PromotionSetupError):
			make_promotion(self.item, selling=0, buying=1)

	def test_rejects_zero_limit_and_zero_days(self):
		for fields in ({"qty_limit": 0}, {"days": 0}):
			with self.assertRaises(frappe.ValidationError):
				make_promotion(self.item, **fields)
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_setup`
Expected: FAIL. `ImportError` for `validate_promotion` / `PromotionSetupError`.

- [ ] **Step 3: Write `validate_promotion` in `setup.py` and register it in `hooks.py`**

Return at once when `doc.is_promotion` is not set. Check `design.md` 6.2 items 1 and 2, `promotion_days >= 1` and `promotion_qty_limit > 0`. Then set `valid_upto = add_days(valid_from, promotion_days - 1)` and `promotion_status = STATUS_ACTIVE` when the status is empty. Register the hook as `"Pricing Rule": {"validate": "sabaa.sabaa.promotion.setup.validate_promotion"}`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (6 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/hooks.py
git commit -m "feat(promotion): calculate end date from days and validate promotion rules"
```

### Task 3: Status rules on save

**Files:**
- Modify: `sabaa/sabaa/promotion/setup.py`
- Modify: `sabaa/sabaa/promotion/tests/test_setup.py`

**Interfaces:**
- Consumes: `validate_promotion`, `PromotionSetupError`, `make_promotion` from Task 2.

- [ ] **Step 1: Write the failing tests**

```python
	def _end(self, rule, status, sold=0):
		frappe.db.set_value("Pricing Rule", rule.name, {
			"disable": 1, "promotion_status": status, "promotion_qty_sold": sold,
		})
		return frappe.get_doc("Pricing Rule", rule.name)

	def test_limit_cannot_go_below_sold(self):
		rule = make_promotion(self.item, qty_limit=100)
		frappe.db.set_value("Pricing Rule", rule.name, "promotion_qty_sold", 60)
		rule.reload()
		rule.promotion_qty_limit = 50
		with self.assertRaises(PromotionSetupError):
			rule.save()

	def test_status_cannot_be_set_by_hand(self):
		rule = make_promotion(self.item)
		rule.promotion_status = STATUS_EXPIRED
		rule.save()
		self.assertEqual(rule.promotion_status, STATUS_ACTIVE)

	def test_expired_promotion_reactivates_when_days_raised(self):
		rule = self._end(make_promotion(self.item, days=1, valid_from=add_days(today(), -3)), STATUS_EXPIRED)
		rule.promotion_days = 10
		rule.disable = 0
		rule.save()
		self.assertEqual(rule.promotion_status, STATUS_ACTIVE)
		self.assertIsNone(rule.promotion_ended_on)

	def test_ended_promotion_cannot_be_enabled_while_condition_holds(self):
		rule = self._end(make_promotion(self.item, qty_limit=100), STATUS_QTY_REACHED, sold=100)
		rule.disable = 0
		with self.assertRaises(PromotionSetupError):
			rule.save()

	def test_ended_promotion_stays_ended_while_disabled(self):
		rule = self._end(make_promotion(self.item), STATUS_QTY_REACHED, sold=100)
		rule.title = "Renamed"
		rule.save()
		self.assertEqual(rule.promotion_status, STATUS_QTY_REACHED)
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_setup`
Expected: the 5 new tests FAIL.

- [ ] **Step 3: Add the status rules from `design.md` 6.2 items 3 and 4 to `validate_promotion`**

Read the stored values with `doc.get_doc_before_save()`. Always copy `promotion_status`, `promotion_qty_sold` and `promotion_ended_on` from the stored values, so a user cannot change them. Then apply the reactivation rule. On reactivation, set the status to `STATUS_ACTIVE` and clear `promotion_ended_on`. When the conditions still hold, refuse with: "This promotion ended ({status}). Raise the days or the quantity limit before you enable it."

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (11 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion
git commit -m "feat(promotion): enforce promotion status rules on Pricing Rule save"
```

- [ ] **Step 6: Phase gate**

Run `frappe-code-review` on the phase diff. Fix the findings. Update `docs/superpowers/progress/promotion-limits.md`.
