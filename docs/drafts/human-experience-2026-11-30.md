# The Human Experience of the Factory

**Status:** discussion draft, 2026-11-30. Brainstorm only — not ratified, no
owner calls, no change to v1 scope. Extends `vision.md` §3 (surfaces) and §4
(flow) with the felt layer. **2026-11-30 direction:** the primary surface is
the Hermes conversation (`hermes-interface-2026-11-30.md`); the inbox and
board are secondary.

## 1. The lens

The factory does not sell software; software is the output. It sells
**confidence with receipts**. The human experience is therefore trust
management: can I see it, can I steer it, will it tell me the truth, and is
the result mine?

## 2. Four moments

Every interaction with the factory lands in one of four moments. They need
different designs.

### 2.1 Anticipation — intake

The question: *does it get what I mean?*

- **React, don't answer.** Three wireframe variants and reference images
  beat any questionnaire. Taste is shown, not surveyed.
- **The guess list.** End intake with "here's what I assumed" — every
  inference, one tap to correct. The Resolved-vs-Escalated idea applied to
  the human's own words; trust is won or lost here first.
- **Current gap:** intake is a conversation with an operator (Merlin)
  narrating. The product UX has to work without the narrator.

### 2.2 Suspense — while it runs

The question: *is it working, or stuck?*

- **One truthful line, always.** Workstream, story N of M, elapsed,
  on-track, next human moment. A flight strip, not a spinner or a log.
- **The interruption contract.** The human declares interruptibility once;
  non-urgent decisions batch into a digest; only the agreed classes break
  through.
- **Current gap:** silence and log-flood are both failures. Today the human
  relies on the operator to narrate.

### 2.3 Judgment — the gates

The question: *is this right, and why am I the one deciding?*

- **One card grammar everywhere.** Question, why now, options with
  consequences, recommendation, evidence link, deadline, default.
- **Silence is an answer.** Every card states what happens if ignored —
  hold or proceed — by decision class. A queue that can hang forever feels
  like a nag; a queue with defaults feels like a staff.
- **Reversibility.** Every approval should be cheap to undo ("approve —
  undoable for 24h"; prepared revert PR). This changes the psychology of a
  merge gate completely.
- **Current gap:** `factory inbox` today creates an issue with a reason;
  the decision-card grammar is designed but not felt.

### 2.4 Pride — delivery

The question: *what did I get?*

- **The feature receipt.** What shipped, proof (tests, screenshots, live
  URL), assumptions made, deferred scope, cost, and approvals. The artifact
  a human shows a boss or client.
- **Authorship stamp.** The human is the director; the factory is the crew.
  Every artifact reads as yours.
- **Current gap:** "merged" is not a deliverable a human can show anyone.

## 3. Cross-cutting

- **Inbox is home, board is ambient.** For one person the home screen is
  "what needs me now", not "everything". The board is the team render. A
  stale render is a lie — if the human catches the board wrong once, they
  stop trusting all of it.
- **Interruption precision** is a first-class metric: pings that needed a
  human / pings total. Human-minutes measures cost; precision measures
  respect.
- **Measure the human.** A `human.jsonl` beside the machine ledger: each
  ask, time-to-answer, whether the answer was obvious, confusion moments,
  unnecessary pings. The experience becomes tunable with data, like the
  pipeline.
- **One voice.** The factory speaks like a senior engineer briefing a CTO:
  short, declarative, evidence-linked. "Built. Tests prove it. Two things I
  decided; one thing I need from you."

## 4. Implications if pursued (non-binding)

- The inbox becomes the primary surface; the board stays the team view.
- Every human touchpoint uses the same card grammar and the same default
  rule.
- The feature receipt is a first-class artifact, not a UI afterthought.
- `human.jsonl` starts with the first real pilot run.

## 5. Open questions

- Which moment is currently worst? The owner's own experience is the first
  data point.
- Does the interrupt contract belong to the workspace policy or the person?
  (Probably person, with workspace override.)
- Is the receipt for the builder, the client, or both?
- Does the board survive as a surface, or become a read-only mirror nobody
  opens?