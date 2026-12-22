# CAT-1 — Categories for tasks (repeatable factory test story)

**Source of truth:** `agentmerlin8/factory-todo-demo#7`
(https://github.com/agentmerlin8/factory-todo-demo/issues/7) on board
https://github.com/orgs/agentmerlin8/projects/6. The factory always works
off a GitHub issue — this file is the frozen spec snapshot the issue
carries; spec changes go through the issue first, then re-freeze here.

## Purpose (read me, orchestrator)

This is the factory's CANONICAL TEST STORY: a fixed, well-refined slice we
re-run end-to-end while debugging and tuning the workflow. The product is
`agentmerlin8/factory-todo-demo` (the SKEL-1 to-do app). Each iteration runs
from the SAME pinned base SHA on a fresh clone/worktree, so runs are
comparable and the demo repo's main is never dirtied by experiments.

- Base SHA (pinned): `bd5642e` (factory-todo-demo main tip, 2026-12-21)
- Wireframes (approval surface): `templates/wireframes/src/Categories.tsx`,
  Storybook title "To-Do Categories (CAT-1)" — Grouped, AddWithCat, Manage,
  Reassign, RemoveCat, Filtered, Full.
- Repeat-run protocol: see `runs/cat-1/REPEAT-RUN.md`.

## Acceptance criteria
1. Categories can be created on the fly (trimmed name; empty/whitespace and
   case-insensitive duplicate names are rejected with accessible feedback)
   and removed; a fixed "Uncategorized" group always exists and can never be
   removed or renamed.
2. A task carries at most ONE optional category, chosen at add time (default
   Uncategorized) and changeable later via a per-task control; tasks with no
   category, or whose category no longer exists, render under Uncategorized.
3. The list renders grouped by category — user categories alphabetically,
   Uncategorized last — each group header showing a count of the tasks
   VISIBLE in that group under the active All/Active/Completed filter;
   newest-first within a group; empty groups are hidden.
4. Removing a category moves all of its tasks to Uncategorized in the same
   committed write — no task is deleted, and both affected group counts
   update immediately.
5. Categories, assignments, and the grouped view persist across reload;
   when storage fails (quota exceeded or blocked) the user sees an accessible
   error, the in-flight change is not applied, and no task data is lost.
6. Malformed stored category data (invalid JSON, wrong field types, duplicate
   ids/names, assignments pointing at missing categories) is sanitized at the
   storage boundary: bad entries dropped, orphaned assignments fall back to
   Uncategorized, and the render never crashes.

## Visual acceptance (any styled control)
- Text on every control meets WCAG AA 4.5:1 in BOTH themes and ALL states;
  compute it, do not eyeball (the deterministic contrast gate enforces this).
- New focusable controls (category select, manage controls) carry a themed
  opaque :focus-visible ring.

## Manifest (files you may touch)
- src/store.ts
- src/store.spec.ts
- src/App.tsx
- src/App.test.tsx
- src/index.css
- src/categories.spec.ts (CREATE)
- src/Categories.test.tsx (CREATE)

TEST PLACEMENT (binding — the untouched-tests gate enforces it):
- Pre-existing test files (`src/store.spec.ts`, `src/App.test.tsx`) are
  listed as permission but MUST NOT be edited: the 141-test baseline is
  load-bearing evidence and the gate blocks any modification. All new tests
  go in the two CREATE files above.
- Backward compatibility is therefore a HARD constraint, not a preference:
  existing tests query `getByRole("button", { name: /^add$/i })` and
  `getByRole("textbox", { name: /new task/i })` EXACTLY — the add-task
  button's accessible name must remain exactly "Add" (a second "Add"
  button for categories breaks every such query; name it e.g. "Add
  category"), and no additional unlabeled textbox may appear. Existing
  store tests assert `loadTasks()` deep-equals legacy 4-field task objects
  — do NOT add a `categoryId` key to tasks that lack one (keep the field
  absent, not null, on legacy/unassigned tasks; `isTask` unchanged).

CSS scope (OC-17): the grouped view and category controls genuinely need new
visual state. Budget ≤60 new CSS lines, reusing the existing palette
variables; no restyling of existing surfaces, no theme variants. Test churn
is counted separately from product churn.

## Design slice
- All persistence stays in `src/store.ts` — the ONLY module touching
  localStorage. Extend it; do not bypass it.
- Data model (expand-first, additive):
  - `Category { id: string; name: string }` persisted under a NEW key
    `todo-demo:categories` (same strict-read/tolerant-render discipline as
    tasks). Uncategorized is NOT a stored row — it is the fixed fallback.
  - `Task` gains an OPTIONAL `categoryId?: string | null`. Existing stored
    tasks without the field are valid (backward compatible; `isTask` keeps
    accepting them). An assignment whose id is absent from the category
    store renders as Uncategorized.
- Store seams to add (names are the contract; planner may refine signatures):
  `loadCategories`, `addCategory(name)`, `removeCategory(id)` (moves affected
  tasks to Uncategorized in the same committed write), `setTaskCategory(id,
  categoryId | null)`, and a pure `groupTasks(tasks, categories, filter)`
  helper returning ordered groups with visible counts.
- Grouping is a PURE function over tasks + categories + filter — unit-testable
  without React. Order: user categories `localeCompare` alphabetical,
  Uncategorized last; newest-first inside each group; hide empty groups.
- The existing All/Active/Completed filter stays; group counts reflect the
  FILTERED set (consistent with TOD-5's filtered-count contract).
- Category management UI: a compact "Manage categories" affordance (add
  input + per-category remove, Uncategorized shown as fixed) per the
  wireframes; per-task category select on each row; category select beside
  the add-task input.
- TDD: tests first, verify red, implement green.

## Contracts from TOD-1..5 (the review loop will check each)
- Any NEW mutation path (addCategory, removeCategory, setTaskCategory, and
  the extended addTask) uses the strict-read pattern: storage ACCESS errors
  propagate; re-read + merge by id at the write boundary; return/render the
  COMMITTED snapshot — no post-write readback.
- removeCategory is a TWO-STORE write (categories + tasks). It must be
  atomic from the reader's perspective: a concurrent tab must never observe
  a removed category with tasks still pointing at it as a crash or a lost
  task; orphaned assignments always render as Uncategorized (AC2/AC6 make
  the intermediate state safe by construction).
- Every successful mutation is announced in the polite live region with
  text that DIFFERS per operation and per repetition (include counts or a
  sequence). Failures use the shared assertive alert. Every flag gating the
  conditional alert (`rejected`, `storageFailed`, any new one) is cleared on
  EVERY success path — the stale-alert-flag gate enforces this.
- Focus management follows TOD-4's pattern: after removing a category or
  deleting a task, focus lands on a surviving control (input fallback when
  the lookup misses).
- Malformed-entry discipline follows `isTask`: validate every field of every
  stored category at the boundary; dedupe by id; tolerant render reads,
  strict mutation reads.

## Named tests (must exist and pass)
All new tests live in the CREATE files (`src/categories.spec.ts` for
store/pure-function tests, `src/Categories.test.tsx` for component tests);
pre-existing test files stay byte-identical.
- store: addCategory trims + rejects empty/whitespace and case-insensitive
  duplicates; removeCategory moves its tasks to Uncategorized in the
  committed snapshot; setTaskCategory round-trips; loadCategories sanitizes
  invalid JSON / wrong types / duplicate ids; isTask still accepts legacy
  tasks without categoryId; orphaned categoryId renders Uncategorized.
- pure grouping: alphabetical user categories + Uncategorized last; counts
  reflect the active filter; newest-first within groups; empty groups hidden.
- component: add-with-category lands in the right group; per-task reassign
  moves the task and updates both counts; manage panel add/remove works;
  Uncategorized has no remove control; grouped view survives reload.
- failure: storage throws on addCategory/removeCategory/setTaskCategory →
  accessible error, no partial write, draft/input retained; invalid stored
  category payload → fallback, no crash.
- concurrency: a cross-tab write between read and write of removeCategory
  is merged, not clobbered (the TOD-3 write-boundary contract, extended to
  the two-store write).

## Out of scope
- Renaming categories, category colors/icons, drag-and-drop, multi-category
  tasks, per-category filters, undo. (Candidates for later test stories.)

## Definition of done
- `npm run build` green; `npx vitest run` green (FULL suite, baseline 141
  tests + this story's new tests); `npx tsc -b` clean.
- One commit on branch `cat-1` in the iteration worktree. Do NOT merge; the
  human merges (or the iteration is discarded — see REPEAT-RUN.md).