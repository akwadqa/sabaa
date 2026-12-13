# Phase 5: Validation and Handover

Read `plan-overview.md` and `test-plan.md` (section "Manual checks") first.

### Task 11: Full test run, staging checks and user guide

**Files:**
- Create: `docs/promotion-limits-user-guide.md`
- Modify: `docs/superpowers/progress/promotion-limits.md`

- [ ] **Step 1: Run every promotion test module**

Run, from `/home/work/saba-bench`, one module at a time:

```bash
bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.doctype.sales_promotion.test_sales_promotion
for m in test_rules test_counter test_block test_expiry test_guard test_price_flag test_ordered_price test_update_items test_return_price; do
  bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.promotion.tests.$m
done
bench --site sabaa.local run-tests --app sabaa --module sabaa.sabaa.report.promotion_usage.test_promotion_usage
```

Expected: all PASS. Record the counts in the progress file.

- [ ] **Step 2: Run the lint checks**

Run, from the worktree: `ruff check sabaa` and `ruff format --check sabaa`.
Expected: no findings in the new and changed files. Record the findings that existed before this branch, but do not fix them.

- [ ] **Step 3: Run `frappe-code-review` on the whole branch diff**

Fix the findings that are in scope. List the rest in the PR description.

- [ ] **Step 4: Deploy to staging**

Follow the `akwad-staging-deploy` skill. The deploy needs `bench migrate` and `bench restart` on staging (DocTypes, patch, report, hooks, scheduler). The user runs these steps. After the deploy, an administrator adds roles to Sales Promotion and Promotion Usage from the desk (Role Permission Manager).

- [ ] **Step 5: Run the manual checks M1 to M10 from `test-plan.md` on staging**

First record the staging values of Selling Settings `maintain_same_sales_rate` and MariaDB `innodb_snapshot_isolation` in the progress file. Both change how ERPNext behaves in M6 and M9.

Record the result of each check, with document names, in the progress file. If a check fails, stop and use `superpowers:systematic-debugging`.

- [ ] **Step 6: Write the user guide**

Write `docs/promotion-limits-user-guide.md` with the `technical-writing` skill. Cover:
- how to create a promotion (rows per item and UOM, rate or discount, limit),
- how a row and the promotion end,
- how to extend the days or raise a limit,
- what a salesman sees when a sale is over the remaining quantity,
- how returns give quantity back,
- the Promotion Usage report,
- the roles that an administrator must add from the desk.

Use the 7 days / 100 units example.

- [ ] **Step 7: Commit, push and open a draft PR**

```bash
git add docs
git commit -m "docs(promotion): add promotion limits user guide and progress"
```

Push `feat/promotion-limits` and open a draft PR to `akwadqa/sabaa` `develop` only when the user asks. The PR description says why, what changed and how it was verified. It has no AI attribution.
