# MIE-094 Live Factory Test Run — Friction & Improvement Log

**Date:** 2026-11-30
**Target:** `agentmerlin8/media-ingestion-engine` Issue #94 -> PR #118 (`fix/mie-094-worker-otel-none`)
**Control Plane:** `/home/merlin/Work/software-factory` (`runs/mie-094/`)

All friction items below were observed during real end-to-end execution of the Software Factory against Media Ingestion Engine (.NET 10 backend slice). Labels follow `randy-labeling-convention` (3+ letter prefixes).

---

## `FRIC-001` — `workspace.json` Copilot `mai-code-2*` Endpoints Rejected (`HTTP 400`)

- **Stage:** Stage 3.1 (`MIE-094-decomposer-01`)
- **Symptom:** Default `workspace.json` routing (`copilot` / `mai-code-2` and `mai-code-2-flash`) exited `2` in `4.0s` with `Provider said: HTTP 400: no model endpoints available given user constraints` (`gpt-5.3-codex` similarly reported `not accessible via the /chat/completions endpoint`).
- **Positive proof:** `BKO-5` `planning_guard` still verified `MIE-094-decomposer-01.readonly-baseline.json` (`readonly_verified: true`, `diff_patch_bytes: 0`) on the failed run, and `BKO-4` CLI `--provider` / `--model` overrides allowed immediate recovery using `claude-sonnet-5.5` (decomposer), `claude-haiku-5.5` (coder), and `gemini-3.8-flash` (cross-family plan & code reviewer).
- **Recommended factory fix:** Support ordered fallback model lists per role in `workspace.json` (or wire `/responses` transport for `/responses`-only Copilot models) so upstream Copilot model-pool flaps do not require manual CLI overrides.

## `FRIC-002` — `python -m factory gate` CLI Lacks `--charter` Flag for Out-of-Repo Charters

- **Stage:** Stage 3.2 Pre-Review Gate
- **Symptom:** When the owner ratifies keeping `CHARTER.md` in the factory run workspace rather than committing it into the product PR (`ESC-1 = OPT-1`), `gates.pre_review(..., charter=...)` accepts a loaded `Charter` in Python, **but `factory/cli.py:cmd_gate` has no `--charter <path>` CLI option**. Invoking `python3 -m factory gate --workdir <wt>` therefore saw no `CHARTER.md` in `wt-mie-094` and fell back to hardcoded Node defaults (`npm run build` / `npx vitest run`), failing with `ENOENT package.json`. Additionally, when a charter is active, `--pending-reviews` defaults to `None` on the CLI, causing `check_backpressure` to fail closed unless `--pending-reviews 0` is explicitly supplied.
- **Workaround used:** Ran `gates.pre_review(workdir, base=..., manifest=..., charter=load_charter('runs/mie-094/CHARTER.mie.md'), pending_review_count=0)` — all 15/15 checks passed.
- **Recommended factory fix:** Add `--charter <path>` to `factory gate` CLI and default `--pending-reviews 0` (or mark `--pending-reviews` required when a charter is loaded).

## `FRIC-003` — `prove_new_tests` Skips `.NET` / C# Test Suites (`_RUNNABLE_TEST` Regex)

- **Stage:** Stage 3.2 Mutation / Test-Proof Gate
- **Symptom:** `check_untouched_tests` recognizes `.cs` files under `tests/` via `DiffStat.is_test`, **but `prove_new_tests` in `factory/mutation.py` filters changed tests through `_RUNNABLE_TEST`**, which matches only `.js/.ts/.py` file paths (`*.test.ts`, `test_*.py`). Because `.NET` runs compiled test projects (`dotnet test --project tests/Mie.Worker.Tests/Mie.Worker.Tests.csproj`) rather than individual `.cs` source files, `prove_new_tests` returned `"no paired code and runnable test changes; proof skipped"`. Also note: `dotnet test --project` requires `cwd` to be inside the MIE worktree so `global.json` (`"runner": "Microsoft.Testing.Platform"`) is picked up; running from outside the worktree invokes legacy VSTest and fails with `MSB1001: Unknown switch --project`.
- **Workaround used:** Executed `factory.mutation.verify_regression` directly on two real C# mutants (reverting tracing `else if` -> `else` and metrics `else if` -> `else`); both returned `verdict='verified', mutant_failed=True, fixed_passed=True`.
- **Recommended factory fix:** When `CHARTER.md` provides an explicit `test_cmd` (such as `dotnet test --project ...`, `cargo test`, `go test`) and `base..HEAD` modifies both non-test code and at least one `DiffStat.is_test` file, `prove_new_tests` should apply `git apply -R` on non-test code and execute `test_cmd` directly without requiring file-argument appending.

