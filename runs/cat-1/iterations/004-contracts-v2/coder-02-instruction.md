You are the CODER, revision round 2 for CAT-1 iteration 004-contracts-v2. Work in /home/merlin/.hermes/cache/scratch/wt-cat1-004-contracts-v2 on branch cat-1-004-contracts-v2 (HEAD 6cc3de8, suite 198/198 green, tree clean).

EXACT TASK — fix THREE verified write-boundary defects in src/store.ts removeCategory (cold cross-family reviewer found them; orchestrator RE-VERIFIED the BLOCKER by execution on a scratch copy: a cross-tab task commit injected DURING the categories setItem is permanently deleted — probe RED, expected ids to contain 't-tab-b', received ['t1']).

The current removeCategory reads both stores fresh, derives committedTasks/committedCats from those snapshots, then writes categories FIRST and tasks SECOND. The loss window opens AFTER the fresh reads: any cross-tab commit landing during/between the two setItem calls is clobbered by the stale derived snapshots. The shipped concurrency test injects during getItem (before the writes) and passes vacuously — it does not cover the real window.

FINDINGS TO FIX (all in removeCategory, src/store.ts ~221-239):
1. RCV-CAT1-001 (BLOCKER): cross-tab TASK commit during the categories write is deleted. Fix: re-read tasks AFTER the categories write and apply the move to the FRESH copy (merge by id — exactly the toggleTask/deleteTask/addTaskWithSnapshot discipline), so a task committed in the window survives (and if it points at the removed category, it is moved too).
2. RCV-CAT1-003 (MAJOR): cross-tab CATEGORY commit during the tasks read is clobbered — committedCats is a stale filtered overwrite. Fix: re-read categories immediately before the categories setItem and remove ONLY the target id from the FRESH list.
3. RCV-CAT1-002 (MAJOR): half-commit — if the tasks write throws after the categories write succeeded, the category is gone with tasks still assigned (AC5 'no partial write'). Fix: write TASKS FIRST, CATEGORIES SECOND. Orphans render Uncategorized by construction (AC2/AC6), so a tasks-write-then-categories-write failure leaves the SAFE intermediate (tasks moved, category still listed — a later read sanitizes/moves nothing harmful); the current order maximizes harm. Combined with fixes 1+2 the sequence is: fresh-read tasks → apply move → write tasks → fresh-read categories → remove target → write categories. A categories-write failure after the tasks write leaves tasks already moved (safe); propagate the error, no emit, and the returned snapshot contract only applies on full success.

REGRESSION TESTS (src/categories.spec.ts ONLY — test names UNIQUE in-file, KNOB-004a):
- "removeCategory preserves a task another tab commits during the categories write" — inject the cross-tab task commit INSIDE the first setItem (categories key) via a realSet-captured spy (copy the reviewer's probe shape: mock setItem, call realSet, then on the categories key inject a task into the tasks key). Assert the injected task SURVIVES in loadTasks() and in the returned committed snapshot; if it pointed at the removed category it must be moved (categoryId absent).
- "removeCategory preserves a category another tab commits during the tasks read" — inject a cross-tab category add during the tasks getItem (after freshCats was read). Assert the new category survives in loadCategories() and the returned snapshot.
- "removeCategory tasks-write failure leaves no partial write" — mock setItem to throw on the TASKS key (first write now). Assert: throw propagates, categories UNCHANGED (still contains the target), tasks unchanged, subscriber calls 0.
- "removeCategory categories-write failure after tasks write leaves the safe intermediate" — mock setItem to throw on the CATEGORIES key (second write). Assert: throw propagates, no emit; tasks are moved (safe by construction) and the category row still exists — document this as the safe intermediate in a comment; a subsequent loadCategories still lists it and rendering falls back correctly.
- KEEP the existing getItem-phase concurrency test (it covers the earlier window) — extend, don't replace.

MUTATION-VERIFY each fix both directions in-session (KNOB-002b/003): revert the post-write re-read (fix 1) → new test 1 RED → restore byte-identical (sha256) → GREEN; revert the fresh-categories re-read (fix 2) → test 2 RED → restore → GREEN; swap the write order back to categories-first (fix 3) → test 3 RED (categories gone on tasks-write failure) → restore → GREEN. Report each pair.

CONSTRAINTS:
- src/store.ts (removeCategory only) + src/categories.spec.ts. Do NOT touch App.tsx, index.css, store.spec.ts, App.test.tsx, Categories.test.tsx.
- RCV-CAT1-004 (MINOR, announcement name from stale state) is DEFERRED — do not fix it this round (carry-forward; same class as 001/002 deferrals). RCV-CAT1-005 (NIT) rejected — no change.
- Keep the diff minimal: removeCategory is ~18 lines now; the fix should stay under ~40 changed product lines. Measure with git add -A && git diff --cached --numstat bd5642e (product+visual only).
- Full suite green (198 + your new tests), build + tsc + lint green.
- ONE commit: "CAT-1 [004-contracts-v2]: removeCategory write-boundary merge + safe write order (review BLOCKER/MAJORs)". Do NOT push.
- First edit within 10 tool calls. Read only src/store.ts and src/categories.spec.ts.
