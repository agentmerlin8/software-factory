# Friction — 002-checkpoint

- FRC-7: announcements gate lacked null-clear semantics → 6 false blockers.
  Fixed in meta lane PR #32 (null accepted as alert-flag clear). Harness
  version for this iteration: post-#31/#32.
- pr_size 711→734: owner exception granted at 711; +23 lines are the
  review-driven MAJOR fix (reserved-name collision). Same decision class,
  recorded explicitly — not knob cost.
- boundary_mutants: 7 survivor pairs round 1 — malformed seeds rejected by
  OTHER clauses, never exercising the guard under test. SAME class as
  001-baseline round 3 (~2-iteration recurrence). Remediation round 2
  (coder-02) fixed all 8 pairs with guard-only-rejected seeds, mutation-
  verified both directions. PREVENTION queued as iteration 003 knob:
  contracts block pinned into the coder package ("every malformed seed must
  be rejected ONLY by the guard under test").
- Merge gate presented 2026-12-22T03:52Z went unanswered; PR #9 closed
  unmerged per protocol 2026-12-22T18:35:52Z. Attention window 883.1 min is
  an UPPER BOUND of idle hold, active attention ~0 — see ATTENTION-NOTE.md
  and the ledger correction event. human_min axis for 002 is effectively
  unmeasured-active; do not compare it as human cost.
- Coder honesty improved under KNOB-002: unkillable boundary re-check
  reported as defense-in-depth; round-2 reviewer adjudicated CORRECT
  (redundant guard, not coverage gap). No false self-reports this iteration.
