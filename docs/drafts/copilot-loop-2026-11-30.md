# The Embedded Copilot & the Closed Loop

**Status:** **ABANDONED 2026-11-30** — the embedded-copilot direction was set
aside in favor of Hermes as the primary interface
(`hermes-interface-2026-11-30.md`). Kept as an explored alternative: the
capture, brief, and receipt thinking carries forward. Not ratified, no v1
change.

## 1. The shift: pipeline → loop

Today: describe → build → deploy.

Proposed: deploy → observe → propose → build → deploy.

The running app becomes the factory's sensor. Intake starts from lived
friction instead of a blank page. "Done" becomes usage-verified instead of
merely merged.

What does not change: the pipeline, the ledger, the gates, controller-writer
security, and OC-11 (the engineer keeps the architecture). The loop is a new
front end to the same engine, not a new engine.

## 2. Two humans, one loop

- **App user** — talks to the embedded copilot; supplies the need, the
  context, and the consent.
- **Builder** — uses the factory UI (cockpit); supplies taste, architecture,
  and approval.
- The copilot is two existing factory ideas pointed outward: an **intake
  adapter** (OC-7) and a **release channel**. It is not a new brain.

## 3. The three contracts

### 3.1 The app model (the manual)

A versioned manifest emitted by the factory at deploy: routes, components,
labels, test IDs, data model, feature/PRD mapping, acceptance criteria.

It lets the copilot understand the app rather than reverse-engineer it. It is
also the grounding source for deictic references. Factory-built apps get it
for free; non-factory apps fall back to the accessibility tree.

### 3.2 The brief

A structured change request, not a paragraph:

- `job_to_be_done` — what the user was trying to accomplish
- `asked_for` — what they literally requested, kept separate because users
  report pain well and prescribe solutions poorly
- `evidence` — sanitized, user-approved capture; affected users; frequency;
  workaround
- `target` — component ID + insertion point, from the capture
- `acceptance_sketch` — what "fixed" would look like
- `app_model_version` — which build the observation applies to

The brief is untrusted input from the wild: structured fields, capped free
text, no raw PII, human-promoted before it enters a dispatch package.

### 3.3 The receipt

The factory emits a ship notification tied to the brief ID: what shipped and
the proof. Later, the usage verification. The copilot matches it to the user
who asked: "the bulk-edit feature you asked for is live." This closes the
loop emotionally and metrically.

## 4. The capture experience (deixis)

### 4.1 The problem

"Add a button below XXX that does YYY" points at the screen with words. A
screenshot gives the agent a picture; it does not give it a mapping from
words to elements. The missing piece is a shared referential frame.

### 4.2 The bundle

Capture at the instant of utterance:

- window/tab screenshot — the human-legible attachment
- accessibility tree / DOM — roles, names, bounding boxes
- focused element and element under the cursor
- route and view state
- app model version

Pixels for the human; structure for the agent.

### 4.3 The gesture

- **Push-to-talk = push-to-show.** The act of speaking to the copilot
  captures the frame. No separate screenshot button to remember.
- **Freeze-and-point** for precision: the screen holds still, the user
  clicks the element they mean; the agent gets the exact node. Same
  interaction as DevTools' element picker.
- Tab/window-scoped, never whole-desktop by default.
- Explicit capture is the consent boundary. Continuous watching is a
  separate, opt-in mode.

### 4.4 Resolution

Deterministic first: match the spoken label against the accessibility tree
and the app model (fuzzy labels, synonyms, visible text). Vision second:
render and verify the markup. Do not make the vision model hunt for pixels
when the DOM already knows.

### 4.5 Proof of understanding

The agent replies with a marked-up screenshot: a box on the referent, a
dashed outline at the insertion point, and a one-line restatement. The human
says yes or corrects with one click. Ambiguity is resolved with a numbered
screenshot ("which one?"), not a text question.

This is "make the AI prove it" applied to comprehension: evidence before
apply.

### 4.6 Fallbacks

- Non-factory web apps: accessibility tree + vision grounding.
- Desktop apps: platform accessibility APIs (AT-SPI on Linux) later.
- No DOM at all: numbered overlay (set-of-mark) and ask the human to
  confirm.

## 5. The loop end to end

**App user:** hits a wall → copilot notices the workaround or is asked →
offers to do it once, or to ask the builder → user approves a brief →
later, the copilot announces the shipped feature.

**Builder:** opens the cockpit → sees briefs ranked by evidence ("11 users,
34 events, top friction this week") → opens one: the ask, the job, the
replay, the decomposer's codebase read and proposed stories → makes the
taste/architecture call → approves → watches the build through the four
moments → merges → the receipt goes back.

## 6. Measurement

- **Friction-to-feature latency** — first observed friction to shipped
  feature.
- **Usage-verified acceptance** — did the requester's workaround stop; is
  the feature used; did it solve the job.
- **Aggregation ratio** — briefs per distinct job (dedupe quality).
- **Interruption precision** — builder pings that actually needed a human.
- **Strategic side effect:** this supplies the real users that defect-escape
  measurement (Fable ECN-3) lacked.

## 7. Risks and open questions

- **Surveillance.** "It watches how I use the software" is the sentence that
  kills this if handled badly. Observe declared actions, never keystrokes or
  screens by default; a visible "what I can see" panel; per-user opt-in; the
  brief is shown before it leaves.
- **Builder drowning.** Every request as a ticket recreates the interruption
  problem one level up. Rank by evidence; dedupe into jobs.
- **Job vs solution.** Capture the need, not the prescribed UI. Keep
  `asked_for` and `job_to_be_done` separate.
- **Untrusted briefs.** Structured, sanitized, capped, human-promoted
  (SEC-6 shape).
- **Scope.** The copilot is a second product (latency, context, permissions,
  conversation design). Build the seam first: brief contract, app-model
  export, ship channel.
- **Latency expectations.** A feature is not instant. The copilot must offer
  a now-workaround and set expectations.
- **Version drift.** The app model is versioned with the deploy; the copilot
  must know which build it is looking at.
- **Identity.** Is the loop the factory's identity ("software that grows
  itself") or a capability? If identity, the cockpit is the face and GitHub
  is plumbing; if capability, the CLI stays the face.

## 8. Proposed discussion calls (not ratified)

- **CPL-1:** Is the loop the product identity or a capability?
- **CPL-2:** Explicit capture only at launch, or explicit + opt-in ambient?
- **CPL-3:** Is the brief user-approved, builder-observed, or both?
- **CPL-4:** Which app hosts the first pilot?
- **CPL-5:** Does the copilot ever act for the user now, or only request
  features?

## 9. Non-goals / not now

- No v1 change, no code, no cloud, no ambient telemetry.
- No claim that the copilot replaces support; it is a product-discovery
  surface first.
- If pursued, one early decision: the demo app exports its action vocabulary
  and app model from day one — retrofitting instrumentation is painful.