import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.charter import (
    CharterError, check_backpressure, check_self_modification,
    evaluate_paths, load_charter, load_workspace_charter, parse_charter_dict,
)
from factory import gates, risk


def _git_init(repo: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=repo, check=True)


def _git_commit(repo: Path, msg: str) -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", msg], cwd=repo, check=True)


def _dict(**overrides):
    data = {
        "CHARTER_STATUS": "ready",
        "TIER": "oss",
        "TESTS_ARE_LOAD_BEARING": True,
        "LOAD_BEARING": [
            "CHARTER.md",
            "controller-policy.json",
            "factory/controller.py",
            "src/**/auth/[a-z]*.py",
            ".github/workflows/**",
        ],
        "GATES": {"build_cmd": None, "test_cmd": [sys.executable, "-m", "pytest", "-q"], "lint_cmd": None},
        "STOP_IF": {"max_changed_lines": 400, "max_pending_reviews": 3},
    }
    data.update(overrides)
    return data


def test_parse_ready_charter_and_dogfood_repo_charter(tmp_path):
    charter = parse_charter_dict(_dict())
    assert charter.status == "ready"
    assert charter.tier == "oss"

    # Key:value YAML format with list items and nested maps
    yaml_md = tmp_path / "CHARTER.md"
    yaml_md.write_text(
        "# Charter\n```yaml\n"
        "CHARTER_STATUS: ready\n"
        "TIER: greenfield\n"
        "TESTS_ARE_LOAD_BEARING: false\n"
        "LOAD_BEARING:\n"
        "  - \"src/auth/**\"\n"
        "GATES:\n"
        "  build_cmd: null\n"
        "  test_cmd: [\"pytest\", \"-q\"]\n"
        "  lint_cmd: null\n"
        "STOP_IF:\n"
        "  max_changed_lines: 250\n"
        "  max_pending_reviews: 2\n"
        "```\n",
        encoding="utf-8",
    )
    parsed_yaml = load_charter(yaml_md)
    assert parsed_yaml.tier == "greenfield" and parsed_yaml.tests_are_load_bearing is False

    ws = tmp_path / "workspace.json"
    ws.write_text(json.dumps({"copilot_review": "required", "charter": _dict(TIER="client-production")}), encoding="utf-8")
    ws_charter = load_workspace_charter(ws)
    assert ws_charter is not None and ws_charter.tier == "client-production"

    repo_charter = load_charter(Path(__file__).resolve().parents[1] / "CHARTER.md")
    assert repo_charter.tier == "oss"
    assert repo_charter.tests_are_load_bearing is True
    assert repo_charter.gates.test_cmd == [".venv/bin/pytest", "-q"]
    assert ".github/workflows/**" in repo_charter.load_bearing


def test_incomplete_or_unknown_tier_charter_fails_closed(tmp_path):
    bad_dicts = (
        _dict(CHARTER_STATUS="incomplete"),
        _dict(TIER="unknown"),
        _dict(TESTS_ARE_LOAD_BEARING=1),
        _dict(LOAD_BEARING=[]),
        _dict(LOAD_BEARING=["../escape"]),
        _dict(LOAD_BEARING=["/abs/path"]),
        _dict(STOP_IF={"max_changed_lines": True, "max_pending_reviews": 0}),
        _dict(EXTRA="unexpected"),
    )
    for data in bad_dicts:
        with pytest.raises(CharterError):
            parse_charter_dict(data)

    bad_md = tmp_path / "CHARTER.md"
    bad_md.write_text("# Charter\n```yaml\nCHARTER_STATUS: incomplete\n```\n", encoding="utf-8")
    with pytest.raises(CharterError):
        load_charter(bad_md)
    with pytest.raises(CharterError):
        load_charter(tmp_path / "missing.md")


