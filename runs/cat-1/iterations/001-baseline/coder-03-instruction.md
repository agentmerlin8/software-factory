You are the CODER, remediation round 3 for story CAT-1. Work in the existing worktree on branch cat-1-001-baseline (round-2 commit b390b0a is HEAD; suite 188/188 green; product+visual churn 398 vs 400 cap — you have ~2 lines of headroom, so prefer minimal edits).

EXACT TASK — fix two self-certifying tests (deterministic boundary_mutants gate, verified by the orchestrator with the exact mutant):

The gate deletes the `!isTask(entry)` guard in src/store.ts readTasksStrict (line ~81: `if (!isTask(entry) || seen.has(entry.id)) continue;` → `if (seen.has(entry.id)) continue;`) and requires each test that CLAIMS malformed-payload coverage to go RED. Both stay GREEN because their seeded malformed entries are all either non-objects or fail OTHER clauses (dedupe/trim), so the isTask guard is never the clause that rejects them:

1. src/categories.spec.ts :: "drops bad entries, trims names, dedupes ids and case-insensitive names" (line ~110). Its payload has null/42/"str"/[]/numeric-id/missing-name/empty-id/blank-name entries — with the guard deleted, `entry.id` on null throws... actually it PASSES (verified). Add at least one seed entry that is an OBJECT passing every other clause but failing isTask — e.g. `{ id: "bad-task", title: 42, completed: "no", createdAt: "x" }` is wrong-shape for a CATEGORY; think about what isTask rejects that the category dedupe/trim clauses do not, and craft the seed so ONLY the deleted guard lets it through. Simplest reliable shape: an entry that is a valid-looking object with string id and string name but is rejected by isTask for a reason the later clauses don't cover — inspect isTask (line ~48) and isCategory (line ~104) and pick the discriminating field. The expected-output assertion must then fail when the guard is deleted (the bad entry appears in loadCategories() output).
2. src/Categories.test.tsx :: "malformed stored category payloads are sanitized — no crash, orphans fall back" (line ~312). Same fix at the component level: seed the categories store with an entry that only isCategory rejects... NOTE: the gate mutates the TASK guard (!isTask), so this test must seed a malformed TASK entry in the tasks store (saveTasks bypasses validation — seed localStorage directly with the tasks key instead) that only isTask rejects, and assert the rendered list/counts exclude it. With the guard deleted the bad task renders and the count assertion fails.

CONSTRAINTS:
- Do NOT touch src/store.ts, src/App.tsx, src/index.css (product code is correct; the gate finding is about TEST strength).
- Do NOT touch src/store.spec.ts or src/App.test.tsx (pre-existing, byte-identical requirement).
- Keep all existing assertions; ADD seeds + assertions.
- VERIFY each fix with the exact mutant yourself: delete `!isTask(entry) || ` from src/store.ts line ~81, run `npx vitest run <testfile> -t "<test name>"`, require FAIL (1 failed), restore src/store.ts byte-identical (cp backup), require PASS. Report both directions per test.
- Full suite `npx vitest run` must stay green (188+).
- Amend or add ONE commit on cat-1-001-baseline (message: "CAT-1 [001-baseline]: strengthen boundary tests — kill isTask mutant"). Do NOT push.
- First edit within 10 tool calls. Read only the two test files and src/store.ts (read-only).
