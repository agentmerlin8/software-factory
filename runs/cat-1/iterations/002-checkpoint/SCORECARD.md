# CAT-1 iteration 002-checkpoint — scorecard

- Issue: agentmerlin8/factory-todo-demo#7 · base `bd5642e`
- PR: https://github.com/agentmerlin8/factory-todo-demo/pull/9
- Dispatches (total): 5 (3 coder + 2 reviewer)
- Coder tokens: 10,752,808
- Non-coder tokens: 811,944
- Overhead ratio: 0.07550995051711144
- Wall time (dispatch): 3165s
- Human minutes: NOT RECORDED — use --attention-start/stop
- Holdout: 14 passed / 0 escaped defects
- Gate: PASS

## Tuning knob this iteration

KNOB-002: coder execution discipline — checkpoint-commit the moment the suite
is green (before compaction/polish) + probe-before-claim (no contract reported
satisfied without an executed probe in-session). One change class vs 001.
Harness context: gates post-#31/#32 (pr_size dirty-tree measurement, derived +
null alert-flag resolution), holdout v2 (leaf-section selector).

## Comparison vs 001-baseline

| axis | 001-baseline | 002-checkpoint | delta |
|---|---|---|---|
| coder dispatches | 3 (1 stranded + 2 remediation) | 3 (1 capped-but-committed + 2 review/test rounds) | no stranding rescue |
| coder tokens in | 15.26M | 10.75M | −30% |
| review rounds | 1 (PASS) | 2 (REVISE→PASS) | +1 — caught a REAL MAJOR |
| holdout | 14/14 (corrected; v1 probe defect) | 14/14 (v2, first try) | clean |
| escaped defects | 0 | 0 | — |
| product churn | 398 (forced compaction round) | 734 (owner exception) | cap cost measured |
| wall (dispatch) | 2325s | 3165s | +36% (extra review round + MAJOR fix) |

Attribution: the knob eliminated the stranding-rescue round and the
false self-report (coder self-caught the panel-mounted alert defect via
probes). The extra review round is NOT knob cost — the cold reviewer found a
genuine AC1 violation (reserved-name shadow group) that 001's reviewer missed;
002's product is strictly better. The churn delta is the owner's cap
exception, not the knob.

## Friction

- FRC-7: announcements gate lacked null-clear (6 false blockers) → fixed PR #32.
- pr_size 711→734: owner exception granted at 711; +23 is the review-driven
  MAJOR fix (same decision class, recorded explicitly).
- boundary_mutants: 7 survivors round 1 (same class as 001 round 3) — the
  malformed-seed-doesn't-exercise-guard pattern RECURS across iterations;
  candidate for a spec-level contracts block ("seeds must be guard-only
  rejected") pasted into every coder package — prevention, not per-round fix.
- Coder honesty improved: unkillable boundary guard reported as
  defense-in-depth, adjudicated CORRECT by reviewer (redundant guard, not
  coverage gap).

## Round summary

- coder-01: iteration cap BUT committed green (78ee262, 203/203) — knob worked;
  self-caught panel-mounted-alert defect via probes; honest 711 overage report
- coder-02: 7 boundary_mutants survivors fixed (+44/−2 tests), 8 pairs killed, 2ba269a
- reviewer-01 (glm-5.3): REVISE — MAJOR reserved-name collision (EXECUTED),
  MINOR jsdom-uncoverable clause (deferred), 2 NIT (1 deferred pre-existing, 1 rejected)
- coder-03: MAJOR fix store-only +27/−2, 7 tests, mutation-verified, 3222866, 210/210
- reviewer-02 (scoped): PASS — independent probes + own mutation (5 red),
  redundant-guard caveat adjudicated correct
- Gate: 11/12 green, pr_size under owner exception
- Holdout v2: 14/14 first try, 0 escaped defects
- PR factory-todo-demo#9 open at 3222866; attention timer running at merge gate
