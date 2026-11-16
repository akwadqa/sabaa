# Phase 5: Validation and Handover

Read `plan-overview.md` and `test-plan.md` (section "Manual checks") first.

### Task 9: Full test run, staging checks and user guide

**Files:**
- Create: `docs/promotion-limits-user-guide.md`
- Modify: `docs/superpowers/progress/promotion-limits.md`

- [ ] **Step 1: Run every promotion test module**

Run, from `/home/work/saba-bench`, one module at a time:

```bash
for m in test_fields test_setup test_counter test_expiry test_guard test_price_flag; do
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

Follow the `akwad-staging-deploy` skill. The deploy needs `bench migrate` and `bench restart` on staging (patch, report, hooks, scheduler). The user runs these steps.

- [ ] **Step 5: Run the manual checks M1 to M7 from `test-plan.md` on staging**

Record the result of each check, with document names, in the progress file. If a check fails, stop and use `superpowers:systematic-debugging`.

- [ ] **Step 6: Write the user guide**

Write `docs/promotion-limits-user-guide.md` with the `technical-writing` skill. Cover how to create a promotion, how it ends, how to extend it, the Promotion Usage report, and what salesmen see in the Mobile App. Use the 7 days / 100 units example.

- [ ] **Step 7: Commit, push and open a draft PR**

```bash
git add docs
git commit -m "docs(promotion): add promotion limits user guide and progress"
```

Push `feat/promotion-limits` and open a draft PR to `akwadqa/sabaa` `develop` only when the user asks. The PR description says why, what changed and how it was verified. It has no AI attribution.
