# CAT-1 iteration 003-contracts — scorecard

- Issue: agentmerlin8/factory-todo-demo#7 · base `bd5642e`
- PR: https://github.com/agentmerlin8/factory-todo-demo/pull/10 (head 91eecc2)
- Dispatches (total): 5 (3 coder + 2 reviewer)
- Coder tokens: 13,901,565
- Non-coder tokens: 1,566,889
- Overhead ratio: 0.1127
- Wall time (dispatch): 2278s
- Human minutes: NOT RECORDED — owner AFK during the gate window; timer cleared per owner instruction (idle hold ≠ active attention; same treatment as 002)
- Holdout: frozen run 13/14; corrected re-grade **14/14, 0 escaped defects**
  (HLD-CATADD probe defect — textContent option labels vs product's label/aria-label
  attributes; diagnosed by execution, correction event on record, v3 bump queued)
- Gate: **12/12 PASS** at final head (post-FRC-9 harness, PR #33)
- Review: PASS round 1 (2 MINOR + 1 NIT, all dispositioned) → PASS round 2 (0 findings,
  independent emit-before-write mutant verified by reviewer)

## Tuning knob this iteration

KNOB-003: dispatch-package CONTENT — guard-only-rejected-seeds contracts block
(pinned into the coder package + 002 CARRY-FORWARD.md as input). One change
class vs 002; KNOB-002 execution discipline retained as accepted harness.
Harness context: gates post-#31/#32/#33 (FRC-9 standalone-guard mutant fix
landed MID-iteration in the meta lane — see attribution).

## Comparison vs 002-checkpoint (attribute per axis)

| axis | 001-baseline | 002-checkpoint | 003-contracts | delta 003 vs 002 |
|---|---|---|---|---|
| coder tokens | 15.26M | 10.75M | 13.90M | +29% — NOT knob cost (see attribution) |
| non-coder tokens | 0.55M | 0.81M | 1.57M | +93% — 2 review rounds + scoped r2 |
| coder dispatches | 3 | 3 | 3 | same count, different mix |
| review rounds | 1 | 2 | 2 | same |
| wall (dispatch) | 2325s | 3165s | 2278s | −28% |
| holdout | 14/14 (corrected) | 14/14 first try | 14/14 (corrected re-grade) | probe defect, not product |
| escaped defects | 0 | 0 | 0 | — |
| product churn | 398 | 734 (exception) | 396 | back under cap, no exception |
| boundary remediation | 1 round (r3) | 1 round (r2, 7 survivors) | 1 round (r2, FRC-8+FRC-9) | class SHIFTED — see below |

Attribution (honest, per axis):
1. KNOB-003 PARTIAL WIN on its target class: coder-01 PROACTIVELY wrote
   guard-only-rejected seeds (six named isCategory-clause tests) — the class
   that cost a remediation round in BOTH 001 and 002 did not recur as
   survivor-pairs. The 003 round-2 was NOT a self-certifying-test fix.
2. Round-2 cost belongs to TWO NEW HARNESS CLASSES, not the knob:
   FRC-8 (duplicate test names break -t isolation) and FRC-9 (standalone
   guard mutant unparseable — a GATE defect, fixed in meta lane PR #33
   mid-iteration). coder-01's cap-stranding of the compaction delta also
   recurred (KNOB-002a held the implementation; the checkpoint discipline
   needs to extend to every green pass).
3. Token delta vs 002 is dominated by coder-01's cap-hit exploration
   (9.94M in one dispatch) + the FRC-9 escalation round; the contracts
   block itself is ~1.5KB of package content. 002's coder-01 also cap-hit
   (10.75M total) — the 003 coder spent its budget on gate-discovery
   research (it read factory/mutation.py) rather than compaction.
4. Wall −28% and churn 396 (no owner exception needed) are real wins;
   product quality equal-or-better (reviewer's independent mutants killed
   9+2+1+1 tests; round-2 reviewer found ZERO findings).
5. Round-3 (RVW-01 coverage port) is quality earned — same class as 002's
   extra round: the cold reviewer found a real gap (missing merge test on
   a binding-contract path), code already correct.

VERDICT on the knob: the contracts block changed first-pass behavior in the
intended direction (proactive guard-only seeds, zero survivor pairs), but the
iteration's remediation cost moved to harness classes the knob doesn't cover.
Next prevention candidates: unique-test-name contract line (FRC-8), checkpoint
EVERY green pass (KNOB-002a extension), holdout v3 accessible-name selectors.

## Friction

See FRICTION.md — FRC-8 (unique names), FRC-9 (standalone guard mutant,
FIXED PR #33), incidental-claim recurrence (top-of-file helpers), cap-stranding
of compaction delta, holdout probe textContent assumption (FRC-6 class recur).

## Round summary

- coder-01: iteration cap (846s, 9.94M) BUT implementation checkpoint-committed
  green (30f0fec, 210/210); compaction delta stranded → orchestrator checkpoint
  0d741ce (ledger correction); proactive guard-only seeds present
- gate on clean tree: 11/12 — boundary_mutants inconclusive (FRC-8 duplicate names)
- coder-02 (273s, 2.81M): unique names + dual-key ghost probes + helper moves;
  8/8 claims kill !isTask both directions; ESCALATED FRC-9 correctly (refused
  to hide claims) → meta-lane gate fix PR #33 (4 regressions, 2 FAIL pre-fix,
  suite 325) → gate 12/12 at b8066bd
- reviewer-01 (glm-5.3, 645s, 1.36M): PASS — 2 MINOR + 1 NIT, all executed probes;
  RVW-01 fix-in-round, RVW-02/03 rejected with evidence
- coder-03 (136s, 0.96M): RVW-01 merge + failure tests, 212/212, 91eecc2;
  orchestrator RE-VERIFIED clobber mutant RED→GREEN (sha256-matched restore)
- reviewer-02 (scoped, 378s, 0.13M): PASS, 0 findings, independent
  emit-before-write mutant RED→GREEN on scratch copy
- PR factory-todo-demo#10 CLOSED unmerged per protocol at 91eecc2; demo main
  stays bd5642e; holdout frozen 13/14 → corrected re-grade 14/14 (probe defect
  dispositioned + correction event); human_min NOT RECORDED (owner AFK)
