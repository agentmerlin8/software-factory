# CAT-1 iteration 001-baseline — scorecard

- Issue: agentmerlin8/factory-todo-demo#7 · base `bd5642e`
- PR: https://github.com/agentmerlin8/factory-todo-demo/pull/8
- Coder dispatches: 4
- Coder tokens: 15,257,419
- Non-coder tokens: 552,432
- Overhead ratio: 0.03620743456019658
- Wall time (dispatch): 2325s
- Human minutes: NOT RECORDED — use --attention-start/stop
- Holdout: 14 passed / 0 escaped defects
- Gate: PASS

## Tuning knob this iteration

BASELINE — no knob. Un-tuned reference: frozen spec + decomposition as-is,
process/coder.md, default routing (deepseek-v4.1-flash coder / glm-5.3 reviewer).

## Friction

See FRICTION.md — FRC-1 pr_size false-pass on dirty tree (gate defect),
FRC-2 iteration cap stranded uncommitted green work (round 1),
FRC-3 coder self-report claimed stale-flag fix the gate disproved (6 handlers),
FRC-4 announcements gate derived-flag blindness (6 false blockers, refuted by execution),
FRC-5 reviewer package boilerplate. Plus FRC-6 (holdout): HLD-GROUP probe's
broad section selector false-fails on a wrapper section — frozen suite needs a
version bump (meta slice); corrected re-grade 14/14, correction event in ledger.

## Round summary

- coder-01: iteration cap, green-but-uncommitted (exit 2) — remediation, not rebuild
- coder-02: stale-alert fix + compaction 613→398 + 5 mutation proofs + commit b390b0a
- coder-03: 2 self-certifying tests strengthened, isTask mutant killed both directions, commit b12dc58
- reviewer-01 (glm-5.3, cold): VERDICT PASS — 1 MINOR + 3 NIT, all dispositioned
  (3 deferred → CARRY-FORWARD.md, 1 rejected style-only)
- Gate: 11/12 green; announcements refuted by execution (FRC-4), disposition in ledger
- Holdout: frozen run 13/14 → probe defect diagnosed by execution → corrected re-grade 14/14, 0 escaped defects
