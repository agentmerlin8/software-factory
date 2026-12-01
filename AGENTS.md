# Maintaining the factory

This guide is for agents changing **the factory**. `process/` contains instructions for workers building **products**. Read only the row relevant to the task, then follow its imports and tests.

| Task | Start here | Focused tests (under `tests/`) |
|---|---|---|
| Change a CLI command or dispatch | `factory/cli.py`, `factory/dispatch.py`, `factory/adapters/hermes.py` | `test_cli.py`, `test_dispatch.py`, `test_routing_and_patches.py` |
| Change intake, planning, or role contracts | `process/`, `factory/intake.py`, `factory/spec.py`, `factory/planning_guard.py` | `test_intake.py`, `test_spec.py`, `test_planning_guard.py` |
| Change a deterministic check | `factory/gates.py`, then the module implementing that check | `test_gates.py` and the corresponding check's tests |
| Change events, state, or reporting | `factory/controller.py`, `factory/ledger.py`, `factory/metrics.py` | `test_controller.py`, `test_ledger.py`, `test_metrics_audit.py` |

**Before editing:** identify the acceptance criterion, allowed files, and a test that would fail on the defect. Preserve CLI exit codes, ledger history and package replayability unless changing the contract is the task. Do not edit historical `runs/` evidence to make a check pass. Read [CHARTER.md](CHARTER.md) for protected paths, stop conditions and human approvals, and [workspace.json](workspace.json) for routing and review policy. A green test is not permission to merge.

**In a clean checkout** (Python 3.12 and Git, from the repository root):

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install pytest
python -m pytest tests/ -q
```

Pass individual test paths for a focused run. Tests create disposable Git repositories; if the host requires signed commits, run pytest with `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=commit.gpgsign GIT_CONFIG_VALUE_0=false` rather than changing global Git settings. Historical product replays are optional: in a clone of `agentmerlin8/factory-todo-demo`, fetch the pre-squash commits with `git fetch origin '+refs/pull/*/head:refs/remotes/origin/pr/*'`, then pass `--history-repo /path/to/factory-todo-demo` to pytest in this repo.

**Before handoff:** state what changed, how to verify it and what remains blocked. Use the run ledger for events and the board for current work; dated handoffs and experiments are evidence, not standing instructions.
