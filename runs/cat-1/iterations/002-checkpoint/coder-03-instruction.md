You are the CODER, remediation round 3 for CAT-1 iteration 002-checkpoint. Work in the existing worktree on branch cat-1-002-checkpoint (HEAD 2ba269a, suite 203/203 green, tree clean).

EXACT TASK — fix ONE MAJOR finding from the cold cross-family review (orchestrator RE-VERIFIED by execution on a scratch copy: addCategory("uncategorized") returns ok:true on an empty store):

MAJOR: the reserved name "Uncategorized" is not blocked. A user can create a category named "uncategorized" (any casing); it renders a SECOND group indistinguishable from the fixed Uncategorized group (two regions both labeled "Uncategorized, N tasks"), and the user row IS removable — effectively letting the user "remove Uncategorized", violating AC1's reservation. Root cause: hasCategoryName (src/store.ts:187) compares only against user rows, never UNCATEGORIZED_NAME.

FIX (tight scope, reviewer-prescribed, orchestrator-approved):
1. src/store.ts addCategory: reject the reserved name case-insensitively (trimmed comparison against UNCATEGORIZED_NAME) with reason "duplicate" — the existing feedback text "That category already exists." fits. Check BOTH the early check and the write-boundary re-check (a concurrent tab could commit it between check and write).
2. src/store.ts readCategoriesStrict: treat stored user rows whose trimmed name equals UNCATEGORIZED_NAME case-insensitively as invalid (drop them in sanitization). Their tasks' assignments then orphan → render falls back to the fixed Uncategorized group (safe by construction, AC6).
3. Tests in the CREATE files ONLY (src/categories.spec.ts, src/Categories.test.tsx):
   - addCategory("uncategorized"), ("UNCATEGORIZED"), (" Uncategorized ") → ok:false reason "duplicate", nothing written
   - write-boundary race: seed the reserved-name row via a concurrent-write simulation between check and commit → still rejected
   - stored reserved-name row is sanitized away on load; its tasks render under the fixed Uncategorized group; no duplicate group headings (component test: exactly ONE region labeled /uncategorized/i)
   - regression MUST fail on the defect: mutation-verify by reverting your guard (both directions) before claiming done.

CONSTRAINTS:
- Do NOT touch src/App.tsx or src/index.css (the fix is store-level; UI falls back correctly by construction). Do NOT touch src/store.spec.ts / src/App.test.tsx.
- Owner granted a pr_size exception (711 measured) — do NOT compact anything; keep the fix minimal and additive.
- Full suite green (203+), build + lint green. ONE commit: "CAT-1 [002-checkpoint]: block reserved Uncategorized name (review MAJOR-1)". Do NOT push.
- First edit within 10 tool calls. Read only src/store.ts and the two CREATE test files.
