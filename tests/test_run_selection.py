import json
from pathlib import Path

from factory.cli import main
from factory.ledger import Ledger


def test_dispatch_isolated_from_demo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = ["dispatch", "--role", "coder", "--story", "A", "--model", "m",
            "--instruction", "implement", "--repo", "o/r", "--sha", "abc",
            "--manifest", "a.py", "--workdir", ".", "--dry-run"]
    for selector in ([], ["--ledger", "l"], ["--dispatch-dir", "d"],
                     ["--run", "../bad"], ["--run", "new", "--ledger", "l"]):
        assert main(args + selector) == 2
    assert not list(tmp_path.iterdir())
    assert main(args + ["--run", "second"]) == 0
    assert Ledger(Path("runs/second/ledger.jsonl")).read()[0]["event"] == "dispatch_sealed"
    assert list(Path("runs/second/dispatch").glob("A-coder-*.md"))
    assert not Path("runs/todo-demo").exists()


def test_controller_requires_approved_non_symlink_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("controller-policy.json").write_text(json.dumps({"allowed_runs": ["second"]}))
    Path("submission.json").write_text(json.dumps({"schema": 0, "source": "fixture",
                                                 "events": [{"event": "run_started"}]}))
    args = ["controller", "--submission", "submission.json", "--run"]
    assert main(args + ["todo-demo"]) == 2
    assert main(args + ["second"]) == 0
    assert Ledger(Path("runs/second/ledger.jsonl")).read()[0]["detail"]["_source"] == "fixture"
    assert not Path("runs/todo-demo").exists()
    Path("runs/second").rename("runs/moved")
    Path("runs/second").symlink_to(tmp_path / "runs/moved", target_is_directory=True)
    assert main(args + ["second"]) == 2
    assert len(Ledger(Path("runs/moved/ledger.jsonl")).read()) == 1
