# BKO-5 — Read-only planning baseline guard & Resolved-vs-Escalated decisions table (DRC-1)

**Issue:** #18 · **Feature:** #13 (`FTR-BKO`)


## Acceptance criteria
1. New module `factory/planning_guard.py` provides `capture_baseline(workdir) -> dict` and `verify_unchanged(workdir, baseline) -> GuardResult` using git HEAD SHA, tracked-file status/content digests, and untracked-file inventory to prove read-only roles (`intake`, `decomposer`, `planner`, `plan_reviewer`, `reviewer`) did not create, modify, or delete any file in the product `workdir`.
2. `cmd_dispatch` (`factory/cli.py`) automatically captures `<story>-<role>-<seq>.readonly-baseline.json` before launching any non-`coder` role (`decomposer`, `planner`, `plan_reviewer`, `reviewer`, `intake`) and verifies `verify_unchanged` immediately on exit, failing closed (exit code `2`, `readonly_violation` recorded in `dispatch_completed.detail`) if the agent mutated `workdir`.
3. `factory/spec.py` adds `check_decomposition(text) -> SpecResult` and `extract_escalations(text) -> list[dict]`, validating that a Feature `DECOMPOSITION.md` declares a dependency order, shared seam contracts, and a `## Resolved vs. Escalated Decisions` markdown table whose `Disposition` column contains only `RESOLVED` or `ESCALATED` with non-empty `Question`, `Decision / Evidence`, and `Impact If Wrong` cells.
4. Missing/unreadable `DECOMPOSITION.md`, corrupt baseline JSON, or non-git `workdir` during read-only guard verification fails closed with named errors rather than passing silently; ship the reusable `process/decomposer.md` role template instructing decomposers to emit `DECOMPOSITION.md` (with the `Resolved vs. Escalated Decisions` table) + `<=6`-AC vertical story slices for ADO Feature -> Story shift-left.
5. Dedicated tests in `tests/test_planning_guard.py` verify: untouched repo passes, modified tracked file / new untracked file / deleted file in `workdir` caught by `verify_unchanged`, `cmd_dispatch` non-coder read-only enforcement, valid `DECOMPOSITION.md` (including `runs/ftr-bko/stories/DECOMPOSITION.md`!) passing `check_decomposition`, malformed disposition cells refused, and `ESCALATED` rows extracted deterministically.

## Manifest (files you may touch)
- `factory/planning_guard.py`
- `factory/spec.py`
- `factory/cli.py`
- `process/decomposer.md`
- `tests/test_planning_guard.py`

## Design slice
- Adopts DoorDash `agentico`'s strongest pattern from Wave 2 (`G2-ARM-7`, relabeled `DRC-1` from bake-off `DD-1` per `randy-labeling-convention`): POs collaborating on Features in Azure DevOps get an immediate, auditable table showing which ambiguities the decomposer resolved from codebase evidence vs. which ones require a human PO call before coding starts, while structurally guaranteeing planning/review sessions never dirty the product checkout.
- Keep `coder` as the sole role permitted to mutate `workdir`. Add a CLI subcommand or flag (`python -m factory check-decomp <path>`) or expose `check_decomposition` cleanly from `factory.spec` + `cli.py` within the `<=400`-line budget.

## Named tests (must exist and pass)
- `test_readonly_guard_passes_clean_repo_and_detects_modified_untracked_or_deleted_files`
- `test_cli_dispatch_fails_closed_when_planner_or_reviewer_mutates_workdir`
- `test_check_decomposition_accepts_valid_table_and_dogfoods_ftr_bko_decomposition`
- `test_check_decomposition_rejects_missing_table_or_invalid_disposition`
- `test_extract_escalations_returns_only_escalated_rows_with_fields`

## Definition of done
- `.venv/bin/pytest` green + `prove_new_tests` (`BKO-2`) proven on `tests/test_planning_guard.py` + `untouched_tests` green.
- Keep the PR small per owner directive: target `<=150` product+visual changed lines (hard `OC-17` gate cap `<=400` lines, `<=6` product files).
- Committed on branch `bko-5`; PR opened with Copilot review requested; human merges.
