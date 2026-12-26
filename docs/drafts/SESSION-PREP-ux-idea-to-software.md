# Session prep — UX: idea → software (owner-directed, 2026-12-24)

Randy wants to work on the user experience from idea to software. This is
the intake→delivery felt layer, NOT another pipeline iteration. CAT-1 series
is CLOSED (004 merged 75a2df1); the factory engine is proven. The open
product question is the human surface.

## Existing material (all unratified drafts, docs/drafts/)

- hermes-interface-2026-11-30.md — Hermes as primary interface; the
  categories reference scenario (Look → one question → brief card → status
  line → merge link → receipt → next service). Interaction grammar: brief
  card, decision card, status line, receipt, "show me" evidence hop.
- human-experience-2026-11-30.md — four moments: Anticipation (intake:
  react-don't-answer, guess list), Suspense (one truthful line, interruption
  contract), Judgment (card grammar, silence-is-an-answer defaults,
  reversibility), Pride (feature receipt, authorship). Cross-cutting:
  inbox-is-home, interruption precision metric, human.jsonl beside ledger.
- flow-and-nomenclature-2026-12-01.md — feature-is-the-card; idea column;
  Refining/Decomposing/Building/Testing/PR stages; two boards one spine.
- visual-refinement-board-2026-11-30.md — Storybook mock + before/after +
  comments + visual approval gate surface.
- copilot-loop-2026-11-30.md — ABANDONED (embedded copilot); capture/brief/
  receipt thinking carries forward.

## What 001–004 just taught us (fresh data for the UX work)

- The merge gate is the ONLY human touchpoint that fired in 4 iterations —
  and it went unanswered twice (002, 003: owner AFK, protocol-closed).
  human_min finally measured in 004: 20.25 min, owner present. The
  interruption contract / silence-is-an-answer design is directly motivated.
- The orchestrator (Merlin) narrated everything; the drafts' "current gap:
  works only with a narrator" is exactly what we lived. Brief cards /
  receipts would replace ad-hoc narration.
- Escalations that DID need the owner: pr_size exceptions (002, 004),
  merge/close decisions, meta-lane PR merges (#33–36). All decision-card
  shaped. None had a stated default-if-ignored except merge (protocol close).
- The demo now HAS categories (75a2df1) — the reference scenario's subject
  app is real and factory-built. A live walkthrough is possible.

## Candidate session shapes (offer, don't presume)

1. Walk the reference scenario LIVE on the demo (idea → intake → brief →
   dispatch → gate → receipt) with Randy as the user, no narrator shortcuts;
   log every friction moment into human.jsonl-style notes. Dogfood the UX.
2. Ratify the interaction grammar (brief/decision/status/receipt cards) as
   a spec; decide inbox-vs-chat primacy; pick the first buildable slice.
3. Design the interruption contract + defaults per decision class (the
   002/003 AFK closes are the motivating data).
4. Feature receipt as first-class artifact — render one for CAT-1 004 from
   the ledger/scorecard that already exists (cheap, concrete, showable).

## Constraints

- Owner-directed only (north star). Drafts are brainstorm; ratification is
  Randy's call. No v1 scope change without him.
- Factory skill: fresh chats per run; this is a meta/design session, not a
  product run — but if it becomes a build, route through the factory.
- Telegram is the current surface; cards must work as chat messages first.
