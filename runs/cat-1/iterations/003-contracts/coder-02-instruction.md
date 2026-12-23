You are the CODER, remediation round 2 for CAT-1 iteration 003-contracts. Work in the existing worktree /home/merlin/.hermes/cache/scratch/wt-cat1-003-contracts on branch cat-1-003-contracts (HEAD 0d741ce, suite 210/210 green, tree clean — orchestrator verified and checkpoint-committed the stranded compaction delta).

EXACT TASK — make the deterministic boundary_mutants gate pass. Orchestrator ran it on the clean tree: 11/12 checks green, ONE failure:
  boundary_mutants: inconclusive: could not isolate test 'propagates storage READ errors (strict mutation read)' in src/categories.spec.ts (exit=0, counts=(4, 0))

The gate deletes `!isTask(entry) || ` (src/store.ts:79) and `!isCategory(entry)` (src/store.ts:288) one at a time and runs EACH discovered claim test in isolation via `npx vitest run <file> -t <escaped-name>`. It requires exactly ONE test to match each claim name. Your file has FOUR tests named "propagates storage READ errors (strict mutation read)" (lines ~278, ~458, ~581, ~626) — the -t filter matches all 4, so the gate cannot isolate and fails closed. Two of them are also discovered as claims because their bodies contain seedWorld()/JSON.stringify literals the claim heuristic reads.

FIX RECIPE (test files ONLY — src/categories.spec.ts, src/Categories.test.tsx; do NOT touch src/store.ts, src/App.tsx, src/index.css, src/store.spec.ts, src/App.test.tsx):

1. RENAME the four duplicate test names to be unique per operation, e.g.:
   - "propagates storage READ errors (addCategory strict read)"
   - "propagates storage READ errors (removeCategory strict read)"
   - "propagates storage READ errors (setTaskCategory strict read)"
   - "propagates storage READ errors (addTask strict read)"
   Keep every assertion identical. Unique names are required for -t isolation.

2. REMOVE INCIDENTAL CLAIMS from the two read-error tests the gate discovered (addCategory ~278 and removeCategory ~458): their seedWorld()/seed literals make the claim heuristic treat them as element-validation claims, but they assert error propagation, not sanitization. Move their seeding into a helper defined at the TOP of the file (before the first it(), like seedCategoriesRaw) so the literal is not inside the it() body slice — e.g. a shared `seedConcurrencyWorld()` helper used by the removeCategory/setTaskCategory describes. Do NOT weaken any assertion. (The setTaskCategory/addTask read-error tests were not discovered as claims; renaming alone suffices for them, but using the helper everywhere is cleaner.)

3. KNOB-003 — every test that CLAIMS boundary coverage must kill BOTH guard mutants (the gate runs every claim against every guard site):
   - The six guard-only category-drop tests + "keeps valid entries and drops only the malformed ones" currently seed only the categories key. ADD a guard-only-rejected TASK probe to each: seed the tasks key (via a top-of-file helper, e.g. seedGhostTask() writing [{id:"ghost-task", name:"Ghost"}] — a category-shaped object with a string id, rejected ONLY by !isTask) and assert `loadTasks()` excludes it (toEqual([]) or deep-equal the clean array). Now each test kills !isCategory (its category seed) AND !isTask (its task probe).
   - "returns null when another tab removed the target between reads" (~395): replace the inline `JSON.stringify([cat("work","Work")])` with a top-of-file serialize helper so the cat(...) call expression is not misread as a malformed literal. If it remains a claim after that, give it the same dual-seed treatment (assert the ghost task is excluded from the merged result).
   - Categories.test.tsx "malformed stored category entries are dropped and orphans fall back to Uncategorized" (~394): the seed currently ends with `null`, which MASKS later entries (catch-path, not guard claim) — drop the null element. Seed the tasks key directly with a guard-only malformed task ({id:"bad-task", name:"Ghost task"}) alongside the valid tasks (bypass saveTasks validation), and assert exclusion/counts so the test goes RED under EITHER guard deletion (e.g. ghost task must not render as a row; Uncategorized count stays 1).

4. VERIFY in-session, both directions, and report each pair:
   - delete `!isTask(entry) || ` from src/store.ts:79 → run each claim test isolated (-t unique name) → require FAIL → restore byte-identical (sha256) → require PASS
   - delete `!isCategory(entry)` from src/store.ts:288 (the whole `if (!isCategory(entry)) continue;` guard call — match the gate's deletion semantics: it removes the `!isCategory(entry)` call text, leaving `if ( || seen...)` style syntax per the gate's mutant construction; inspect factory/mutation.py _discover_boundary_guards if unsure) → same both-direction proof per claim
   - then run the factory gate end-to-end: cd /home/merlin/Work/software-factory && PYTHONPATH=. python3 -m factory gate --workdir /home/merlin/.hermes/cache/scratch/wt-cat1-003-contracts --base bd5642e --manifest src/store.ts,src/store.spec.ts,src/App.tsx,src/App.test.tsx,src/index.css,src/categories.spec.ts,src/Categories.test.tsx — require boundary_mutants "verified" and ALL checks green.

CONSTRAINTS:
- Test files ONLY. Product code is correct and size-budgeted (396 product+visual lines, under the 400 cap) — do NOT compact or restyle anything.
- Keep all existing assertions; ADD seeds/assertions or move literals into top-of-file helpers. Pre-existing test files stay byte-identical.
- Full suite `npx vitest run` green (210+), `npm run build` + `npx tsc -b` + `npm run lint` green.
- ONE commit: "CAT-1 [003-contracts]: boundary tests kill both guard mutants; unique -t names". Do NOT push.
- First edit within 10 tool calls. Read only the two CREATE test files and src/store.ts (read-only).
