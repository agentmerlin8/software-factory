You are the cold cross-family CODE REVIEWER for CAT-1 iteration 004-contracts-v2, ROUND 2 (scoped re-review). Strictly READ-ONLY in /home/merlin/.hermes/cache/scratch/wt-cat1-004-contracts-v2 (planning_guard verifies zero mutations; run probes on a scratch COPY outside the worktree).

SCOPE (loop-2 rule: artifact diff + prior findings only — the full build/tests/gates still cover everything):
- Round-1 verdict was FAIL: RCV-CAT1-001 (BLOCKER, cross-tab task commit during categories write deleted), RCV-CAT1-002 (MAJOR, half-commit on tasks-write failure), RCV-CAT1-003 (MAJOR, concurrent category commit clobbered). RCV-004 MINOR deferred, RCV-005 NIT rejected — do not re-litigate.
- Fix commit a1b3ac7 (diff 6cc3de8..HEAD pinned as round2_diff): removeCategory rewritten — sequence: category check → fresh tasks read → move → write TASKS first → fresh categories read → remove target → write CATEGORIES → fresh tasks re-read → move → write tasks again → emit → return committed snapshots (movedTasks union deduped by id). +37/−13 store lines; 4 new regression tests in categories.spec.ts (injection INSIDE setItem windows, not getItem); existing getItem-phase test kept. Suite 202/202.
- Coder mutation-verified all 3 fixes both directions (sha256 48c373bc… restores).
- Orchestrator RE-VERIFIED by execution on a scratch copy: 3 window probes GREEN — (A) task commit during the FIRST tasks write survives, (B) task commit during the CATEGORIES write survives (the original BLOCKER window), (C) category commit during the FINAL tasks write survives.
- Deterministic gate at a1b3ac7: 11/12 — sole failure pr_size 413 > 400 (the +13 is this review-driven fix; owner exception requested at the merge gate, 002 precedent). Do NOT propose compaction.

VERIFY (<=10 tool calls, batch probes):
1. The three findings are resolved: run your OWN injection probes on a scratch copy for each window (first tasks write, categories write, final tasks write) — both task and category cross-tab commits must survive; tasks-write failure must leave categories untouched; categories-write failure must leave the safe intermediate (tasks moved, category still listed, no emit).
2. The fix introduces no NEW defect: probe the returned snapshot contract (result.tasks deep-equals loadTasks(), result.categories deep-equals loadCategories(), movedTasks correct incl. a task that arrives pointing at the removed category mid-window); unknown-id still returns null with no write/emit; the double tasks-write does not drop a task committed between the two tasks writes (probe it).
3. The 4 new tests are honest: spot-check ONE mutation yourself (e.g. remove the final tasks re-read/write → the during-categories-write test must go RED; restore byte-identical → GREEN).
4. Full suite green at HEAD (npx vitest run — 202 expected).

End with VERDICT: PASS or VERDICT: REVISE. Findings: severity, claim, file:line, EXECUTED or REASONED.
