# BKO-4 — Centralized role-to-model routing matrix & stage diff.patch bundles (FAB-1)

**Issue:** #17 · **Feature:** #13 (`FTR-BKO`)


## Acceptance criteria
1. `WorkspacePolicy` (`factory/policy.py` and `workspace.json`) supports an optional `routing` table mapping each factory role (`intake`, `decomposer`, `planner`, `plan_reviewer`, `coder`, `reviewer`) to `{"provider": str | None, "model": str}`; calling `policy.resolve_route(role, cli_model=None, cli_provider=None)` returns the resolved `Route(provider, model)` and raises `PolicyError` (fail-closed) when a routing matrix is configured without an entry for `role` and no explicit CLI override was supplied.
2. `factory/adapters/hermes.py` (`build_command` and `run`) accepts `provider: str | None = None`; when `provider` is set (e.g. `"copilot"`), `--provider <provider>` is passed to `hermes` before `-m <model>`, while `provider=None` preserves exact existing argv behavior.
3. `cmd_dispatch` (`factory/cli.py`) accepts `--provider` and makes `--model` optional when `workspace.json` (`--workspace` flag, default `workspace.json`) defines a route for `--role`; records `provider` and `model` in `dispatch_sealed`, `dispatch_started`, and `dispatch_completed` ledger events; and after agent execution writes `<story>-<role>-<seq>.diff.patch` (`git diff --binary <sha> HEAD` in `workdir`, plus working-tree diff fallback if uncommitted) alongside `.output.txt` and `.usage.json`, recording the patch path and byte size in `dispatch_completed.detail`.
4. Malformed `workspace.json` JSON, non-string/empty `model` entries in `routing`, or unrouted roles fail closed with exit code `2` before any agent spawns; if post-run `git diff` capture fails (e.g., `workdir` is not a git repo or `sha` is unreachable), `cmd_dispatch` still records `dispatch_completed` token usage honestly with `diff_patch_error` in `detail` rather than losing metered usage data.
5. Update `workspace.json` with the verified GitHub Copilot subscription routing table (`decomposer`/`planner`/`plan_reviewer`/`reviewer` -> `copilot` / `mai-code-2`, `coder`/`intake` -> `copilot` / `mai-code-2-flash`) and cover all routing, `--provider` argv, fail-closed unrouted-role refusal, and `diff.patch` bundle behaviors in `tests/test_routing_and_patches.py`.

## Manifest (files you may touch)
- `factory/policy.py`
- `factory/adapters/hermes.py`
- `factory/cli.py`
- `workspace.json`
- `tests/test_routing_and_patches.py`

## Design slice
- Eliminates the two real routing failures seen across MIE (`49/72` dispatches silently falling back to an unrouted default) and the bake-off (`run_g2_arm1.py` having to bypass `hermes.py` because `--provider copilot` was missing), plus adopts Fabro's stage `diff.patch` artifact bundle out-of-repo in `dispatch_dir` so every stage has an inspectable patch without polluting product branches.
- Explicit `--model` (and optional `--provider`) on `python -m factory dispatch` still works standalone when no `routing` block exists in `workspace.json`, keeping every existing CLI test 100% green without editing pre-existing test files.

## Named tests (must exist and pass)
- `test_resolve_route_returns_configured_provider_and_model_per_role`
- `test_resolve_route_fails_closed_on_unrouted_role_or_malformed_entry`
- `test_hermes_build_command_includes_provider_flag_when_configured`
- `test_cli_dispatch_uses_workspace_routing_and_writes_stage_diff_patch`
- `test_cli_dispatch_preserves_usage_harvest_when_diff_patch_capture_fails`

## Definition of done
- `.venv/bin/pytest` green + `prove_new_tests` (`BKO-2`) proven on `tests/test_routing_and_patches.py` + `untouched_tests` green.
- Keep the PR small per owner directive: target `<=150` product+visual changed lines (hard `OC-17` gate cap `<=400` lines, `<=6` product files).
- Committed on branch `bko-4`; PR opened with Copilot review requested; human merges.
