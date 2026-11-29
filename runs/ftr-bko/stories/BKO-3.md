# BKO-3 — Repository Charter (CHARTER.md): autonomy tiers & LOAD_BEARING path globs (ADDY-2)

**Issue:** #16 · **Feature:** #13 (`FTR-BKO`)


## Acceptance criteria
1. New module `factory/charter.py` parses a repository `CHARTER.md` (or structured charter dict in `workspace.json`) containing `CHARTER_STATUS` (`ready` | `incomplete`), `TIER` (`revival` | `greenfield` | `oss` | `client-production`), `LOAD_BEARING` path globs, `TESTS_ARE_LOAD_BEARING` (`bool`), `GATES` (`build_cmd`, `test_cmd`, `lint_cmd`), and `STOP_IF` thresholds (`max_changed_lines`, `max_pending_reviews`).
2. Default-deny validation: an `incomplete` `CHARTER_STATUS`, unknown `TIER`, missing/unreadable `CHARTER.md` when explicitly requested, or invalid YAML/block syntax raises `CharterError` (fail-closed, never permissive fallback).
3. `evaluate_paths(charter, changed_paths)` and `risk.classify_risk` treat any touch to a `LOAD_BEARING` glob (using `fnmatch` / `PurePosixPath` globbing across directory depths) as `load_bearing=True`, automatically elevating the story risk tier to `"large"`, forcing `deep` gate mode + `human_diff_review=True`, and refusing unattended edits to protected charter/policy/gate files (`self_modification` check in `gates.pre_review`) unless `allow_policy_edit=True` is explicitly set.
4. `check_backpressure(charter, pending_review_count, changed_lines)` deterministically enforces `STOP_IF` limits, returning named refusal reasons when pending human reviews or diff lines exceed the charter cap.
5. Commit a ready `CHARTER.md` at the root of `agentmerlin8/software-factory` (`CHARTER_STATUS: ready`, `TIER: oss`, `TESTS_ARE_LOAD_BEARING: true`, `LOAD_BEARING` covering `CHARTER.md`, `controller-policy.json`, `factory/controller.py`, `.github/workflows/**`, and `GATES` configured for `.venv/bin/pytest`) plus comprehensive tests in `tests/test_charter.py`.

## Manifest (files you may touch)
- `factory/charter.py`
- `factory/risk.py`
- `factory/gates.py`
- `CHARTER.md`
- `tests/test_charter.py`

## Design slice
- Keep `CHARTER.md` human-readable Markdown with fenced `yaml` / `key: value` blocks matching Addy Osmani's `CHARTER.md` ergonomics (stdlib-only parser in `factory/charter.py` — zero external PyYAML dependency required since `software-factory` uses Python stdlib only!).
- Wire optional `charter: Charter | None = None` (or auto-discovered `workdir / "CHARTER.md"` when present and `CHARTER_STATUS: ready`) into `gates.pre_review` so any product repo carrying a `CHARTER.md` automatically gets its `GATES` commands, `TESTS_ARE_LOAD_BEARING`, and `self_modification` protection enforced without breaking existing repos that have no `CHARTER.md`.
- Note: since `BKO-3` legitimately introduces `CHARTER.md` at repo root, `self_modification` guards modifications (`M`/`D`) to an *existing* `CHARTER.md`/`controller-policy.json` (or requires explicit `allow_policy_edit=True`).

## Named tests (must exist and pass)
- `test_parse_ready_charter_and_dogfood_repo_charter`
- `test_incomplete_or_unknown_tier_charter_fails_closed`
- `test_load_bearing_glob_elevates_risk_to_large_and_forces_human_review`
- `test_self_modification_guard_blocks_unapproved_charter_or_policy_edits`
- `test_stop_if_backpressure_refuses_when_review_queue_full`

## Definition of done
- `.venv/bin/pytest` green + `prove_new_tests` (`BKO-2`) proven on `tests/test_charter.py` + `untouched_tests` green.
- Keep the PR small per owner directive: target `<=150` product+visual changed lines (hard `OC-17` gate cap `<=400` lines, `<=6` product files).
- Committed on branch `bko-3`; PR opened with Copilot review requested; human merges.
