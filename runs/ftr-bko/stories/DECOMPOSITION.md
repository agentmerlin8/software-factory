# FTR-BKO — OSS Software Factory Bake-Off Improvements (Decomposition)

**Source:** `/home/merlin/Work/factory-bakeoff/REPORT.md` §5 (Waves 1 & 2 Master Report, 2026-11-29, owner-ratified)
**Target repo:** `agentmerlin8/software-factory` (`/home/merlin/Work/software-factory`)
**Feature issue:** #13 (`FTR-BKO`) · **Story issues:** `BKO-1` (#14), `BKO-2` (#15), `BKO-3` (#16), `BKO-4` (#17), `BKO-5` (#18)
**Dependency order:** `BKO-1` -> `BKO-2` -> `BKO-3` -> `BKO-4` -> `BKO-5`
(Expand-first; each slice independently mergeable to `main`; `<=400` product+visual lines, `<=6` product files, `<=6` ACs per `DEC-023` & `OC-17`.)

## Slice Summary & Ordering Rationale

1. **`BKO-1` (`OWN-1`) — Announcement gate scoping (`factory/announcements.py`)**
   - *Why first:* Pure precision bugfix (2 files, small risk tier, zero cross-story dependencies). Eliminates the two false positives exposed during the bake-off: passive `StorageEvent` window listeners (`G2-ARM-6`) and mount-guarded row-local inline alerts (`G2-ARM-3`).
2. **`BKO-2` (`ADDY-1`) — Generic git-revert test proof & untouched pre-existing test guard (`factory/mutation.py`, `factory/gates.py`)**
   - *Why second:* Brings Addy Osmani's `prove-test` (universal fail-without-fix proof via reverse non-test patch) + `TESTS_ARE_LOAD_BEARING` (block silent edits to pre-existing test files) + stack-configurable `build_cmd`/`test_cmd` into `gates.pre_review`. Landing this second means `BKO-3..5` can be verified by our own upgraded Python-ready gate!
3. **`BKO-3` (`ADDY-2`) — Repository Charter (`CHARTER.md` + `factory/charter.py`)**
   - *Why third:* Adds human-owned governance tiers (`revival`, `greenfield`, `oss`, `client-production`), `LOAD_BEARING` path globs (forcing `large`/`deep` review + mandatory human diff read), `STOP_IF` review-queue back-pressure, and self-modification refusal (`self_modification` gate check), plus ships `software-factory`'s own dogfood `CHARTER.md`.
4. **`BKO-4` (`FAB-1`) — Centralized Role-to-Provider/Model Routing Matrix & Stage `diff.patch` Bundles**
   - *Why fourth:* Sequenced after `BKO-3` so `factory/policy.py` has zero parallel merge conflict. Centralizes `role -> {provider, model}` in `workspace.json` (fail-closed on unrouted roles), adds `--provider` support to `factory/adapters/hermes.py` (unlocking native `--provider copilot -m mai-code-2[-flash]`), and archives `<story>-<role>-<seq>.diff.patch` alongside every dispatch record.
5. **`BKO-5` (`DRC-1`, relabeled from bakeoff `DD-1`) — Read-Only Planning Baseline Guard & "Resolved vs. Escalated Decisions" Table**
   - *Why fifth:* Sequenced after `BKO-4` so `factory/cli.py` has zero merge conflict. Adds pre/post planning tree hash verification (`factory/planning_guard.py`), deterministic `DECOMPOSITION.md` decision-table validation + escalation extraction (`factory/spec.py`), and the reusable `process/decomposer.md` role template for ADO Feature -> Story shift-left.

## Shared Seam Contracts (Carry-Forward Across Slices)

- **Fail-closed config & I/O:** Malformed JSON/Markdown, missing required fields, dirty working trees during reverse-patch proof, or unknown roles/tiers raise named errors or return `passed=False` with explicit failure strings — never silent fallback defaults.
- **Pre-existing test preservation (`TESTS_ARE_LOAD_BEARING`):** From `BKO-2` onward, slices add dedicated new test modules (`tests/test_charter.py`, `tests/test_routing_and_patches.py`, `tests/test_planning_guard.py`) rather than rewriting assertions in pre-existing test files unless an explicit contract bug in an old test is documented and approved.
- **Working-tree restoration invariant:** Any gate check that mutates or reverse-patches the tree (`prove_new_tests`, `boundary_mutants`) MUST restore exact original bytes inside a `finally` block across exceptions, timeouts, and non-zero exits.
- **Labeling convention (`randy-labeling-convention`):** All feature, story, decision, and finding IDs use 3+ letter prefixes (`FTR-BKO`, `BKO-1..5`, `DRC-1`).

## Resolved vs. Escalated Decisions

| Question | Disposition | Decision / Evidence | Impact If Wrong |
|---|---|---|---|
| Should bake-off item `DD-1` keep its 2-letter ID? | `RESOLVED` | Relabeled to `DRC-1 (bakeoff DD-1)` on intake per `randy-labeling-convention` (3+ letter prefixes mandatory). | Ambiguous 2-letter IDs violate standing workspace convention. |
| How do `BKO-3` and `BKO-4` avoid colliding on `factory/policy.py`? | `RESOLVED` | Ordered sequentially (`BKO-3` merges before `BKO-4` branches from `origin/main` per `OC-3` trunk-based law). | Parallel branches touching `policy.py` would force rebase + re-review rounds. |
| Why include configurable `build_cmd`/`test_cmd` inside `BKO-2`? | `RESOLVED` | `factory/gates.py` currently hardcodes `npm run build` / `npx vitest run`; parameterizing with backward-compatible defaults lets `prove_new_tests` and `gates.pre_review` grade Python (`pytest`) repos including `software-factory` itself. | Without configurable test commands, `software-factory` cannot run its own `gate` CLI on itself. |
| Should `BKO-1..5` merge under `workspace.json` (`copilot_review: required`, `human_merge: true`)? | `RESOLVED` | Yes — standing directive in `workspace.json` (`2026-11-16`): pre-PR gates + cold cross-family/critic review -> open PR -> request & monitor Copilot review -> human merge. | Skipping Copilot request violates repo `workspace.json` policy. |
| Execute `BKO-1..5` via our Hermes factory CLI, Addy Osmani's repo harness, or a hybrid? | `ESCALATED` | Owner choice at kickoff: our factory CLI (`runs/ftr-bko/ledger.jsonl` + board sync) is primary; Addy's `prove-test.sh` + cold `factory-critic` can optionally run untracked (`.git/info/exclude`) as bootstrap verifier on `BKO-1..2` until `BKO-2` lands natively. | Choosing committed Addy `install.sh` would add ~35 `.claude/.codex` template files to the public repo. |
