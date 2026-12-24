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
- Gate false-blocker cost: ~1 gate run + meta-lane fix cycle, NOT a coder
  remediation round. Attribution: harness defect, not knob cost.
