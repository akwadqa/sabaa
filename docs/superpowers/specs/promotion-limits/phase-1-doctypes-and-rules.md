# Phase 1: DocTypes and Owned Pricing Rules

Read `plan-overview.md` (Global Constraints) and `design.md` sections 6.1, 6.2 and 6.5 first.

### Task 1: Sales Promotion DocTypes and the Pricing Rule link field

**Files:**
- Create: `sabaa/sabaa/doctype/sales_promotion/{__init__.py, sales_promotion.json, sales_promotion.py, sales_promotion.js, sales_promotion_list.js, test_sales_promotion.py}`
- Create: `sabaa/sabaa/doctype/sales_promotion_item/{__init__.py, sales_promotion_item.json, sales_promotion_item.py}`
- Create: `sabaa/patches/add_sales_promotion_field_to_pricing_rule.py`
- Create: `sabaa/sabaa/promotion/__init__.py`, `sabaa/sabaa/promotion/tests/__init__.py`
- Modify: `sabaa/patches.txt` (add to `[post_model_sync]`, because the Link target DocType must exist first)

**Interfaces:**
- Produces in `sabaa.sabaa.promotion`:
  - `STATUS_DRAFT = "Draft"`, `STATUS_ACTIVE = "Active"`, `STATUS_EXPIRED = "Ended - Expired"`, `STATUS_QTY_REACHED = "Ended - Quantity Reached"`, `STATUS_CANCELLED = "Cancelled"`, `STATUSES` (tuple in that order).
  - `class PromotionSetupError(frappe.ValidationError)`, `class PromotionLimitError(frappe.ValidationError)`.
- Produces: DocTypes and fields from `design.md` 6.1. Pricing Rule field `sales_promotion`.

- [ ] **Step 1: Write the failing test**

```python
class TestSalesPromotionSchema(FrappeTestCase):
	def test_status_options_match_constants(self):
		options = frappe.get_meta("Sales Promotion").get_field("status").options.split("\n")
		self.assertEqual(tuple(o for o in options if o), STATUSES)

	def test_extension_fields_allow_on_submit(self):
		self.assertTrue(frappe.get_meta("Sales Promotion").get_field("promotion_days").allow_on_submit)
		self.assertTrue(frappe.get_meta("Sales Promotion Item").get_field("qty_limit").allow_on_submit)

	def test_permissions_are_system_manager_only(self):
		roles = {p.role for p in frappe.get_meta("Sales Promotion").permissions}
		self.assertEqual(roles, {"System Manager"})

	def test_pricing_rule_has_promotion_link(self):
		field = frappe.get_meta("Pricing Rule").get_field("sales_promotion")
		self.assertEqual((field.fieldtype, field.options, field.read_only), ("Link", "Sales Promotion", 1))
```

- [ ] **Step 2: Run the test to make sure it fails**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.doctype.sales_promotion.test_sales_promotion`
Expected: FAIL. The DocType does not exist.

- [ ] **Step 3: Create the DocTypes, constants and patch**

Make the DocType JSON with the fields from `design.md` 6.1. Set `is_submittable: 1`, `autoname: "naming_series:"` with a hidden `naming_series` Select field (option `SPROMO-.YYYY.-.#####`), an `amended_from` field, `title_field: "title"`, `search_fields: "title,status"`, `track_changes: 1`, `sort_field: "creation"`. Add one permission row: System Manager with all rights, including submit, cancel and amend. Leave the controllers empty (`class SalesPromotion(Document): pass`) in this task. The patch does not catch exceptions.

- [ ] **Step 4: Migrate and run the test to make sure it passes**

