import json
import subprocess
from pathlib import Path
import sys
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.adapters.hermes import AdapterError, build_command
from factory.adapters import hermes
from factory.cli import main
from factory.execution import _capture_diff_patch
from factory.ledger import Ledger
from factory.policy import PolicyError, WorkspacePolicy, load_policy


def test_resolve_route_returns_configured_provider_and_model_per_role():
    policy = load_policy(Path(__file__).resolve().parents[1] / "workspace.json")
    expected = {
        "intake": ("custom:alibaba-token-plan", "deepseek-v4.1-flash"),
        "decomposer": ("custom:alibaba-token-plan", "qwen3.8-max"),
        "planner": ("custom:alibaba-token-plan", "qwen3.8-max"),
        "plan_reviewer": ("custom:alibaba-token-plan", "glm-5.3"),
        "coder": ("custom:alibaba-token-plan", "deepseek-v4.1-flash"),
        "reviewer": ("custom:alibaba-token-plan", "glm-5.3"),
    }
    for role, (prov, mod) in expected.items():
        r = policy.resolve_route(role)
        assert (r.provider, r.model) == (prov, mod)
    explicit = policy.resolve_route("coder", cli_model="qwen3.8-flash",
                                    cli_provider="custom:alibaba-token-plan")
    assert explicit.provider == "custom:alibaba-token-plan" and explicit.model == "qwen3.8-flash"
    prov_only = policy.resolve_route("coder", cli_provider="custom:alibaba-token-plan")
    assert prov_only.provider == "custom:alibaba-token-plan" and prov_only.model == "deepseek-v4.1-flash"
    # The live policy bans Copilot and refuses model-only routes (they would
    # inherit the process default provider) — see tests/test_provider_policy.py.
    with pytest.raises(PolicyError):
        policy.resolve_route("coder", cli_model="local-qwen")
    with pytest.raises(PolicyError):
        policy.resolve_route("coder", cli_provider="copilot")


def test_resolve_route_fails_closed_on_unrouted_role_or_malformed_entry():
    with pytest.raises(PolicyError):
        WorkspacePolicy(routing={"coder": {"model": "ok"}}).resolve_route("reviewer")
    for bad in (None, "", " has space", "-flag", 3, True):
        with pytest.raises(PolicyError):
            WorkspacePolicy(routing={"coder": {"model": bad}})
    with pytest.raises(PolicyError):
        WorkspacePolicy(routing={"coder": {"model": "ok", "extra": 1}})
    with pytest.raises(PolicyError):
        WorkspacePolicy(routing={"unknown": {"model": "ok"}})