## `FRIC-004` — `hermes` Adapter Missing `--reasoning` Flag & Inner/Outer Timeout Margin

- **Stage:** Stage 3.1 (`MIE-094-plan_reviewer-01`) & Stage 3.3 (`MIE-094-reviewer-02`)
- **Symptom:**
  1. `factory/adapters/hermes.py` does not pass `--reasoning <level>` (and `workspace.json` has no per-role `reasoning` field), causing default max-thinking models (`gemini-4-carbon`) to burn 600s on read-only reviews.
  2. When `--timeout 600` on `factory dispatch` matched the outer shell's `600s` timeout, the outer shell killed `factory dispatch` before its `finally` handler could append `dispatch_completed`. Setting `--timeout 240` / `420` inside a `600s` shell call solved it cleanly (`MIE-094-reviewer-02` caught its `240s` timeout cleanly and wrote `dispatch_completed`).
  3. Running sibling `dotnet test` commands concurrently in the same worktree while `reviewer` also ran `dotnet test` caused MSBuild contention (`MIE-094-reviewer-02`); running `reviewer-03` solo succeeded cleanly.
- **Recommended factory fix:** Add optional `reasoning` to `workspace.json` routing entries + `--reasoning` CLI flag in `factory/adapters/hermes.py`, and never run concurrent host commands in a worktree while an agent dispatch is active on that worktree.

## `FRIC-005` — CLI Ergonomics for `log-finding` Classes and Non-Dispatch Ledger Events

- **Stage:** Stage 3.2 / 3.3 Orchestration
- **Symptom:**
  1. `python3 -m factory log-finding` does not expose `choices=sorted(CLASSES)` in `argparse` and raises an uncaught Python traceback on an unrecognized `--klass` slug (`test-honesty` vs `self-certifying-test` / `test-gap`).
  2. Non-dispatch lifecycle events (`design_approved`, `story_planned`, `gate_passed`, `review_completed`, `pr_opened`, `review_requested`, `loop_converged`) have no CLI subcommand (`python -m factory record ...`), requiring short `python3 -c` snippets against `factory.ledger.Ledger`, and `EVENT_TYPES` is only discoverable by reading `factory/ledger.py`.
- **Recommended factory fix:** Add `choices=sorted(CLASSES)` + clean `REFUSED:` error handling to `cmd_log_finding`, and add a `factory log-event` (or `controller` submission) CLI subcommand exposing `EVENT_TYPES`.

## `FRIC-006` — Read-Only Role Artifact Staging Dir & MIE Dual-Board Sync (`#2` vs `#4`)

- **Stage:** Stage 3.1 & Stage 4
- **Symptom:**
  1. `dispatch.seal()` `STOP_RULES` forbid agents from writing to the state/control repo (`OC-14`), while `planning_guard` forbids any writes inside `workdir`. Consequently, `decomposer` cannot write `DECOMPOSITION.md` to either repo directly and needs a scratch staging path (`$TMPDIR/mie-094-plan/`) that the controller validates and copies into `runs/<run>/stories/`.
  2. MIE's `factory/tools/sync_board.py` registers org Projects `#2` (`MIE Factory — Pipeline v3`), `#3` (`analysis-lane`), and `#1` (`transcript-ui`), but omits org Project `#4` (`MIE Factory` Team Planning board).
- **Recommended factory fix:** Add `--artifact-dir` to `factory dispatch` for `READONLY_ROLES` (auto-creating an isolated scratch output dir and validating/ingesting artifacts via controller), and either register or retire duplicate MIE Project `#4` relative to canonical Pipeline v3 Project `#2`.

## `FRIC-007` — `metrics.harvest` Ignores `human_min` on `design_approved` / `intake_approved`, and `log-finding` Requires Integer `--pr` Pre-PR

- **Stage:** Stage 4 Closeout (`metrics` & `findings`)
- **Symptom:**
  1. `factory/metrics.py:harvest` (lines 54–72) sums `human_min` only on `dispatch_completed` and `human_merged`, ignoring `human_min` recorded on `design_approved` (`1.0m` at Human Gate #1) and `intake_approved` — so `METRICS.md` renders `human_min = not recorded` prior to merge and undercounts owner touchpoints after merge.
  2. `factory/cli.py:cmd_log_finding` requires `--pr` as an `int`, forcing `--pr 0` for pre-PR local review rounds before a GitHub PR number exists, and has no `resolve-finding` / `disposition` append helper to update `disposition="open"` -> `"fixed"` with `fix_sha` once the pre-PR remediation commit (`208911d`) lands.
- **Recommended factory fix:** Sum `row["human_min"]` across ALL ledger events where `human_min is not None` in `metrics.harvest`, allow `--story` / nullable `--pr` in `log-finding`, and support appending a finding-resolution event keyed by finding index/hash.

