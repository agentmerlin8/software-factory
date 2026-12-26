# Hermes as the Factory's Primary Interface

**Status:** discussion draft, 2026-11-30. Replaces the embedded-copilot
direction (see `copilot-loop-2026-11-30.md`, abandoned). Brainstorm only —
not ratified, no owner calls, no v1 change.

## 1. The frame

The user talks to Hermes; Hermes looks at the app, composes the brief, drives
the factory, and reports back.

- The **app** is the subject.
- The **factory** is the engine.
- The **CLI** is the spine.
- **GitHub** is the record.
- **Hermes** is the front door.

No SDK, no embedded widget, no second product. Hermes is the director's
interface, not the authority.

## 2. Why this fits

- Works with any app, factory-built or not. No instrumentation required.
- Uses the agent the user already trusts and already talks to.
- Keeps the CLI portable (OC-7): Hermes is the first-class client, not a
  dependency. Another agent, or a human with a shell, can do the same things.
- One interface for intake, status, gates, and receipts.
- The factory's state stays external; the chat is disposable. Sessions end,
  the ledger remains.

## 3. The human experience — categories, Hermes version

The reference scenario: the user is using the to-do app and wants categories.

**User:** I'm using the todo app and I really want categories on my todos.

**Hermes:** Let me look. — reads the browser tab — I see the list: Buy milk,
Call dentist, Ship the Q3 report. No categories yet. You want to group them.
One category per todo, or several?

**User:** One.

**Hermes:** Here's what I'd send. — brief card — Two stories, ~25 min,
~$0.40. Send it?

**User:** Send.

**Hermes:** Sent. Story 1 is planning. I'll ping you at the merge.

*Later.*

**Hermes:** Story 1 is ready: PR #42, 2 files, tests green. The merge click is
yours: <link>.

**User:** *clicks merge on GitHub*

**Hermes:** Merged. Story 2 is coding.

*Later.*

**Hermes:** Categories are live. — receipt: screenshot, 3/3 checks, $0.38 —
Your three existing todos are uncategorized. Want me to suggest categories?

**User:** Yes.

**Hermes:** Buy milk → Errands · Call dentist → Errands · Ship the Q3 report →
Work. Apply?

**User:** Apply.

**Hermes:** Done.

### What the beats are doing

- **Look.** Hermes reads the actual screen (desktop: computer_use/CDP; phone:
  a screenshot the user sends). The read-back is the proof of understanding.
- **One question.** The one-vs-several fork changes the data model, so it is
  worth asking. Everything else is a visible assumption.
- **The brief card.** The relay artifact: readable in 30 seconds, editable,
  one reply to send.
- **The status line.** One truthful line; quiet by default; the merge is the
  agreed interruption.
- **The merge link.** Hermes prepares; the human clicks. The trust anchor
  stays a human GitHub object.
- **The receipt.** What shipped, proof, cost, approvals — then the next
  service: migrating the existing todos.

## 4. The interaction grammar

- **Brief card** — Asked for / Trying to do / Shape / Where / Done when / Not
  included / Evidence / Estimate / [Send] [Edit] [Not now].
- **Decision card** — Question / Why now / Options with consequences /
  Recommendation / Evidence link / Deadline / Default.
- **Status line** — workstream · story N of M · elapsed · on-track · next
  human moment.
- **Receipt** — what shipped · proof · cost · approvals · next step.
- **"Show me"** — any claim can be expanded into evidence: the plan, the
  diff, the test log, the PR, the ledger entry. The chat summarizes; the
  artifact is one hop away.
- **Visual refinement board** — the dashboard surface where the live
  Storybook mock, before/after screenshots, comments, and the visual
  approval gate live. See `visual-refinement-board-2026-11-30.md`.

Natural language is the command surface. The CLI remains the audit trail,
not the user's interface.

## 5. The trust model

- The ledger is truth; the chat is a view. If they disagree, the ledger wins
  and Hermes says so.
- Hermes never merges as the human. It prepares the PR, checks the gates, and
  links; the human clicks in GitHub (or an approved identity mechanism).
- Every claim links to evidence. No "trust me" status.
- The confirmation points are the read-back, the brief, and the gate. The
  agent can be wrong; the human catches it before dispatch, not after.
- The agent has no new authority: same controller-writer model, same
  human-anchored approvals.

## 6. The context problem

What Hermes must know at any moment:

- the active workspace/project;
- the app under discussion;
- the current run and its stage;
- what is waiting on the human;
- the user's preferences and prior decisions.

How it learns: persistent memory + `factory status` / `factory inbox` + the
repo's docs + the conversation. Ask once, remember. "My todo app" resolves to
a workspace; if ambiguous, offer a short list.

The "where are we?" answer should always be one line: what's running, what's
waiting on you, what's next.

## 7. What changes from the copilot direction

**Gains**

- Any app is a valid subject; no SDK, no app model required at runtime.
- One interface for the whole loop, on desktop and phone.
- Hermes's memory carries the relationship across sessions.
- The product is simpler to build and to explain.

**Losses**

- No in-app presence or proactive observation.
- No automatic usage telemetry. "Did it solve your problem?" becomes the
  user's report plus optional analytics.
- The visual panel is gone; the chat has to carry the brief and the receipt.

**Net:** the product story shifts from "an app that grows itself" to "an agent
that builds software." For the current stage, that is the right
simplification.

## 8. Failure and recovery

- **Chat lost / Hermes down:** the factory keeps running. Any session can
  resume from the ledger and GitHub. Sessions are disposable; state is
  durable.
- **Hermes misheard:** the read-back and the brief catch it before dispatch.
- **Build blocked:** Hermes presents the decision card with evidence and
  options, not a raw log.
- **Human away:** the interrupt contract holds. Work waits at the gate; no
  silent auto-merge in mode 1.

## 9. Open questions

- Is Hermes the product, or the reference client for a portable CLI?
- Does a cockpit survive? If so, for portfolio/evidence work only?
- Onboarding: skill + CLI, or a packaged "factory" Hermes profile?
- What is the minimum phone/voice experience?
- Multi-user: one Hermes per person, one shared factory?
- How do we demo this to people who don't run Hermes?
- What is the "look" protocol across desktop, phone, and remote apps?
- How much does Hermes cache vs. read live from the ledger?

## 10. Non-goals

- No embedded copilot, no app SDK, no in-app widget.
- No new authority for the agent.
- No v1 scope change.