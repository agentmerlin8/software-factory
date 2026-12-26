# The Visual Refinement Board

**Status:** discussion draft, 2026-11-30. Brainstorm only — not ratified, no
owner calls, no code. Builds on SKEL-2 intake (Storybook-first, one
approval) and the Hermes kanban dashboard. Restores the screenshot artifact
that OC-13 cut, and pulls the P4 board integration forward for the
refinement phase.

## 1. The idea

Before any implementation starts, the user sees what will be built: a live
Storybook mock plus before/after screenshots, on a kanban card, with a hard
approval gate.

- The **board** is the refinement workspace.
- **Hermes** is the conversation.
- The **factory** is the engine.
- The **approved mock** is the contract.

## 2. What already exists

- **Factory intake (SKEL-2):** bounded questions, a PRD, a Vite+React+
  Storybook wireframe workspace, one approval. Storybook-first is already
  the rule (OC-6).
- **Hermes kanban:** boards, cards, dependencies, comments, file
  attachments, review states (`request-review`, `request-changes`,
  `reopen-review`), a dashboard at `hermes dashboard` (port 9119), and a
  plugin API (`/api/plugins/kanban/`).
- **Dashboard plugins:** a directory with `manifest.json` + a JS bundle +
  an optional FastAPI `plugin_api.py`. Can add a tab, augment a built-in
  page via slots, and mount backend routes. No fork, no rebuild.

So this is not a new pipeline. It is the existing intake made persistent
and visual, plus the board integration that SKEL-2 deferred to P4.

## 3. The board

The canonical stage/condition model lives in
`flow-and-nomenclature-2026-12-01.md`. Columns:

**Ideas → Refining → Decomposing → Building → Testing → PR → Done.**

The visual-review and UI-review gates sit inside Refining and PR
respectively; "ready to build" is a condition on the card, not a column.

Card anatomy:

- title + one-line job
- thumbnail of the current state
- badge: visual spec vN / awaiting you / approved
- estimate + story count
- the link to the live Storybook

## 4. The card drawer

```
┌──────────────────────────────────────────────────────────────┐
│ Categories for todos            Visual spec v2 · awaiting you│
├───────────────────┬──────────────────────────┬───────────────┤
│ BRIEF             │ PREVIEW                  │ EVIDENCE      │
│ Asked for...      │ [live Storybook iframe]  │ Before/After  │
│ Trying to do...   │ Stories: List · Add ·    │ screenshots   │
│ Shape...          │ Filter · Settings · Empty│ Comments (3)  │
│ Done when...      │                          │ v1 → v2 diff  │
│ Not included...   │                          │               │
├───────────────────┴──────────────────────────┴───────────────┤
│ [Request changes]                        [Approve visual spec]│
└──────────────────────────────────────────────────────────────┘
```

- **Brief** — asked for / trying to do / shape / done when / not included.
- **Preview** — the live Storybook, story by story. Not a static image.
- **Evidence** — the current screenshot, the proposed screenshots, the
  state matrix, the comments, the version diff.
- **Approve** — records the version hash, the stories viewed, the viewer,
  and the time; moves the card to Ready to build.

## 5. The artifact set

- **Current screenshot** — the app as it is now (captured by Hermes at the
  moment of the request).
- **Proposed mock** — live Storybook + one screenshot per story.
- **State matrix** — default, empty, loading, error, long content, narrow
  viewport.
- **Annotated feedback** — comments pinned to a story, with a screenshot
  crop.
- **Approved version** — the frozen visual contract (build hash +
  screenshot set + story list).
- **Built screenshots** — the implementation, captured per approved state.
- **Visual diff** — approved vs. built, side by side.
- **Receipt** — the approved mock, the shipped screenshot, the diff result.

## 6. The gate

- No UI implementation starts until the visual spec is approved. The
  factory's dispatch refuses a UI-affecting story without a
  `visual_spec_approved` event.
- Approval is **versioned**: Storybook build hash + screenshot set + story
  list. Any change after approval invalidates it.
- The approved mock is the acceptance reference for the UI review gate:
  the built app must match it, state by state.
- Non-UI stories (backend/API) skip the visual gate; their contract is the
  PRD and the test plan.