def test_hermes_build_command_includes_provider_flag_when_configured(tmp_path):
    cmd = build_command("prompt", "mai-code-2", tmp_path,
                        tmp_path / "usage.json", provider="copilot")
    assert cmd.index("--provider") < cmd.index("-m")
    assert cmd[cmd.index("--provider") + 1] == "copilot"
    plain = build_command("prompt", "m", tmp_path, tmp_path / "u.json")
    assert "--provider" not in plain
    with pytest.raises(AdapterError):
        build_command("prompt", "-bad", tmp_path, tmp_path / "u.json")


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True).stdout


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    (repo / "tracked.txt").write_text("base\n")
    subprocess.run(["git", "add", "tracked.txt"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=repo, check=True)
    return repo


def test_cli_dispatch_uses_workspace_routing_and_writes_stage_diff_patch(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    base = _git(repo, "rev-parse", "HEAD").decode().strip()
    ledger = tmp_path / "ledger.jsonl"
    dispatch = tmp_path / "dispatch"
    fake = hermes.DispatchResult(0, "done", "", 1.25,
                                {"input_tokens": 10, "output_tokens": 5,
                                 "estimated_cost_usd": 0.02, "model": "glm-5.3"})
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    with mock.patch.object(hermes, "run", return_value=fake) as run:
        rc = main(["dispatch", "--ledger", str(ledger), "--story", "BKO-4",
                   "--role", "reviewer", "--instruction", "review", "--repo", "o/r",
                   "--sha", base, "--manifest", "workspace.json", "--dispatch-dir", str(dispatch),
                   "--workdir", str(repo)])
    assert rc == 0
    called = run.call_args
    assert called.kwargs["model"] == "glm-5.3"
    assert called.kwargs["provider"] == "custom:alibaba-token-plan"
    patch = dispatch / "BKO-4-reviewer-01.diff.patch"
    assert patch.exists() and patch.stat().st_size == 0
    rows = Ledger(ledger).read()
    assert rows[0]["model"] == "glm-5.3"
    assert rows[0]["detail"]["provider"] == "custom:alibaba-token-plan"
    assert rows[-1]["detail"]["diff_patch_bytes"] == 0


def test_cli_dispatch_preserves_usage_harvest_when_diff_patch_capture_fails(tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    dispatch = tmp_path / "dispatch"
    fake = hermes.DispatchResult(0, "done", "", 2.0,
                                {"input_tokens": 20, "output_tokens": 8,
                                 "estimated_cost_usd": 0.03, "model": "mai-code-2-flash"})
    monkeypatch.chdir(Path(__file__).resolve().parents[1])
    with mock.patch.object(hermes, "run", return_value=fake):
        rc = main(["dispatch", "--ledger", str(ledger), "--story", "BKO-4",
                   "--role", "coder", "--instruction", "code", "--repo", "o/r",
                   "--sha", "deadbeef", "--manifest", "factory/policy.py",
                   "--dispatch-dir", str(dispatch), "--workdir", str(tmp_path)])
    assert rc == 0
    completed = Ledger(ledger).read()[-1]
    assert completed["tokens"] == {"in": 20, "out": 8}
    assert completed["cost_usd"] == 0.03
    assert "diff_patch_error" in completed["detail"]


def test_strict_policy_edges(tmp_path):
    dup = tmp_path / "dup.json"
    dup.write_text('{"routing":{},"routing":{}}')
    with pytest.raises(PolicyError):
        load_policy(dup)
    nan = tmp_path / "nan.json"
    nan.write_text('{"routing": {}, "x": NaN}')
    with pytest.raises(PolicyError):
        load_policy(nan)
    null = tmp_path / "null.json"
    null.write_text('{"routing": null}')
    with pytest.raises(PolicyError):
        load_policy(null)
    missing = tmp_path / "missing.json"
    with pytest.raises(PolicyError):
        load_policy(missing, must_exist=True)
    overflow = tmp_path / "overflow.json"
    overflow.write_text('{"routing": {"coder": {"model": "m"}}, "x": 1e500}')
    with pytest.raises(PolicyError):
        load_policy(overflow)


def test_diff_patch_committed_tracked_untracked_and_clean(tmp_path):
    repo = _repo(tmp_path)
    base = _git(repo, "rev-parse", "HEAD").decode().strip()
    # 1. Committed change (<sha>..HEAD)
    (repo / "tracked.txt").write_text("committed\n")
    subprocess.run(["git", "commit", "-qam", "c1"], cwd=repo, check=True)
    committed_patch = tmp_path / "committed.patch"
    assert b"+committed\n" in _capture_diff_patch(repo, base, committed_patch)
    # 2. Uncommitted tracked + untracked fallback
    (repo / "tracked.txt").write_text("changed\n")
    (repo / "new.txt").write_text("new\n")
    patch = tmp_path / "bundle.patch"
    result = _capture_diff_patch(repo, base, patch)
    assert b"changed" in result and b"new.txt" in result
    # 3. Clean repo -> 0-byte patch
    clean_base = tmp_path / "clean"
    clean_base.mkdir()
    clean = _repo(clean_base)
    clean_patch = tmp_path / "clean.patch"
    clean_head = _git(clean, "rev-parse", "HEAD").decode().strip()
    assert _capture_diff_patch(clean, clean_head, clean_patch) == b""


def test_cli_fail_closed_before_spawn_and_spawn_error_terminal_event(tmp_path):
    bad_ws = tmp_path / "bad.json"
    bad_ws.write_text("{broken")
    partial_ws = tmp_path / "partial.json"
    partial_ws.write_text(json.dumps({"routing": {"coder": {"provider": "copilot", "model": "mai-code-2-flash"}}}))
    led = tmp_path / "l.jsonl"
    base_args = ["dispatch", "--ledger", str(led), "--story", "BKO-4",
                 "--instruction", "x", "--repo", "o/r", "--sha", "a" * 40,
                 "--manifest", "a.py", "--dispatch-dir", str(tmp_path / "d"),
                 "--workdir", str(tmp_path)]
    with mock.patch.object(hermes, "run") as run_mock:
        assert main([*base_args, "--role", "coder", "--workspace", str(bad_ws)]) == 2
        assert main([*base_args, "--role", "reviewer", "--workspace", str(partial_ws)]) == 2
        assert main([*base_args, "--role", "coder", "--workspace", str(partial_ws), "--input", "bad_input"]) == 2
        run_mock.assert_not_called()
    assert not led.exists()
    with mock.patch.object(hermes, "run", side_effect=AdapterError("spawn boom")):
        assert main([*base_args, "--role", "coder", "--workspace", str(partial_ws)]) == 2
    rows = Ledger(led).read()
    assert [r["event"] for r in rows] == ["dispatch_sealed", "dispatch_started", "dispatch_completed"]
    assert rows[-1]["outcome"] == "fail" and "spawn boom" in rows[-1]["detail"]["error"]


def test_diff_patch_subdir_workdir_and_untracked_symlinks_roundtrip(tmp_path):
    import os
    repo = _repo(tmp_path)
    (repo / "src").mkdir()
    (repo / "src" / "mod.txt").write_text("v1\n")
    subprocess.run(["git", "add", "src/mod.txt"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add src"], cwd=repo, check=True)
    base = _git(repo, "rev-parse", "HEAD").decode().strip()

    # Mutate inside subdir `src`: tracked edit, untracked file, dangling symlink, directory symlink
    (repo / "src" / "mod.txt").write_text("v2\n")
    (repo / "src" / "new.txt").write_text("added\n")
    os.symlink("/nonexistent/target", repo / "src" / "dangling_link")
    os.symlink("..", repo / "src" / "dir_link")
    idx_before = (repo / ".git" / "index").read_bytes()

    patch_path = tmp_path / "subdir_and_links.patch"
    patch_bytes = _capture_diff_patch(repo / "src", base, patch_path)
    assert (repo / ".git" / "index").read_bytes() == idx_before
    assert b"b/src/new.txt" in patch_bytes
    assert b"b/src/dangling_link" in patch_bytes
    assert b"b/src/dir_link" in patch_bytes

    # Apply bundle from repository root on a clean clone @ base
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(repo), str(clone)], check=True)
    subprocess.run(["git", "apply", "--binary"], cwd=clone, input=patch_bytes, check=True)
    assert (clone / "src" / "mod.txt").read_text() == "v2\n"
    assert (clone / "src" / "new.txt").read_text() == "added\n"
    assert (clone / "src" / "dangling_link").is_symlink() and os.readlink(clone / "src" / "dangling_link") == "/nonexistent/target"
    assert (clone / "src" / "dir_link").is_symlink() and os.readlink(clone / "src" / "dir_link") == ".."


def test_diff_patch_disables_textconv_for_committed_and_working_tree_binaries(tmp_path):
    repo = _repo(tmp_path)
    (repo / ".gitattributes").write_text("*.bin diff=conv\n")
    subprocess.run(["git", "config", "diff.conv.textconv", "echo CONVERTED"], cwd=repo, check=True)
    subprocess.run(["git", "add", ".gitattributes"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "gitattributes"], cwd=repo, check=True)
    base = _git(repo, "rev-parse", "HEAD").decode().strip()

    # Committed binary must remain GIT binary patch, never textconv output
    (repo / "committed.bin").write_bytes(b"\x00raw\xff")
    subprocess.run(["git", "add", "committed.bin"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "add bin"], cwd=repo, check=True)
    c_patch = _capture_diff_patch(repo, base, tmp_path / "c.patch")
    assert b"GIT binary patch" in c_patch and b"CONVERTED" not in c_patch

    # Working-tree binary must also remain GIT binary patch and apply cleanly
    (repo / "wt.bin").write_bytes(b"\x00wt\xfe")
    w_patch = _capture_diff_patch(repo, base, tmp_path / "w.patch")
    assert b"CONVERTED" not in w_patch
    clone = tmp_path / "clone_bin"
    subprocess.run(["git", "clone", "-q", str(repo), str(clone)], check=True)
    subprocess.run(["git", "checkout", "-q", base], cwd=clone, check=True)
    subprocess.run(["git", "apply", "--binary"], cwd=clone, input=w_patch, check=True)
    assert (clone / "committed.bin").read_bytes() == b"\x00raw\xff"
    assert (clone / "wt.bin").read_bytes() == b"\x00wt\xfe"
