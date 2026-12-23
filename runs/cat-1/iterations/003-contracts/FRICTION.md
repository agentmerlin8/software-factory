# Friction — 003-contracts

- FRC-9 (NEW CLASS, FIXED IN META LANE): boundary_mutants could not mutate a
  STANDALONE guard. `if (!isCategory(entry)) continue;` has no `|| ` tail, so
  call-scoped deletion produced `if () continue;` — a parse error; every claim
  run reported counts=None → inconclusive regardless of test quality. No
  test-side fix could pass; coder-02 correctly REFUSED to hide claims in
  helpers (would defeat the gate) and escalated with two options. Gate-side
  fix chosen (product must not bend to the gate): whole-statement deletion
  for standalone if(!g(x)) continue|return|break;. PR #33, 4 new regressions
  (2 FAIL pre-fix stash-verified), full suite 325 passed. Gate re-run on
  b8066bd: 12/12 PASS, boundary_mutants verified. Disposition + gate_passed
  in ledger. NOTE: 002's readCategoriesStrict used the compound || form, so
  this class only surfaced when 003's coder wrote the standalone form —
  gate coverage must not depend on the product's guard style.
- FRC-8 (NEW CLASS): boundary_mutants isolation requires UNIQUE test names.
  The gate runs each discovered claim via `vitest -t <name>` and fails closed
  when the filter matches ≠1 test. coder-01 wrote four tests all named
  "propagates storage READ errors (strict mutation read)" (one per mutation
  path) → counts=(4,0) → inconclusive, gate FAIL on an otherwise-green tree.
  Prevention candidate: a contracts line "every test name unique in-file"
  (cheap, mechanical) or a gate-side pre-check that refuses duplicate claim
  names with an actionable message instead of mid-sweep inconclusive.
- KNOB-003 partial first-pass success: the coder DID write guard-only-rejected
  seeds proactively (six named isCategory-clause tests + dual-key awareness),
  unlike 001/002 where the class was only fixed in remediation. But claims
  must kill BOTH guard sites (gate runs every claim × every guard): category-
  only seeds still survive the !isTask mutant. The 003 contract text said
  "the guard under test" (singular) — the gate's cross-product semantics need
  to be explicit in the contract. Round-2 instruction carries the fix recipe.
- Incidental claims recur (002 class): seedWorld()/JSON.stringify literals in
  error-propagation tests are discovered as element-validation claims by the
  body-slice heuristic. Top-of-file helpers dodge the slice; the claim
  heuristic itself could exclude tests whose assertions are throw-only
  (candidate gate refinement, meta lane).
- Iteration cap stranded the compaction delta again (green-but-uncommitted,
  210/210): KNOB-002a checkpoint at 30f0fec held the implementation; the
  compaction pass after it was uncommitted at cap. Orchestrator verified
  suite + churn (396 product+visual lines) and checkpoint-committed 0d741ce
  (ledger correction event). Checkpoint-commit discipline needs to extend to
  EVERY green pass, not just the first.
- Holdout probe defect (FRC-6 class RECUR): HLD-CATADD reads option.textContent,
  but the product renders option accessible names via label/aria-label attributes
  (empty text children — a deliberate choice to keep listitem textContent as the
  task title alone, which the spec's accessible-name contracts encourage). The
  spec never mandated textContent option labels. Diagnosed by execution with an
  instrumented copy (evidence/hld-catadd-probe/): label="Work" present, trimmed,
  persisted. Corrected-selector re-grade 14/14 (evidence/holdout-regrade.json);
  finding_dispositioned (rejected, verified=executed) + correction event logged;
  frozen suite UNTOUCHED. Queue holdout v3: accessible-name option queries
  (label attr ?? textContent) — same shape-tolerance lesson as the v2 leaf-section
  fix. This is the SECOND probe shape-assumption defect; the v3 bump should sweep
  ALL probes for assumed DOM text shapes, not just the cited one.
- gate-dirty vs gate-clean: untouched_tests/prove_tests refuse on a dirty
  tree (expected, FRC-1 class from 001); re-ran after the orchestrator
  checkpoint commit — 11/12 green, only boundary_mutants failing.
