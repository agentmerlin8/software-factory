You are the CODER, round 3 for CAT-1 iteration 003-contracts — dispositioning ONE MINOR review finding (test coverage gap; product code verified correct by the reviewer's own executed probe). Work in /home/merlin/.hermes/cache/scratch/wt-cat1-003-contracts on branch cat-1-003-contracts (HEAD b8066bd, suite 210/210 green, tree clean).

EXACT TASK — CAT1-RVW-01 (MINOR): addTaskWithSnapshot is a binding-contract mutation path (strict read + write-boundary merge + committed snapshot) but has NO in-repo write-boundary merge test, unlike addCategory/removeCategory/setTaskCategory. The cold reviewer executed a scratch probe proving the code correct (merge preserved concurrent commit, snapshot matched storage, failure left store byte-identical) — port that coverage into the repo.

ADD to src/categories.spec.ts, inside describe("CAT-1 — extended addTask / addTaskWithSnapshot") (~line 620), TWO tests:

1. "merges a task another tab commits between the strict read and the write" —
   seed one existing task via a top-of-file helper or seedCategories-style literal;
   mock Storage.prototype.getItem so the FIRST tasks-key read injects a concurrent
   task commit (pattern: copy the removeCategory merge test at ~line 391 — realGet/
   realSet captured, counter-gated injection, JSON.parse(realGet.call(this,key)||"[]")
   then realSet with [...current, other]). Call addTaskWithSnapshot("Mine"). Assert:
   result.tasks contains the pre-existing task, the concurrent task, and the new task
   (ids sorted); result.task is the new one; loadTasks() deep-equals result.tasks
   (committed snapshot, no readback divergence); the concurrent task is byte-intact.
2. "propagates a write failure leaving the store unchanged (addTaskWithSnapshot)" —
   seed a task; spy setItem to throw QuotaExceededError; expect addTaskWithSnapshot
   to THROW; loadTasks() deep-equals the pre-failure list; subscribe callback count 0
   (no emit on failure — match the setTaskCategory write-failure test pattern ~line 595).

CONSTRAINTS:
- Test file ONLY: src/categories.spec.ts. Do NOT touch src/store.ts, src/App.tsx,
  src/index.css, src/Categories.test.tsx, src/store.spec.ts, src/App.test.tsx.
- Test names UNIQUE in-file (FRC-8: the boundary gate isolates claims via -t).
- KNOB-003 still binds: if you seed any malformed entry, it must be guard-only-
  rejected and asserted absent; these two tests need NO malformed seeds (valid
  concurrency data only — spread of loaded arrays is not a claim).
- Mutation-verify the merge test both directions: in a SCRATCH COPY outside the
  worktree (or edit-restore with sha256 verify), replace the write-boundary re-read
  in addTaskWithSnapshot with the stale first read (clobber variant) → the new test
  must FAIL → restore byte-identical → PASS. Report the pair. The worktree itself
  must end clean except your test additions.
- Full suite `npx vitest run` green (212+), `npm run build` + `npx tsc -b` +
  `npm run lint` green.
- ONE commit: "CAT-1 [003-contracts]: addTaskWithSnapshot write-boundary merge + failure tests (review MINOR-1)". Do NOT push.
- First edit within 10 tool calls. Read only src/categories.spec.ts and src/store.ts (read-only).
