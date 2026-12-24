# CAT-1 iteration 004-contracts-v2 — scorecard

- Issue: agentmerlin8/factory-todo-demo#7 · base `bd5642e`
- PR: https://github.com/agentmerlin8/factory-todo-demo/pull/11 — **MERGED** (squash 75a2df1, owner-approved with size exception)
- Dispatches (total): 4 (2 coder + 2 reviewer)
- Coder tokens: 8,100,667
- Non-coder tokens: 3,289,862
- Overhead ratio: 0.406
- Wall time (dispatch): 3009s
- Human minutes: **20.25** — FIRST measured attention in CAT-1 (owner present at gate)
- Holdout: frozen v3 run 13/14; **v3.1 re-grade 14/14, 0 escaped defects**
  (HLD-ADD probe assumed aria-label-only naming; 004 uses <label for> —
  equally valid; diagnosed by execution, correction event, v3.1 bump)
- Gate: 11/12 at final head — pr_size 413 > 400, **owner exception GRANTED**
  (+13 review-driven BLOCKER/MAJOR fix; 002 precedent)
- Review: FAIL round 1 (1 BLOCKER + 2 MAJOR, all executed probes) →
  PASS round 2 (0 findings, 11/11 own probes + independent mutation)

## Tuning knob this iteration

KNOB-004: dispatch-package CONTENT refinement — (a) unique test names
in-file (FRC-8), (b) explicit cross-product guard semantics (every claim
kills EVERY guard site; dual-key ghost probes). One change class vs 003;
KNOB-002/003 retained. Harness: post-#33/#34/#35 (FRC-10 string-prose fix
landed mid-iteration, meta lane).

## Comparison vs 003-contracts (attribute per axis)

| axis | 002 | 003 | 004 | delta 004 vs 003 |
|---|---|---|---|---|
| coder dispatches | 3 | 3 | 2 | −1 (no boundary remediation round) |
| coder tokens | 10.75M | 13.90M | 8.10M | −42% |
| non-coder tokens | 0.81M | 1.57M | 3.29M | +110% (deep r1 review + r2) |
| overhead ratio | 0.076 | 0.113 | 0.406 | review-heavy iteration |
| wall (dispatch) | 3165s | 2278s | 3009s | +32% (1229s r1 review) |
| holdout | 14/14 | 14/14 (corr.) | 14/14 (v3.1 corr.) | probe naming-shape defect |
| escaped defects | 0 | 0 | 0 | — |
| product churn | 734 (exc.) | 396 | 413 (exc. req.) | +17 review-driven fix |
| first-pass gate | 11/12 (FRC-8/9) | 11/12 (FRC-8/9) | 11/12 (FRC-10) | all harness, not product |

Attribution (honest, per axis):
1. KNOB-004 WIN on its target: coder-01 rc=0 FIRST PASS (641s, 6.94M, one
   commit) — boundary_mutants green first pass, unique names, dual-key
   probes, 393 lines under cap. The recurring coder-side remediation class
   (001 r3, 002 r2, 003 r2) is ELIMINATED. Coder dispatches 3→2, coder
   tokens −42% vs 003.
2. The remaining coder round (r2) fixed a REAL product BLOCKER + 2 MAJORs
   the cold reviewer found by execution: removeCategory's two-store write
   clobbered cross-tab commits landing AFTER the fresh reads (the shipped
   concurrency test injected during getItem — vacuous for the real window).
   This is the SKEL-1 trade exactly: review tokens buy escaped-defect zero.
   NOT knob cost — a product-defect class the contracts block doesn't cover
   (spec wording "re-read + merge at the write boundary" was read as
   "re-read before deriving the write"). Candidate spec clarification
   recorded in FRICTION.md for a future frozen version.
3. Overhead ratio 0.406 is the highest yet — driven by the 1229s deep r1
   review (2.93M in) that found the BLOCKER. Per OC-16 calibration this is
   ACCEPTED cost when it catches real defects: 3 verified write-boundary
   defects caught pre-merge, 0 escaped. The ratio axis must be read
   alongside escaped-defects, never alone.
4. Harness fixes this iteration: FRC-10 (string-prose tokenization false
   blockers, PR #35 merged) + holdout v3.1 (naming-shape assumption, third
   FRC-6-class instance). Both are gate/probe defects, not product defects;
   each cost one meta-lane cycle, zero coder rounds.
5. pr_size 413: +13 over cap is entirely the review-driven concurrency fix.
   Compaction was NOT requested (002 lesson: compacting correct concurrency
   code ballooned churn to 734). Owner exception requested at the gate.

VERDICT on the knob: KNOB-004 achieved its aim — first-pass coder completion
with zero boundary/name/sizing remediation. The iteration's remaining cost
is quality-earning review (real BLOCKER caught) + two harness fixes. The
contracts-block approach (003 partial → 004 complete) is now the accepted
package baseline.

## Friction

See FRICTION.md — FRC-10 (string prose, FIXED #35), review r1 BLOCKER/MAJORs
(fixed@a1b3ac7, orchestrator + reviewer independently probe-verified),
holdout v3.1 naming-shape probe defect (third FRC-6 instance), coder
file-mutation verifier path-prefix warning (cosmetic, recovered).

## Round summary

- coder-01: rc=0 FIRST PASS (641s, 6.94M) — one commit 6cc3de8, 198/198,
  393 lines, boundary_mutants green first pass, both guards mutation-verified
- gate r1: 11/12 — announcements FALSE blocker (FRC-10 string prose) →
  meta-lane fix PR #35 (5 regressions, 2 FAIL pre-fix, suite 333) → 12/12
- reviewer-01 (glm-5.3, 1230s, 2.93M): FAIL — BLOCKER removeCategory
  cross-tab task loss during categories write + 2 MAJORs (half-commit,
  category clobber); orchestrator re-verified BLOCKER by execution (RED)
- coder-02 (153s, 1.02M): tasks-first order + fresh re-reads each boundary
  + final tasks re-read/write; 4 window-specific tests (TDD red-first);
  3 fixes mutation-verified both directions; a1b3ac7, 202/202
- orchestrator probes: 3 injection windows GREEN (incl. ones coder tests
  don't cover); gate r2 11/12 (pr_size 413, exception requested)
- reviewer-02 (scoped, 985s, 0.20M): PASS — 11/11 own probes (windows,
  failure orders, snapshot contract, unknown-id, double-write drop case),
  independent mutation RED→GREEN sha256-verified, 202/202
- PR factory-todo-demo#11 MERGED at 75a2df1 (owner approved, size exception
  granted); holdout v3.1 14/14, 0 escaped; human_min 20.25 recorded; demo main
  advances — 001–004 comparison series CLOSED, next story re-pins at 75a2df1
