You are the CODER, remediation round 2 for story CAT-1 (categories for tasks). The pinned story and decomposition are in this package. Work in the existing worktree on branch cat-1-001-baseline (already checked out at base bd5642e with round-1 work UNCOMMITTED in the tree).

RESUME STATE (verified by the orchestrator, do not re-explore):
- `npx vitest run` = 187/187 green RIGHT NOW (141 baseline + 46 new). Build green.
- Round 1 hit its iteration cap before committing. Your job is to FINISH, not rebuild.
- Current churn (git diff --numstat vs bd5642e, plus untracked new files): src/App.tsx 289+52, src/store.ts 206+1, src/index.css 38+0. Product+visual total ~613 vs the 400-line review budget. Test files (src/categories.spec.ts 468 lines, src/Categories.test.tsx 405 lines) are counted SEPARATELY — do NOT shrink or delete tests to fit the budget.

EXACT FINDINGS TO FIX (from the deterministic gate, verified):
1. stale-alert-flag class: in src/App.tsx, `alertActive` (line ~361: `rejected || categoryError !== "" || storageFailed`) is never cleared on the SUCCESS paths of handleSubmit, handleToggle, handleDelete, handleFilter, handleRemoveCategory, handleSetTaskCategory. A stale assertive alert survives a successful mutation. Clear the underlying error flags on every mutation success path (the existing pattern for the original handlers is in the base version of App.tsx — reuse it, do not invent a new mechanism).
2. Review-surface budget: compact src/App.tsx and src/store.ts (comments, redundant intermediate variables, JSX whitespace) until product+visual churn (added+deleted, excluding *.spec.ts/*.test.tsx) is <= 400. Measure with: git add -A && git diff --cached --numstat bd5642e — sum added+deleted for src/App.tsx, src/store.ts, src/index.css only. Do NOT remove functionality, ACs, accessibility attributes, announcements, or failure handling to fit. If <=400 is genuinely unreachable without cutting AC coverage, STOP and report the minimum reachable number — do not silently cut scope.
3. Mutation-verify the load-bearing new tests BEFORE committing: for each of (a) removeCategory moves tasks to Uncategorized, (b) groupTasks filtered counts, (c) write-boundary re-read merge, (d) case-insensitive duplicate category rejection, (e) stale-alert-flag clearing — temporarily break the implementation (one mutation at a time), run the named test, require FAIL, restore, require PASS. Report each pair. A test that stays green on its mutation is a defect: fix the test.
4. Re-run `npx vitest run` (all 187+ green), `npm run build`, `npm run lint` after your edits.
5. Confirm src/store.spec.ts and src/App.test.tsx are byte-identical to base (git diff bd5642e -- src/store.spec.ts src/App.test.tsx must be empty).
6. Commit ONE commit on cat-1-001-baseline with message "CAT-1 [001-baseline]: categories for tasks". Do NOT push, do NOT merge, do NOT touch any file outside the manifest.

Budget discipline: first edit within 10 tool calls. Read ONLY src/App.tsx, src/store.ts, src/index.css and the two new test files. If anything needed is missing, STOP and report.
