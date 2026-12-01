import subprocess
from pathlib import Path

import pytest


def pytest_addoption(parser):
    parser.addoption("--history-repo", help="full factory-todo-demo clone for historical replays")


@pytest.fixture
def history_repo(request):
    path = request.config.getoption("--history-repo")
    if path is None:
        pytest.skip("optional replay: supply --history-repo")
    return Path(path).resolve()


@pytest.fixture
def historical_file(history_repo, tmp_path):
    def materialize(revision, path):
        blob = subprocess.check_output(["git", "show", f"{revision}:{path}"], cwd=history_repo)
        dest = tmp_path / Path(path).name
        dest.write_bytes(blob)
        return dest
    return materialize


@pytest.fixture
def fixed_revision():
    # TOD-5's human_merged event in runs/todo-demo/ledger.jsonl.
    return "0759dae3a4e0355ff5f6a7d0aea1734d6efa84f5"