- The gate is policy, not a checkbox: the card cannot reach Ready to build
  without the event.

## 7. Two fidelities

- **Sketch** — cheap, early, low-fi. For shape decisions: "is this the
  right idea?" Generic wireframe components are fine.
- **Hi-fi Storybook** — the final visual spec. Uses the app's real
  components and design system where possible, with mock data. This is
  what gets approved and what the build is compared against.

The sketch is for thinking; the hi-fi is for committing.

## 8. Real-life example — categories

Stories generated for the to-do app:

- `TodoList/Default` — current list, no categories.
- `TodoList/WithCategories` — category chips on rows.
- `TodoList/FilterOpen` — filter by category.
- `TodoForm/AddWithCategory` — category select in the add form.
- `Settings/Categories` — manage the category list.
- `TodoList/EmptyCategory` — empty state.
- `TodoList/LongLabels` — narrow viewport, long category names.

The user clicks through, comments "chip on the left, filter as a dropdown,
not chips." The agent revises; v2 is published; the card shows v1/v2 and the
resolved comments. The user approves v2. The card moves to Ready to build.
The factory builds. The UI review captures the built screenshots per state
and shows the diff against v2. The user approves the build. The receipt
contains v2, the shipped screenshot, and the diff.

## 9. The addon

A **Hermes dashboard plugin** (not a fork of the kanban plugin):

- `manifest.json` — a **Factory** tab, icon, entry, API.
- `dist/index.js` — the board, the card drawer, the Storybook iframe, the
  screenshot viewer, the version diff, approve / request changes.
- `plugin_api.py` — routes under `/api/plugins/factory/`:
  - `GET /briefs`, `POST /briefs`
  - `GET /briefs/{id}` (brief + artifacts + run state)
  - `POST /briefs/{id}/visual-spec` (publish a Storybook build + screenshots)
  - `POST /briefs/{id}/approve` (version hash + viewed stories)
  - `POST /briefs/{id}/request-changes`
  - `GET /briefs/{id}/artifacts/{name}`
  - `GET /runs/{id}` (factory status)
  - `POST /runs/{id}/dispatch` (refuses without visual approval)

It reads and writes the same kanban board through the kanban API/DB for
cards, comments, attachments, and review states. The factory ledger remains
the truth; the card is a render with a foreign key to the run.

Hermes tools wrap the same actions so the chat can create a brief, show the
preview, take feedback, and record approval without the user opening the
dashboard.

Storybook is served locally; the drawer embeds it in an iframe, or opens it
in a tab if CSP blocks framing. A proxy route in `plugin_api.py` is the
fallback.

## 10. Division of labor

- **Hermes** — conversation, brief, questions, preview link, feedback,
  approval, status.
- **Board** — the visual workspace: Storybook, screenshots, comments,
  versions, the approval record.
- **Factory ledger** — truth, gates, dispatch, evidence.
- **GitHub** — code, PRs, CI, merges.
- **GitHub Projects** — shared/team record; optional for the solo flow.

## 11. What changes vs. the current plan

- The screenshot artifact returns (OC-13 cut reversed for refinement).
- Board integration moves earlier (P4) for the refinement phase.
- GitHub Projects stops being the only board; the Hermes kanban board is
  the local visual cockpit.
- Intake approval becomes a versioned visual gate with a build-time
  screenshot comparison.

## 12. Open questions

- Does the local board replace GitHub Projects for the solo operator, or
  mirror it?
- Storybook hosting: local only, or a served preview URL for remote review?
- How much fidelity is worth it? Real components cost more than wireframes.
- Approval granularity: per feature or per story? (Feature, with the story
  matrix as evidence.)
- Who approves: the user, the builder, or both?
- How do non-web apps work? (React Native Storybook or screenshots later.)
- What happens when the built UI diverges? Request changes, not auto-fix;
  the diff is the evidence.
- How much of the Storybook generation is deterministic template vs. agent
  composition? (Template + agent; the gate is human.)

## 13. Non-goals

- No code now.
- No new pipeline; this is the intake/refinement surface.
- No replacement of the factory ledger or GitHub.