# Friction — 001-baseline

## FRC-1: pr_size gate false-passes on uncommitted work (gate defect)
`factory gate` diffs base→HEAD. Round-1 coder hit its iteration cap with all
work UNCOMMITTED, so base→HEAD was empty and `pr_size: true` while real
product+visual churn was ~613 vs the 400 cap. The coder then burned its
remaining budget compacting code against a budget the gate reported as
already satisfied. Two lessons:
- pr_size (and any diff-based check) must measure the WORKING TREE when it is
  dirty (execution.py's _capture_diff_patch already does exactly this —
  temporary index + git add -A + diff --cached), or refuse with
  "misconfigured: working tree is not clean" like untouched_tests does.
  A silent true on an empty diff is the worst of the three options.
- The coder prompt should tell the worker to COMMIT EARLY (checkpoint commit
  after green tests) so an iteration cap never strands uncommitted work.

## FRC-2: coder iteration cap stranded a complete, green implementation
Round 1: exit=2 (iteration limit), 9.25M in / 109K out tokens, 561s wall.
Tree was 187/187 green but uncommitted; honest status report left in output.
Recovery per skill: judge the tree, not the exit code. Remediation round 2
dispatched with exact findings (no re-exploration).

## FRC-3: stale-alert-flag class escaped the coder's self-report
Coder report claimed "stale-flag clearing on all success paths"; the
deterministic announcements gate found SIX handlers never clearing
alertActive on success. Gate caught what the author's self-report asserted —
the prevention loop working as designed. (Class already has a gate; this is
a coder-compliance failure, not a coverage gap.)

## FRC-4: announcements gate false-blocker on DERIVED alert flags (gate defect)
Round 2 cleared all three underlying flags (rejected/categoryError/storageFailed)
on every success path, with a regression test proving the alert unmounts.
The gate still failed 6 handlers: it extracts flag names from
`role={alertActive ? "alert" : ...}` and demands literal `setAlertActive(false)`
— but alertActive is a derived const with no setter. At base the expression was
inline (`rejected || storageFailed ? ...`) so the regex worked; the named-const
refactor broke it. Disposition: REFUTED by execution (handler reads + regression
test). Gate-extension candidate (meta lane): resolve derived alert consts to
their underlying useState setters before demanding clears. Reviewer-precision
data point: gate false-positive class = derived-flag blindness.

## FRC-5: reviewer package boilerplate (noted in meta chat, pre-existing)
Sealed skeleton gives read-only roles the story's "Manifest (files you may
touch)" + "Expected outputs: code committed" — semantically wrong for
reviewers; role instruction + planning_guard override in practice. Future:
role-aware seal variant.

## FRC-6: HLD-GROUP holdout probe false-fails on wrapper sections (probe defect)
Frozen run: 13/14, HLD-GROUP "expected 4 to be 3". Executed diagnosis
(instrumented copy in evidence/hld-group-probe/, frozen suite untouched):
the probe's selector `section[aria-label], .wf-group, section` also matches
the OUTER `<section class="list-section" aria-label="Tasks">` wrapper — its
querySelector('h2') finds the first nested group heading, duplicating
"Errands (1)". Product groups are correct (alphabetical, Uncategorized last,
filtered counts, newest-first). The scratch reference used flat .wf-group
sections, so both-direction validation never saw a wrapper. Re-grade with a
leaf-section filter (`!s.querySelector("section")`): 14/14 PASS.
Correction event in ledger; frozen suite needs a VERSION BUMP (meta slice,
recorded in REPEAT-RUN history) — never silently edited mid-comparison.
Lesson: holdout probes must assert the contract (three groups, ordered,
counted) without assuming a DOM nesting shape the spec never mandated.