Run: `bench --site sabaa.local migrate`, then the command from Step 2. Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/doctype/sales_promotion sabaa/sabaa/doctype/sales_promotion_item sabaa/patches sabaa/patches.txt sabaa/sabaa/promotion
git commit -m "feat(promotion): add Sales Promotion DocTypes and Pricing Rule link field"
```

### Task 2: Setup validation and status on submit and cancel

**Files:**
- Modify: `sabaa/sabaa/doctype/sales_promotion/sales_promotion.py`
- Create: `sabaa/sabaa/promotion/tests/factories.py`
- Modify: `sabaa/sabaa/doctype/sales_promotion/test_sales_promotion.py`

**Interfaces:**
- Consumes: constants and errors from Task 1.
- Produces on `SalesPromotion`:
  - `validate()` and `before_update_after_submit()` both call `keep_system_fields()`, `set_valid_upto()`, `validate_items()`. Frappe does not run `validate()` on an update after submit, so the second hook is needed for extensions.
  - `before_submit()` sets `status = STATUS_ACTIVE`. `on_cancel()` sets `status = STATUS_CANCELLED` with `db_set`.
  - `get_status() -> str`: the target status from `design.md` 6.5, from the current rows and dates. It does not write.
- Produces in `factories.py`:
  - `make_test_item(stock_uom="Pcs", uoms=None) -> str`
  - `set_item_price(item_code: str, rate: float, uom: str = "Pcs") -> None` (price list `Standard Selling (Ministry)`)
  - `make_sales_promotion(rows: list[dict] | None = None, days=7, valid_from=None, submit=True, **fields) -> Document`. A row dict needs `item_code` and has defaults `uom="Pcs"`, `rate_or_discount="Discount Percentage"`, `discount_percentage=10`, `qty_limit=100`.

- [ ] **Step 1: Write the failing tests**

```python
class TestSalesPromotionSetup(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_sales_promotion_setup")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_sales_promotion_setup"))
		self.item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])

	def test_days_set_end_date(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from="2026-12-01", submit=False)
		self.assertEqual(str(promo.valid_upto), "2026-12-07")

	def test_submit_sets_active_and_cancel_sets_cancelled(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		self.assertEqual(promo.status, STATUS_ACTIVE)
		promo.cancel()
		self.assertEqual(promo.status, STATUS_CANCELLED)

	def test_same_item_and_uom_twice_is_refused(self):
		with self.assertRaises(PromotionSetupError):
			make_sales_promotion([{"item_code": self.item}, {"item_code": self.item}], submit=False)

	def test_same_item_in_two_uoms_is_allowed(self):
		promo = make_sales_promotion([{"item_code": self.item}, {"item_code": self.item, "uom": "Ctn"}])
		self.assertEqual(len(promo.items), 2)

	def test_uom_not_on_item_is_refused(self):
		with self.assertRaises(PromotionSetupError):
			make_sales_promotion([{"item_code": self.item, "uom": "Box"}], submit=False)

	def test_rate_row_needs_rate(self):
		with self.assertRaises(frappe.ValidationError):
			make_sales_promotion([{"item_code": self.item, "rate_or_discount": "Rate", "rate": 0}], submit=False)

	def test_limit_cannot_go_below_sold(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		frappe.db.set_value("Sales Promotion Item", promo.items[0].name, "qty_sold", 60)
		promo.reload()
		promo.items[0].qty_limit = 50
		with self.assertRaises(PromotionSetupError):
			promo.save()

	def test_status_and_sold_cannot_be_set_by_hand(self):
		promo = make_sales_promotion([{"item_code": self.item}], submit=False)
		promo.status = STATUS_EXPIRED
		promo.items[0].qty_sold = 99
		promo.save()
		promo.reload()
		self.assertEqual((promo.status, promo.items[0].qty_sold), (STATUS_DRAFT, 0))

	def test_submitted_status_cannot_be_changed(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		promo.status = STATUS_EXPIRED
		promo.save()
		self.assertEqual(frappe.db.get_value("Sales Promotion", promo.name, "status"), STATUS_ACTIVE)
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.doctype.sales_promotion.test_sales_promotion`
Expected: the 9 new tests FAIL. If `test_submitted_status_cannot_be_changed` raises `frappe.UpdateAfterSubmitError` instead, Frappe already protects the field. Change the test to `assertRaises(frappe.UpdateAfterSubmitError)` and keep `keep_system_fields` for drafts.

- [ ] **Step 3: Write the controller methods**

- `set_valid_upto`: `add_days(valid_from, promotion_days - 1)`. Refuse `promotion_days < 1`.
- `validate_items`: unique `(item_code, uom)`. The UOM is the item `stock_uom` or is in the item's `uoms` table. `Rate` rows need `rate > 0`. `Discount Percentage` rows need `0 < discount_percentage <= 100`. `qty_limit > 0` and `qty_limit >= qty_sold`.
- `keep_system_fields`: for a saved document, copy `status`, `ended_on` and every row's `qty_sold`, `is_limit_reached`, `pricing_rule` from `get_doc_before_save()`.
- `get_status`: return `STATUS_CANCELLED` for docstatus 2 and `STATUS_DRAFT` for docstatus 0. Otherwise `STATUS_EXPIRED` when `valid_upto < today()`, then `STATUS_QTY_REACHED` when every row has `qty_sold >= qty_limit`, else `STATUS_ACTIVE`.

Use `frappe.throw(msg, exc=PromotionSetupError)` for every refusal in this task.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2. Expected: PASS (13 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/doctype/sales_promotion sabaa/sabaa/promotion
git commit -m "feat(promotion): validate Sales Promotion setup and status"
```

### Task 3: Owned Pricing Rules

**Files:**
- Create: `sabaa/sabaa/promotion/rules.py`
- Create: `sabaa/sabaa/promotion/tests/test_rules.py`
- Modify: `sabaa/sabaa/doctype/sales_promotion/sales_promotion.py`
- Modify: `sabaa/hooks.py` (`doc_events["Pricing Rule"]["validate"]`)

**Interfaces:**
- Consumes: `SalesPromotion.get_status()` (Task 2), factories (Task 2).
- Produces in `rules.py`:
  - `class PromotionRules` with `__init__(self, promotion: Document)`.
  - `PromotionRules.create() -> None`: one rule per row, values from `design.md` 6.2. Stores the name in the row's `pricing_rule` with `db_set`.
  - `PromotionRules.sync() -> None`: writes `valid_from`, `valid_upto` and `disable` to every rule. A rule is enabled only when the promotion status is `Active` and the row has `is_limit_reached = 0`.
  - `prevent_manual_edit(doc, method=None) -> None`: the Pricing Rule `validate` hook from `design.md` 6.2.
- Produces on `SalesPromotion`:
  - `refresh_status() -> None`: sets each row's `is_limit_reached` from `qty_sold >= qty_limit`, sets `status` with `get_status()`, sets or clears `ended_on`, then calls `PromotionRules(self).sync()`. Writes with `db_set`. Every status change goes through this method.
  - `on_submit()` calls `PromotionRules(self).create()`. `on_update_after_submit()` and `on_cancel()` call `refresh_status()`.

- [ ] **Step 1: Write the failing tests**

```python
class TestPromotionRules(FrappeTestCase):
	def setUp(self):
		frappe.db.savepoint("test_promotion_rules")
		self.addCleanup(lambda: frappe.db.rollback(save_point="test_promotion_rules"))
		self.item = make_test_item(uoms=[{"uom": "Ctn", "conversion_factor": 24}])

	def test_submit_creates_one_rule_per_row(self):
		promo = make_sales_promotion([
			{"item_code": self.item, "rate_or_discount": "Rate", "rate": 8},
			{"item_code": self.item, "uom": "Ctn", "discount_percentage": 5},
		])
		first = frappe.get_doc("Pricing Rule", promo.items[0].pricing_rule)
		self.assertEqual((first.sales_promotion, first.rate_or_discount, first.rate), (promo.name, "Rate", 8))
		self.assertEqual((first.items[0].item_code, first.items[0].uom), (self.item, "Pcs"))
		self.assertEqual((first.valid_from, first.valid_upto), (promo.valid_from, promo.valid_upto))
		second = frappe.get_doc("Pricing Rule", promo.items[1].pricing_rule)
		self.assertEqual((second.items[0].uom, second.discount_percentage), ("Ctn", 5))

	def test_cancel_disables_rules(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		promo.cancel()
		self.assertEqual(frappe.db.get_value("Pricing Rule", promo.items[0].pricing_rule, "disable"), 1)

	def test_raising_days_moves_rule_end_date(self):
		promo = make_sales_promotion([{"item_code": self.item}], days=7, valid_from=today())
		promo.promotion_days = 10
		promo.save()
		self.assertEqual(str(frappe.db.get_value("Pricing Rule", promo.items[0].pricing_rule, "valid_upto")),
			str(add_days(today(), 9)))

	def test_manual_edit_of_owned_rule_is_refused(self):
		promo = make_sales_promotion([{"item_code": self.item}])
		rule = frappe.get_doc("Pricing Rule", promo.items[0].pricing_rule)
		rule.discount_percentage = 50
		with self.assertRaises(PromotionSetupError):
			rule.save()

	def test_plain_rule_can_still_be_edited(self):
		rule = frappe.get_doc({"doctype": "Pricing Rule", "title": "Plain", "apply_on": "Item Code",
			"items": [{"item_code": self.item}], "selling": 1, "company": "Saba Trading Group",
			"rate_or_discount": "Discount Percentage", "discount_percentage": 5}).insert()
		rule.discount_percentage = 6
		rule.save()
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.test_rules`
Expected: FAIL. `promo.items[0].pricing_rule` is empty.

- [ ] **Step 3: Write `PromotionRules`, `refresh_status`, and register the hook**

Set `frappe.flags.from_sales_promotion = True` around rule writes in a `try/finally`. Insert and save rules with `ignore_permissions=True` and the comment from `design.md` 6.2. Register `"Pricing Rule": {"validate": "sabaa.sabaa.promotion.rules.prevent_manual_edit"}`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: the command from Step 2, then `test_sales_promotion` again. Expected: PASS (5 and 13 tests).

- [ ] **Step 5: Commit**

```bash
git add sabaa/sabaa/promotion sabaa/sabaa/doctype/sales_promotion sabaa/hooks.py
git commit -m "feat(promotion): create and sync Pricing Rules owned by a Sales Promotion"
```

- [ ] **Step 6: Phase gate**

Run `frappe-code-review` on the phase diff. Fix the findings. Update `docs/superpowers/progress/promotion-limits.md`.
