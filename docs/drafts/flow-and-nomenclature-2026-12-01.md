# Flow & Nomenclature — the Factory Board

**Status:** discussion draft, 2026-12-01. Brainstorm only — not ratified, no
owner calls, no code. Refines the stage/column model for
`visual-refinement-board-2026-11-30.md`.

## 1. The core naming move

**The feature is the card, not a stage.**

- An **idea** is an uncommitted feature — the first column.
- A **feature** is the unit of product commitment; it moves through the
  board.
- A **story** is a child card created at decomposition.

The stages are verbs: Refining, Decomposing, Building, Testing, PR.

This resolves the awkward "idea → feature → refinement" sequence: the
feature card exists from the moment an idea is promoted; refinement is the
stage that matures it.

## 2. Two boards, one spine

- **Feature board** — the product view; one card per feature; the human's
  board.
- **Story board** — the delivery view; child cards, filtered by feature;
  the builder's board.

Same cards, two levels. The feature card aggregates: "3/5 stories."

## 3. The flow

```
IDEAS → REFINING → DECOMPOSING → BUILDING → TESTING → PR → DONE
          FGR          DGR                    MGR      AGR
```

- **FGR** — feature gate: brief + visual spec approved.
- **DGR** — decomposition gate: story map approved.
- **MGR** — merge gate: story PRs (auto per OC-9, or human for flagged
  stories).
- **AGR** — acceptance gate: built screenshots vs. the approved mock.

## 4. The feature board columns

### 4.1 Ideas

- **Purpose:** capture the raw wish in the human's words, before committing.
- **Card state:** one-line idea, the context that produced it.
- **Exit:** the human promotes it to Refining (or parks it).
- **Artifact:** the idea note (the sentence + the capture).

### 4.2 Refining

- **Purpose:** turn the idea into an approved feature.
- **Card state:** feature brief + visual spec (Storybook, screenshots,
  state matrix).
- **Exit:** FGR approved — the brief and the mock.
- **Artifact:** feature brief; visual spec; before/after screenshots.

### 4.3 Decomposing

- **Purpose:** slice the feature into independently buildable stories.
- **Card state:** story map with dependencies, order, acceptance.
- **Exit:** DGR approved.
- **Artifact:** `DECOMPOSITION.md`; child story cards.

### 4.4 Building

- **Purpose:** develop each story.
- **Card state:** story plans and code; aggregate progress.
- **Exit:** all stories pass self-test.
- **Artifact:** story plan (test plan + implementation plan); code.

### 4.5 Testing

- **Purpose:** independent verification.
- **Card state:** test evidence, acceptance checks, visual diff.
- **Exit:** test gate green.
- **Artifact:** test evidence bundle.

### 4.6 PR

- **Purpose:** merge the story PRs; accept the feature.
- **Card state:** PR links, review verdicts, merge status; the feature's
  built screenshots.
- **Exit:** all story PRs merged + AGR approved.
- **Artifact:** PRs; review verdicts; built screenshots vs. approved mock.

### 4.7 Done

- **Purpose:** shipped and recorded.
- **Card state:** live URL, receipt, cost, approvals.
- **Artifact:** feature receipt.

## 5. The story board columns

**Ready → Building → Testing → PR → Done**

- **Ready** — queued, dependencies met; waiting for a worker.
- **Building** — plan, code, self-test.
- **Testing** — test gate.
- **PR** — open PR, review, merge.
- **Done** — merged.

The story board has no Refining/Decomposing; those are feature-level.

## 6. Conditions are not columns

These are badges/filters, orthogonal to the stage:

- **ready** — queued, dependencies met.
- **blocked** — cannot proceed; a dependency or external event.
- **waiting-on-you** — a human decision is required (a gate).
- **changes-requested** — a review verdict; returns to the previous stage.
- **failed** — a gate failed.
- **parked** — deliberately deferred.

Why this matters: a blocked card is still in Refining or Building. Making
"Blocked" a column hides where the work actually is. The current GitHub
Projects Stage field conflates stage and condition; the factory board
should not.

## 7. The gates and who approves

| Gate | Moment | Who | Exit |
|---|---|---|---|
| **FGR** | Feature brief + visual spec | The user | Refining → Decomposing |
| **DGR** | Story map | The user or builder; auto for tiny features if policy | Decomposing → Building |
| **MGR** | Story PR | Auto per OC-9; human for flagged stories | PR stays/merges |
| **AGR** | Built screenshots vs. approved mock | The user | PR → Done |

The human makes two or three decisions per feature, not per story.

## 8. The loops

The board must show returns, with a reason:

- Refining → Ideas (park it).
- Decomposing → Refining (missing product decision; contract defect).
- Building → Decomposing (story too big; wrong slice).
- Testing → Building (test failure).
- PR → Building (review changes).
- PR → Decomposing or Refining (contract defect: the story or the spec was
  wrong, not the code).

Every return records a `reason` and leaves a visible trail on the card.

## 9. Nomenclature

| Term | Definition | Not to be confused with |
|---|---|---|
| **Idea** | A raw wish in the human's words; uncommitted | A feature |
| **Feature** | The unit of product commitment; the board card | A story |
| **Feature brief** | The shaped feature: job, scope, visual spec, acceptance | The PRD (the umbrella document) |
| **Visual spec** | Hi-fi Storybook + screenshots + state matrix; the approved contract | A wireframe (cheap sketch) |
| **Story** | A vertical slice, independently buildable/testable/mergeable | A task |
| **Story map** | The decomposition: stories, dependencies, order | A story plan |
| **Story plan** | The per-story test plan + implementation plan | The story map |
| **Test evidence** | The verification bundle | The test plan |
| **PR** | The merge artifact for one story | The feature |
| **Receipt** | The feature-level summary after shipping | A PR |

## 10. Board views

- **Features** (default) — the product view.
- **Stories** — the delivery view, filtered by feature.
- **Waiting on you** — the inbox (condition filter).
- **Mine** — assigned to the human.
- **Parked** — deferred.

The first two are boards; the rest are filters/views.

## 11. Worked example — categories

1. **Ideas:** "I want categories on my todos." Promoted.
2. **Refining:** feature brief + visual spec with seven stories
   (`Default`, `WithCategories`, `FilterOpen`, `AddWithCategory`,
   `Settings/Categories`, `EmptyCategory`, `LongLabels`). FGR approved.
3. **Decomposing:** three stories — category data + API; list/filter UI;
   add/edit + settings. DGR approved.
4. **Building:** three story plans, code, self-tests.
5. **Testing:** test evidence, visual diff per state.
6. **PR:** three PRs; two auto-merge, one human (the settings migration).
7. **Done:** AGR passes (built screenshots vs. v2); receipt.

## 12. Under the hood

The Hermes kanban's native statuses are a subset: `triage`, `todo`,
`ready`, `claimed`, `review`, `done`, `blocked`. The addon renders the human
stage model on top: native status drives dispatch; a `stage` field drives
the columns; the factory ledger remains the truth.

## 13. Open questions

- Is acceptance a separate column, or a condition on PR? (Currently a
  condition on PR → Done.)
- Is DGR always human, or auto for a one-story feature?
- Does the story board need Ready as a column, or a condition?
- Where do bugs go? (Fast lane: Refining with a repro, then Building; no
  decomposition if one story.)
- Where do experiments go? (Lighter flow, separate board or work type.)
- What is the WIP limit per column?
- How is cost/tokens surfaced on the card?
- Do we need a "Parked" column, or a condition?

## 14. Non-goals

- No code.
- No change to the factory's internal stages; this is the human-facing
  board.