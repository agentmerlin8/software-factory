# DECOMPOSITION — Feature: task categories (CAT-1, repeatable factory test story)

**Dependency order:** CAT-1

Single story, no dependencies. Base SHA bd5642e (factory-todo-demo main tip,
2026-12-21; full path resolved at dispatch). Baseline suite: 141 tests green
(verified by full `npx vitest run` at freeze). Expected diff: store.ts and
App.tsx extensions plus ≤60 new CSS lines and two NEW test files — product+
visual churn targeted ≤150 lines, hard cap 400 (OC-17); test churn counted
separately.

## Shared Seam Contracts

Only one seam exists: the persistence + grouping contract in `src/store.ts`,
the ONLY module touching localStorage. CAT-1 owns it end to end.

- Category store: NEW key `todo-demo:categories`, rows `{ id, name }`,
  validated at the boundary with the same discipline as `isTask` (every
  field checked, dedupe by id, tolerant render reads / strict mutation
  reads). "Uncategorized" is NOT a stored row — it is the fixed fallback
  group and can never be removed or renamed.
- Task shape: `categoryId` is OPTIONAL and ABSENT on legacy/unassigned
  tasks (never materialized as null on tasks that lack it). `isTask` is
  unchanged; existing store tests deep-equal legacy 4-field objects and
  MUST stay green without edits.
- Mutation contract (carried from TOD-3/TOD-4, binding on every new path):
  strict read propagates storage ACCESS errors; re-read + merge by id at
  the write boundary; render from the COMMITTED snapshot, never a
  post-write readback. `removeCategory` is a two-store write (categories +
  tasks) whose intermediate state is safe by construction: orphaned
  assignments always render as Uncategorized.
- Grouping is a PURE function `groupTasks(tasks, categories, filter)`:
  user categories alphabetical (localeCompare), Uncategorized last,
  newest-first within groups, empty groups hidden, header counts reflect
  the FILTERED set (TOD-5 filtered-count contract).
- Announcement contract: every successful mutation announced in the polite
  live region with text that differs per operation AND per repetition;
  failures use the shared assertive alert; every alert-gating flag cleared
  on every success path (stale-alert-flag gate).
- Accessibility-name contract (backward compatibility, load-bearing):
  existing component tests query `getByRole("button", { name: /^add$/i })`
  and `getByRole("textbox", { name: /new task/i })` exactly. The add-task
  button keeps the accessible name "Add"; the category-add button is named
  distinctly (e.g. "Add category"); every new input/select carries a
  unique accessible name. New focusable controls get a themed opaque
  :focus-visible ring; all text AA 4.5:1 both themes (deterministic gate).
- Test placement: pre-existing test files are byte-identical (untouched-
  tests gate). New tests live in CREATE files `src/categories.spec.ts`
  (store + pure grouping) and `src/Categories.test.tsx` (component).

## Resolved vs. Escalated Decisions

| Question | Disposition | Decision / Evidence | Impact If Wrong |
| --- | --- | --- | --- |
| What happens to tasks when their category is removed? | RESOLVED | Owner requirement + wireframe RemoveCat: tasks move to Uncategorized in the same committed write; never deleted. Verified clickable in Storybook (Errands removal moved its task, counts 2→3). | Data loss — the exact BLOCKER class the control arm shipped in SKEL-1. |
| Do header counts show totals or the filtered set? | RESOLVED | Filtered set, consistent with TOD-5's filtered-count contract; wireframe Filtered shows 4 shown / 5 total with the completed task uncounted. Owner approved wireframes 2026-12-21. | Counts contradict the visible list; TOD-5 contract regression. |
| Group ordering? | RESOLVED | User categories alphabetical (localeCompare), fixed Uncategorized last, empty groups hidden; wireframe Grouped. | Unstable ordering makes repeat-run diffs noisy and tests flaky. |
| Where is a category chosen? | RESOLVED | At add time (select beside the task input, default Uncategorized) AND per-task select for reassignment; wireframes AddWithCat + Reassign. | Missing reassignment path strands tasks in wrong groups. |
| Can existing test files be edited? | RESOLVED | No — untouched-tests gate blocks it; 141-test baseline is load-bearing. New tests in two CREATE files; backward-compat constraints (accessible names, absent categoryId, unchanged isTask) written into the story spec. | Gate refusal mid-run, or a coder edits tests to make them pass — the self-certifying defect class. |
| Does the story need a charter in the product repo? | RESOLVED | No charter at base bd5642e; gates run with default npm build / vitest commands (verified green at freeze). Adding CHARTER.md to the demo repo is out of manifest and would be unrequested scope. | Unrequested governance file in product PR; self-modification gate noise. |
| Which provider pool runs the iterations? | RESOLVED | Alibaba token-plan only (owner budget directive 2026-12-21); PR #28 policy must be present in the factory checkout — precondition 0 in REPEAT-RUN.md, verified by resolve_route probe. | Banned Copilot spend, or a dispatch refused at seal time. |
| ESC-1: category name length cap? | RESOLVED | Planning default: trim + reject empty/whitespace and case-insensitive duplicates; no arbitrary length cap in v1 of the story (localStorage quota failure path already covered by AC5). Revisit only if a run surfaces abuse. | An invented cap becomes an unrequested AC; quota path already guards the real boundary. |