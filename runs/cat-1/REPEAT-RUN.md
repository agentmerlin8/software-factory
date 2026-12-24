# CAT-1 repeat-run protocol

The canonical test story for factory workflow debugging. Every iteration
re-runs the SAME spec from the SAME base so runs are comparable.

## Fixed inputs (do not drift between iterations)

| Input | Value |
|---|---|
| Source-of-truth issue | `agentmerlin8/factory-todo-demo#7` (CAT-1) — the factory ALWAYS works off a GitHub issue; no dispatch without an issue number |
| Board | https://github.com/orgs/agentmerlin8/projects/6 (org project #6, "Factory Todo Demo — Pipeline"; Status/Stage/Work Type axes) |
| Product repo | `agentmerlin8/factory-todo-demo` (public) |
| Base SHA | `75a2df1` (demo main tip after 004 MERGED, 2026-12-24; was `bd5642e` for 001–003) — future iterations re-pin here; the categories feature is now IN the demo, so the next canonical story must be a NEW feature (CAT-1 as written is already implemented at base) |
| Story spec | `runs/cat-1/stories/CAT-1.md` (spec-gate PASS at freeze) |
| Decomposition | `runs/cat-1/stories/DECOMPOSITION.md` (check-decomp PASS, 0 escalations) |
| Wireframes | `templates/wireframes` → Storybook "To-Do Categories (CAT-1)" |
| Routing | `workspace.json` (Alibaba-only pool; copilot banned) |
| Holdout suite | `runs/cat-1/holdout/cat1.holdout.spec.tsx` — 14 frozen probes, NEVER in dispatch inputs; validated both directions (14/14 green on a conforming reference, HLD-CONC red on a stale-snapshot mutation) |
| Runner | `scripts/cat1-run.py` (phases, attention timer, board stamps, scorecard) |
| Baseline suite | 141 tests green at base |

If the spec or wireframes change, that is a NEW frozen version — record the
change and why in this file's history below; never silently edit mid-comparison.

## Iteration procedure

**Runner (preferred):** `python3 scripts/cat1-run.py --iteration NNN-<knob> --phase all`
executes the mechanical loop below (preflight → setup → coder → gate →
review → PR → holdout → closeout), resumable per phase via `state.json`.
Human gates stay human:
- attention timing: `--attention-start "<label>"` / `--attention-stop`
  around owner touchpoints → writes `human_min` into the ledger (the axis
  SKEL-1 missed; always record it)
- merge decision: `--approve-merge` (owner merged) or `--close-unmerged`
  (debug iterations: evidence captured, PR closed, demo main stays at base)
Holdout grading copies the frozen probes into the worktree ONLY at grading
time, runs them, removes them — they never enter a dispatch package.
Escaped defects are logged as `defect_found` (caught_by=holdout) and the
scorecard renders tokens/rounds/wall/human-min/holdout per iteration.

Manual procedure (what the runner automates):

0a. ISSUE GATE — every iteration works off issue
   `agentmerlin8/factory-todo-demo#7`. Read the issue body before dispatch;
   if the frozen spec and the issue disagree, STOP and reconcile (the issue
   is the source of truth; spec changes go through the issue first). Stamp
   Stage on project #6 at each transition (Planning → Coding → Reviewing →
   Testing → Merging → Done; Blocked on escalation) — the ledger is machine
   truth, the board is the render. Iteration PRs reference `#7` but do NOT
   auto-close it (the story is re-runnable; close only when retired).