def test_load_bearing_glob_elevates_risk_to_large_and_forces_human_review():
    charter = parse_charter_dict(_dict(TIER="greenfield"))
    clean_eval = evaluate_paths(charter, ["src/app.py", "CHARTERXmd", ".github/workflows", "src/auth/9bad.py"])
    assert clean_eval.load_bearing is False
    assert clean_eval.human_diff_review is False

    hit_eval = evaluate_paths(charter, ["src/auth/login.py", "src/a/b/auth/token.py", ".github/workflows/ci.yml"])
    assert hit_eval.load_bearing is True
    assert hit_eval.matched_paths == ["src/auth/login.py", "src/a/b/auth/token.py", ".github/workflows/ci.yml"]
    assert hit_eval.gate_mode == "deep" and hit_eval.risk_tier == "large" and hit_eval.human_diff_review is True
    assert evaluate_paths(charter, ["../secret.py"]).load_bearing is True

    # Both Charter objects and raw charter dicts work in classify_risk and review_plan
    assert risk.classify_risk(manifest=[".github/workflows/ci.yml"], ac_count=1,
                              structural_signals=0, charter=_dict()) == "large"
    assert risk.review_plan("small", charter=charter, manifest=[".github/workflows/ci.yml"]) == {
        "plan_review": True, "reviewers": 2, "gate_mode": "deep", "human_diff_review": True,
    }


def test_self_modification_guard_blocks_unapproved_charter_or_policy_edits(tmp_path):
    _git_init(tmp_path)
    (tmp_path / "factory").mkdir()
    (tmp_path / "factory" / "gates.py").write_text("G = 1\n", encoding="utf-8")
    _git_commit(tmp_path, "base")

    # Initial introduction of CHARTER.md alone is allowed
    (tmp_path / "CHARTER.md").write_text("# Charter\n```yaml\n" + json.dumps(_dict()) + "\n```\n", encoding="utf-8")
    _git_commit(tmp_path, "introduce charter")
    assert check_self_modification(tmp_path, "HEAD~1")[0] is True

    # Unapproved edit to CHARTER.md OR factory/gates.py is blocked unless allow_policy_edit=True
    (tmp_path / "factory" / "gates.py").write_text("G = 2\n", encoding="utf-8")
    _git_commit(tmp_path, "edit gate")
    ok_unapproved, reason = check_self_modification(tmp_path, "HEAD~1")
    assert ok_unapproved is False and "factory/gates.py" in reason
    assert check_self_modification(tmp_path, "HEAD~1", allow_policy_edit=True)[0] is True


def test_stop_if_backpressure_refuses_when_review_queue_full():
    charter = parse_charter_dict(_dict())
    result = check_backpressure(charter, pending_review_count=4, changed_lines=401)
    assert result.passed is False and len(result.failures) == 2
    assert check_backpressure(charter, pending_review_count=3, changed_lines=400).passed is True
    assert check_backpressure(charter, True, 1).passed is False


def test_pre_review_enforces_auto_discovered_workspace_and_broken_charters(tmp_path):
    _git_init(tmp_path)
    (tmp_path / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n", encoding="utf-8")
    (tmp_path / "workspace.json").write_text(json.dumps({"charter": _dict()}), encoding="utf-8")
    (tmp_path / "app.py").write_text("VAL = 1\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_app.py").write_text("def test_v():\n    import app\n    assert app.VAL == 1\n", encoding="utf-8")
    _git_commit(tmp_path, "base")

    # Auto-discovers charter from workspace.json when CHARTER.md is absent
    (tmp_path / "app.py").write_text("VAL = 1\nEXTRA = 2\n", encoding="utf-8")
    (tmp_path / "tests" / "test_new.py").write_text("def test_v2():\n    import app\n    assert app.EXTRA == 2\n", encoding="utf-8")
    _git_commit(tmp_path, "valid slice")
    res = gates.pre_review(tmp_path, base="HEAD~1", manifest=["app.py", "tests/test_new.py"], pending_review_count=1)
    assert res.passed, res.failures
    assert res.checks["charter"] is True and res.checks["self_modification"] is True and res.checks["backpressure"] is True

    # Broken workspace.json charter fails closed in pre_review
    (tmp_path / "workspace.json").write_text(json.dumps({"charter": _dict(CHARTER_STATUS="incomplete")}), encoding="utf-8")
    _git_commit(tmp_path, "incomplete ws charter")
    bad_ws = gates.pre_review(tmp_path, base="HEAD~1", manifest=["workspace.json"], allow_policy_edit=True)
    assert not bad_ws.passed and bad_ws.checks == {"charter": False}
