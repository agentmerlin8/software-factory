# Carry-forward — 003-contracts → 004 (frozen CAT-1 spec unchanged)

## A. Accepted harness (do not re-litigate)

- KNOB-002a/b (checkpoint-commit + probe-before-claim) and KNOB-003
  (guard-only-rejected seeds) are standing contracts, retained in the 004
  package. KNOB-004 adds unique test names + explicit cross-product guard
  semantics (the two package-knowledge gaps that cost 003's round 2).
- Gate fixes landed: FRC-9 (standalone guard mutants parseable, PR #33) and
  FRC-8 pre-check (duplicate claim names refused up front, PR #34). Holdout
  v3 grades accessible names, not DOM text shapes (PR #34).

## B. Deferred / rejected findings from 003 (carry as notes)

1. RVW-02 (rejected): checkpoint commits on the iteration branch are the
   accepted KNOB-002 harness; the one-commit DoD boundary is the (discarded)
   merge. Do NOT squash history to satisfy it.
2. RVW-03 (rejected): in-repo contrast assertions duplicate the deterministic
   contrast gate. The gate is the evidence.
3. RVW-01 (fixed@91eecc2): addTaskWithSnapshot write-boundary merge + failure
   tests now exist — keep them green; extend, don't duplicate.

## C. Still-open deferrals from 001/002 (unchanged)

1. MINOR: handleSetTaskCategory announcement counts FULL committed list vs
   filterTasks siblings — spoken/visible count can disagree under Active filter.
2. NIT: move announcement resolves category name from local React state
   while store validates — cross-tab window can announce "Uncategorized".
3. NIT (pre-existing TOD-1): handleSubmit post-write readback via loadTasks()
   — read failure after successful save renders empty list. Future story.

## D. Execution-discipline note (candidate 005 knob, NOT part of 004)

003's coder-01 checkpoint-committed the implementation but hit the iteration
cap mid-COMPACTION with a dirty tree (orchestrator rescue-commit 0d741ce).
KNOB-002a says commit when green — extend it mentally to EVERY green pass
(compaction included) if you find yourself mid-pass near budget; a stranded
green delta costs an orchestrator intervention. This is guidance, not the
004 measured knob.

## E. Measurement note

human_min NOT RECORDED for 001–003 (gates landed while owner AFK). 004's
attention timer starts at gate presentation; owner expects to be present.