0. PRECONDITION — the factory checkout must carry the provider-budget-ban
   policy (PR #28, branch `provider-budget-ban`): `workspace.json` with
   `banned_providers: ["copilot"]` + Alibaba-only routing, and the
   `factory/policy.py` enforcement. `origin/main` still routes every role
   to copilot with `copilot_review: required` — dispatching from main
   would spend banned budget. Verify before the first dispatch:
   `python -c "from factory.policy import load_policy; from pathlib import Path;
   p = load_policy(Path('workspace.json'), must_exist=True);
   print(p.resolve_route('coder'))"` → must print
   `custom:alibaba-token-plan deepseek-v4.1-flash`.
1. Fresh worktree off the pinned base (never reuse a dirty one):
   `git -C <product-clone> worktree add ~/.hermes/cache/scratch/wt-cat1-<iter> bd5642e -b cat-1-<iter>`
2. Fresh ledger per iteration: `runs/cat-1/iterations/<iter>/ledger.jsonl`
   (keeps the hash chain per-run; the shared `runs/cat-1/ledger.jsonl` is the
   freeze/design record only).
3. Dispatch through the native loop: `python -m factory dispatch --role coder
   --story CAT-1 --story-file runs/cat-1/stories/CAT-1.md --repo
   agentmerlin8/factory-todo-demo --sha bd5642e --workdir <worktree>
   --manifest src/store.ts,src/store.spec.ts,src/App.tsx,src/App.test.tsx,src/index.css
   --ledger runs/cat-1/iterations/<iter>/ledger.jsonl
   --dispatch-dir runs/cat-1/iterations/<iter>/dispatch ...`
   (planner/reviewer roles per workspace routing; seal packages, don't hand-write prompts).
4. Gates + cross-family review per the standing pipeline; human merge gate
   stays human. For pure workflow-debug iterations the PR may be CLOSED
   unmerged after evidence capture — the demo repo's main stays at the base.
5. Closeout: harvest usage, render metrics, log friction in
   `iterations/<iter>/FRICTION.md`. Compare against prior iterations:
   rounds/PR, escaped defects, tokens by role, wall time, human minutes.

## What we tune between iterations

Routing (cheapest-sufficient models), dispatch package contents (seam recon,
contracts blocks), gate coverage, review lens prompts — ONE change class per
iteration where possible, so the metric delta is attributable.

## History

- 2026-12-21: CAT-1 frozen. Spec gate PASS (6 ACs, failure-mode AC present,
  manifest + named tests). Wireframes contrast audit: 0 findings, both themes.
  Owner requirements captured: on-the-fly add/remove, optional single
  category, fixed Uncategorized, grouped list with header counts.
  Owner-approved assumptions (wireframes encode them): alphabetical user
  categories + Uncategorized last; counts reflect the active filter;
  removing a category moves tasks to Uncategorized (never deletes);
  category chosen at add time + per-task select; manage panel affordance.
- 2026-12-21 (pre-run refinement pass): baseline suite re-verified at base
  (141/141 green). Spec hardened with the untouched-tests constraint: new
  tests in CREATE files only, accessible-name backward compat ("Add" stays
  unique), categoryId absent-not-null on legacy tasks. DECOMPOSITION.md
  added (check-decomp PASS). Precondition 0 added: PR #28 policy must be
  present before any dispatch (origin/main still routes to banned copilot).
  Wireframe overflow fix: .wf-input min-width:0 (Add button bled 12px past
  the card on AddWithCat/Full; re-measured 0px). node_modules + storybook
  lock gitignored.
- 2026-12-24 (004-contracts-v2 MERGED): owner approved demo PR #11 with the
  pr_size exception (413, +13 review-driven fix). Squash-merged as 75a2df1 —
  demo main ADVANCES from bd5642e for the first time. human_min 20.25 recorded
  (FIRST measured attention in CAT-1; owner present at the gate). Consequence:
  CAT-1's spec is now implemented at base; the next iteration needs a NEW
  canonical story (or a CAT-2 spec) pinned at 75a2df1. The 001–004 comparison
  series is complete and closed.
- 2026-12-23 (post-004-contracts-v2): HOLDOUT v3.1 — HLD-ADD found the
  add-select via aria-label attribute only; 004 names it with a <label for>
  association ("Category for new task") — equally valid WAI-ARIA naming.
  Third FRC-6-class instance: probes must query COMPUTED ACCESSIBLE NAMES
  (getByRole name), never one attribute shape. v3.1 uses
  queryByRole("combobox", {name}) with a label[for] fallback. Both-direction
  validated: 14/14 on the 004 tree (a1b3ac7); categoryId-ignoring mutant →
  HLD-ADD RED (evidence holdout-v31{,-red}.json in iterations/004-contracts-v2/).
  LESSON: the v3 sweep fixed text-shape assumptions but left NAMING-SHAPE
  assumptions (aria-label vs label[for]); a probe suite should resolve
  accessible names the way assistive tech does, not grep attributes.
- 2026-12-23 (post-003-contracts): HOLDOUT v3 — FRC-6 class sweep. HLD-CATADD
  false-failed on the 003 product: it read option.textContent, but the product
  renders option accessible names via label/aria-label attributes (empty text
  children — a deliberate choice keeping listitem textContent as the task title
  alone, which the spec's accessible-name contracts encourage). Diagnosed by
  execution (instrumented copy in iterations/003-contracts/evidence/hld-catadd-probe/);
  corrected re-grade 14/14, correction event on record. v3 sweeps ALL probes for
  DOM-text-shape assumptions: headerOf + HLD-GROUP headers + HLD-REASSIGN
  errands-header query now read aria-label first (textContent fallback);
  HLD-CATADD options read label ?? aria-label ?? textContent. Both-direction
  validation: 14/14 green on the 003 conforming tree (91eecc2), and RED on a
  stale-snapshot mutation (groupTasks ignoring the filter → HLD-FILTER fails,
  13/1) — evidence holdout/v3-validation-{green,red}.json. Iterations from 004
  grade against v3; 001–003 corrected re-grades remain equivalent.
- 2026-12-23 (post-003-contracts): FRC-8 gate pre-check — boundary_mutants now
  refuses duplicate claim test names UP FRONT (actionable message naming file,
  name, count) instead of dying mid-sweep with "could not isolate". Regressions:
  tests/test_boundary_mutants_dupnames.py (2 FAIL pre-fix, 3 PASS post-fix).
- 2026-12-21 (post-001-baseline): HOLDOUT v2 — HLD-GROUP selector now filters
  to LEAF sections (`!s.querySelector("section")`). v1 false-failed on the
  001-baseline product (FRC-6): its broad selector counted the outer
  `<section aria-label="Tasks">` wrapper as a fourth group (expected 4 to
  be 3). Diagnosed by execution (instrumented copy in
  iterations/001-baseline/evidence/hld-group-probe/); the spec mandates
  grouping, not a DOM nesting shape. v2 validated: 14/14 on the 001-baseline
  tree (b12dc58). v1's both-direction validation used a flat-section
  reference, which is why the wrapper case was missed — lesson recorded in
  FRICTION.md. Iterations from 002 grade against v2; 001-baseline's corrected
  re-grade (14/14) is equivalent, ledger correction event on record.