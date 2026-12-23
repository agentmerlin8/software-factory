# Carry-forward — 002-checkpoint → 003 (frozen CAT-1 spec unchanged)

## A. Prevention contract — KNOB-003 (the 003 tuning knob)

The self-certifying-test class recurred in BOTH iterations (001 round 3,
002 round 1: malformed seeds rejected by OTHER clauses, so deleting the
guard under test changes nothing observable). Per the recurrence rule,
close the form space with a pinned contract, not another remediation round.
This block rides the 003 coder package as a marked [KNOB-003] addition;
the frozen spec stays byte-identical.

CONTRACT — guard-only-rejected seeds (binding on every boundary test):
1. Every malformed seed entry a test uses to claim boundary-guard coverage
   MUST be an object that passes EVERY OTHER clause of the guarded loop
   (id shape, dedupe, trim, name/title checks) and is rejected ONLY by the
   guard under test. Pick the discriminating field from the guard itself:
   for `!isTask(entry)` a category-shaped object {id:"x", name:"y"} (no
   title/completed/createdAt); for `!isCategory(entry)` a task-shaped
   object missing a string `name` (e.g. {id:"ghost", name:""}).
2. Assert the bad entry is ABSENT from the load/mutation result (deep-equal
   the clean array, or length + ids) — a seed with no assertion is no claim.
3. A write-boundary/concurrency test that seeds a malformed entry
   incidentally must EITHER assert its exclusion (preferred — proves
   sanitization AND merge) or drop the purposeless seed (the gate discovers
   claims from seeded payloads; no seed = no claim).
4. Before claiming done, mutation-verify each pair yourself: delete the
   guard clause → named test RED → restore byte-identical → GREEN. Report
   each pair. A test that stays green on its mutant is defective.

## B. Deferred findings from 002 review (do not re-litigate; carry as notes)

1. MINOR (deferred): jsdom-uncoverable clause — correct behavior the test
   environment cannot observe; accepted at store level. (002 reviewer-01)
2. NIT (deferred, pre-existing TOD-1): handleSubmit post-write readback via
   loadTasks() — read failure after successful save renders empty list.
   Future story: readback-after-write class.
3. NIT (rejected): redundant boundary re-check in addCategory is
   defense-in-depth, adjudicated CORRECT by reviewer-02 (unkillable alone;
   race test kills the pair collectively). Not a coverage gap.

## C. Still-open deferrals from 001-baseline (unchanged, see 001 CARRY-FORWARD.md)

1. MINOR: handleSetTaskCategory announcement counts FULL committed list vs
   filterTasks siblings — spoken/visible count can disagree under Active filter.
2. NIT: move announcement resolves category name from local React state
   while store validates — cross-tab window can announce "Uncategorized".

## D. Measurement note for the 003 comparison

002 human_min: NOT RECORDED as active attention (merge gate unanswered;
883.1-min idle-hold upper bound in ledger correction + ATTENTION-NOTE.md).
003 must start the attention timer when its gate is PRESENTED and stop it
when the owner answers, so the axis is finally measured.
