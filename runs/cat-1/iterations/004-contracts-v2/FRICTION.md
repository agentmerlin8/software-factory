# Friction — 004-contracts-v2

- FRC-10 (NEW CLASS, FIXED IN META LANE): the FRC-4 derived-alert-flag
  resolver tokenized message-STRING prose as flag references. 004's
  `alertMessage = rejected ? "Give the task a name — blank tasks don't
  count." : …` made it demand setTasks(false) (the task LIST state) on all
  6 mutation handlers — false blockers on a correct product whose real
  flags were all cleared (8 stale-alert probe tests green). Fix:
  _strip_string_literals before tokenizing derived const expressions
  (PR #35; 5 regressions, 2 FAIL pre-fix stash-verified; suite 333).
  Gate re-run: 12/12 at FIRST-PASS head. Lesson: any gate that tokenizes
  expressions must strip string content first — prose is not code.
- KNOB-004 FIRST-PASS SUCCESS (the headline): coder-01 finished rc=0 in
  641s / 6.94M tokens with ONE commit (6cc3de8), tree clean, and:
  * boundary_mutants GREEN first pass — dual-key ghost probes in every
    claim, both guards mutation-verified both directions in-session
    (the 001/002/003 remediation-round class is GONE)
  * test names unique (FRC-8 pre-check silent)
  * 393 product+visual lines measured, under cap, no exception
  * reserved-name rejection, stale-alert clearing, committed-snapshot
    rendering all present first pass
  The package-knowledge gaps (cross-product semantics, unique names) were
  the last recurring coder-side friction; KNOB-004 closed them.
- Coder file-mutation verifier warning: one patch attempt targeted
  ~/.cache/scratch/... (wrong path prefix) and failed; the coder recovered
  and the final tree is clean/complete — cosmetic runtime path confusion,
  no product impact. Watch for recurrence (adapter cwd resolution).
- Holdout v3.1 probe defect (FRC-6 class, THIRD instance): HLD-ADD found the
  add-select via aria-label attribute only; 004 names it with a <label for>
  association ("Category for new task") — equally valid WAI-ARIA naming.
  Diagnosed by execution (instrumented copy: label present, id matches).
  v3.1 queries computed accessible name (queryByRole name) with label[for]
  fallback; re-grade 14/14; red-direction validated (categoryId-ignoring
  mutant → HLD-ADD RED). Correction event logged; REPEAT-RUN history updated.
  LESSON: the v3 sweep fixed TEXT-shape assumptions but left NAMING-shape
  assumptions. Probes must resolve accessible names the way assistive tech
  does (computed name), never grep one attribute. Next holdout revision
  should audit ALL role/name queries for single-attribute assumptions.
- Gate false-blocker cost: ~1 gate run + meta-lane fix cycle, NOT a coder
  remediation round. Attribution: harness defect, not knob cost.
- REVIEW ROUND 1: FAIL (REVISE) — 1 BLOCKER + 2 MAJOR in removeCategory's
  two-store write. The coder's first-pass concurrency test injects during
  getItem (BEFORE the writes); the real loss window opens AFTER the fresh
  reads, during/between the two setItem calls. Orchestrator re-verified the
  BLOCKER by execution (scratch probe RED: cross-tab task commit during the
  categories write permanently deleted). 198-test suite green while all
  three defects reproducible — the SKEL-1 lesson exactly: cold cross-family
  review earns its tokens. Round-2 revision dispatched (fresh re-reads at
  each write boundary + tasks-first write order + 4 window-specific
  regression tests). RCV-004 MINOR deferred (001/002 deferral class),
  RCV-005 NIT rejected (reviewer's own probe found no defect).
  NOTE: this is a PRODUCT defect class the contracts block does not cover —
  the spec's write-boundary contract says "re-read + merge at the write
  boundary" but the coder read it as "re-read before deriving the write".
  Candidate spec-level clarification for a future frozen version: "re-read
  immediately before EACH store's setItem; a two-store write orders the
  safe-intermediate store first". Not a 004 knob change (mid-iteration spec
  edits are forbidden); recorded for the next spec version decision.
