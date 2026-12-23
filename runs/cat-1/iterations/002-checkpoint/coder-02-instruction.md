You are the CODER, remediation round 2 for CAT-1 iteration 002-checkpoint. Work in the existing worktree on branch cat-1-002-checkpoint (HEAD 78ee262, suite 203/203 green, tree clean).

EXACT TASK — fix self-certifying tests (deterministic boundary_mutants gate; orchestrator reproduced the first survivor with the exact mutant).

The gate deletes per-entry boundary guards in src/store.ts one at a time and requires each test that CLAIMS malformed-payload coverage to go RED. Seven survivor pairs reported:

Guard `!isTask(entry)` deleted (readTasksStrict loop) — these tests still PASS:
1. src/categories.spec.ts :: "drops entries with missing fields or wrong field types"
2. src/categories.spec.ts :: "keeps valid entries and drops only the malformed ones"
3. src/categories.spec.ts :: "rejects a duplicate another tab commits between the check and the write boundary"
4. src/categories.spec.ts :: "preserves a category another tab added at the category write boundary"

Guard `!isCategory(entry)` deleted (readCategoriesStrict loop) — these still PASS:
5. src/categories.spec.ts :: "drops entries with missing fields or wrong field types"
6. src/categories.spec.ts :: "rejects a duplicate another tab commits between the check and the write boundary"
7. src/categories.spec.ts :: "preserves a category another tab added at the category write boundary"

ROOT CAUSE (verified pattern from iteration 001): the seeded malformed entries are rejected by OTHER clauses (dedupe/trim/shape checks elsewhere) or never reach the guarded loop, so deleting the guard changes nothing observable. For tests 3/4/6/7 (cross-tab write-boundary tests) the claim is incidental — they seed a malformed entry but assert merge behavior; EITHER add an assertion that the malformed entry is excluded from the result (so the guard deletion becomes observable) OR remove the malformed seed if it serves no purpose (the gate discovers claims from seeded payloads; no seed = no claim). Prefer strengthening: a write-boundary test that ALSO proves sanitization is strictly better.

FIX RECIPE per guard:
- Craft a seed entry that is an OBJECT with a string id passing every OTHER clause of the loop, rejected ONLY by the deleted guard. Inspect isTask (src/store.ts ~line 48) and isCategory (~line 104) to pick the discriminating field (e.g. for isTask: a category-shaped object {id:"x", name:"y"} has no title/completed/createdAt; for isCategory: a task-shaped object with title/completed/createdAt but name missing or non-string).
- Assert the bad entry is ABSENT from the load result (deep-equal the expected clean array, or assert length + ids).
- For component-level claims (if any in Categories.test.tsx): seed localStorage directly (bypass saveTasks validation) and assert the ghost row/count is absent.

VERIFY each fix with the exact mutant yourself, both directions:
- delete `!isTask(entry) || ` from the readTasksStrict guard → run the named test → require FAIL → restore byte-identical → require PASS
- same for `!isCategory(entry) || ` in readCategoriesStrict
Report each pair. A test that stays green on its mutant is still defective.

CONSTRAINTS:
- Test files ONLY (src/categories.spec.ts, src/Categories.test.tsx). Do NOT touch src/store.ts, src/App.tsx, src/index.css (product is correct; owner granted a size exception — do not compact).
- Do NOT touch src/store.spec.ts / src/App.test.tsx (pre-existing, byte-identical).
- Keep all existing assertions; ADD seeds/assertions (or drop a purposeless malformed seed per the recipe).
- Full suite `npx vitest run` green (203+), build + lint green.
- ONE commit: "CAT-1 [002-checkpoint]: strengthen boundary tests — kill isTask/isCategory mutants". Do NOT push.
- First edit within 10 tool calls. Read only the two test files and src/store.ts (read-only).
