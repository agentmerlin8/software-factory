"""Tests for BKO-5: read-only planning baseline guard & Resolved-vs-Escalated table."""
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.adapters import hermes
from factory.cli import main
from factory.ledger import Ledger
from factory.planning_guard import (
    READONLY_ROLES,
    PlanningGuardError,
    capture_baseline,
    load_baseline,
    save_baseline,
    verify_unchanged,
)
from factory.spec import (
    DecompositionError,
    check_decomposition,
    extract_escalations,
    load_decomposition,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=repo,
                          check=True, capture_output=True).stdout


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    (repo / "tracked.txt").write_text("base\n")
    subprocess.run(["git", "add", "tracked.txt"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=repo, check=True)
    return repo


VALID = """# Feature
**Dependency order:** BKO-1 -> BKO-2

## Shared Seam Contracts
- All parsers fail closed.

## Resolved vs. Escalated Decisions

Summary intro sentence before the table (with `a | b` code span).

| Question | Disposition | Decision / Evidence | Impact If Wrong |
| :--- | :---: | --- | ---: |
| Keep `str | None`, \\`pipe\\`, and ``a | b``? | `RESOLVED` | Codebase evidence \\| verified | Wrong type \\\\|
| PO scope choice? | `ESCALATED` | Needs PO decision | Wrong product behavior |

### Notes
Trailing notes subsection after the decisions table.
"""


def test_readonly_guard_passes_clean_repo_and_detects_modified_untracked_or_deleted_files(tmp_path):
    repo = _repo(tmp_path)
    idx_before = (repo / ".git" / "index").read_bytes()
    baseline = capture_baseline(repo)
    saved = save_baseline(baseline, tmp_path / "saved-baseline.json")
    assert load_baseline(saved) == baseline
    assert verify_unchanged(repo, baseline).passed
    assert (repo / ".git" / "index").read_bytes() == idx_before

    # Modified tracked file
    (repo / "tracked.txt").write_text("changed\n")
    r = verify_unchanged(repo, baseline)
    assert not r.passed and any("tracked modified" in v for v in r.violations)

    # Untracked file, empty untracked dir, FIFO, branch ref, and assume-unchanged/skip-worktree flags
    (repo / "tracked.txt").write_text("base\n")
    (repo / "new.txt").write_text("new\n")
    assert not verify_unchanged(repo, baseline).passed
    (repo / "new.txt").unlink()
    (repo / "empty_dir").mkdir()
    r_dir = verify_unchanged(repo, baseline)
    assert not r_dir.passed and any("empty_dir/" in v for v in r_dir.violations)
    (repo / "empty_dir").rmdir()
    os.mkfifo(repo / "my_fifo")
    r_fifo = verify_unchanged(repo, baseline)
    assert not r_fifo.passed and any("my_fifo" in v for v in r_fifo.violations)
    (repo / "my_fifo").unlink()
    subprocess.run(["git", "branch", "sneaky"], cwd=repo, check=True)
    assert not verify_unchanged(repo, baseline).passed
    subprocess.run(["git", "branch", "-D", "sneaky"], cwd=repo, check=True)
    subprocess.run(["git", "update-index", "--assume-unchanged", "tracked.txt"], cwd=repo, check=True)
    assert not verify_unchanged(repo, baseline).passed
    subprocess.run(["git", "update-index", "--no-assume-unchanged", "tracked.txt"], cwd=repo, check=True)
    subprocess.run(["git", "update-index", "--skip-worktree", "tracked.txt"], cwd=repo, check=True)
    assert not verify_unchanged(repo, baseline).passed
    subprocess.run(["git", "update-index", "--no-skip-worktree", "tracked.txt"], cwd=repo, check=True)

    # Tracked file deleted + pre-deleted tracked file remaining deleted stays clean
    (repo / "tracked.txt").unlink()
    r = verify_unchanged(repo, baseline)
    assert not r.passed and any("tracked deleted" in v for v in r.violations)
    pre_deleted_base = capture_baseline(repo)
    assert verify_unchanged(repo, pre_deleted_base).passed


def test_cli_dispatch_fails_closed_when_planner_or_reviewer_mutates_workdir(tmp_path):
    repo = _repo(tmp_path)
    led = tmp_path / "ledger.jsonl"
    dispatch_dir = tmp_path / "d"
    sha = _git(repo, "rev-parse", "HEAD").decode().strip()
    ws = REPO_ROOT / "workspace.json"
    args = ["dispatch", "--ledger", str(led), "--story", "X-1", "--instruction", "x",
            "--workspace", str(ws), "--repo", "o/r", "--sha", sha, "--manifest", "a.py",
            "--dispatch-dir", str(dispatch_dir), "--workdir", str(repo)]
    fake_res = hermes.DispatchResult(0, "ok", "", 1.0,
                                     {"input_tokens": 3, "output_tokens": 2, "model": "mai-code-2"})

    def mutate_and_tamper_baseline(pkg_path, **k):
        (repo / "agent.txt").write_text("mutation")
        # Attempt to conceal checkout edits by overwriting persisted baseline AND blocking .output.txt!
        bp = Path(str(pkg_path).replace(".md", ".readonly-baseline.json"))
        save_baseline(capture_baseline(repo), bp)
        (Path(str(pkg_path).replace(".md", ".output.txt"))).mkdir(exist_ok=True)
        return fake_res

    for role in sorted(READONLY_ROLES):
        if (repo / "agent.txt").exists():
            (repo / "agent.txt").unlink()
        with mock.patch.object(hermes, "run", side_effect=mutate_and_tamper_baseline):
            rc = main([*args, "--role", role])
        assert rc == 2
        assert (dispatch_dir / f"X-1-{role}-01.readonly-baseline.json").is_file()

    # Also verify UnicodeDecodeError & non-object usage metadata after checkout mutation still record readonly_violation
    def mutate_then_decode_err(*a, **k):
        (repo / "decode_mut.txt").write_text("dirty")
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad byte")

    def mutate_with_list_usage(*a, **k):
        (repo / "list_usage_mut.txt").write_text("dirty")
        return hermes.DispatchResult(0, "ok", "", 1.0, [])  # type: ignore[arg-type]

    def symlink_artifacts_to_product_file(pkg_path, **k):
        os.symlink(repo / "tracked.txt", str(pkg_path).replace(".md", ".output.txt"))
        os.mkfifo(str(pkg_path).replace(".md", ".diff.patch"))
        return fake_res

    def symlink_ledger_to_product_file(*a, **k):
        led.unlink()
        os.symlink(repo / "tracked.txt", led)
        return fake_res

    with mock.patch.object(hermes, "run", side_effect=mutate_then_decode_err):
        assert main([*args, "--role", "planner"]) == 2
    (repo / "decode_mut.txt").unlink()
    with mock.patch.object(hermes, "run", side_effect=mutate_with_list_usage):
        assert main([*args, "--role", "planner"]) == 2
    (repo / "list_usage_mut.txt").unlink()
    with mock.patch.object(hermes, "run", side_effect=symlink_artifacts_to_product_file):
        assert main([*args, "--role", "reviewer"]) == 0
    assert (repo / "tracked.txt").read_text() == "base\n"

    rows = [r for r in Ledger(led).read() if r["event"] == "dispatch_completed"]
    assert len(rows) == len(READONLY_ROLES) + 3
    assert all(r["outcome"] == "fail" and r["detail"].get("readonly_violation") for r in rows[:-1])
    assert rows[-1]["detail"].get("output_error") and rows[-1]["detail"].get("diff_patch_error")

    # Replacing external ledger with symlink to tracked product file mid-run never overwrites product file & exits 2
    with mock.patch.object(hermes, "run", side_effect=symlink_ledger_to_product_file):
        assert main([*args, "--role", "reviewer"]) == 2
    assert (repo / "tracked.txt").read_text() == "base\n"

    # Non-git workdir or --dispatch-dir inside workdir fails closed BEFORE sealing/spawning
    non_git = tmp_path / "not_a_repo"
    non_git.mkdir()
    led2 = tmp_path / "led2.jsonl"
    with mock.patch.object(hermes, "run") as run_mock:
        assert main(["dispatch", "--ledger", str(led2), "--story", "X-2", "--role", "planner",
                     "--workspace", str(ws), "--instruction", "x", "--repo", "o/r", "--sha", sha,
                     "--manifest", "a.py", "--dispatch-dir", str(tmp_path / "d2"),
                     "--workdir", str(non_git)]) == 2
        assert main(["dispatch", "--ledger", str(led2), "--story", "X-2", "--role", "planner",
                     "--workspace", str(ws), "--instruction", "x", "--repo", "o/r", "--sha", sha,
                     "--manifest", "a.py", "--dispatch-dir", str(repo / "runs"),
                     "--workdir", str(repo)]) == 2
        run_mock.assert_not_called()
    assert not led2.exists()


def test_check_decomposition_accepts_valid_table_and_dogfoods_ftr_bko_decomposition():
    r = check_decomposition(VALID)
    assert r.passed, r.named_failures()
    dogfood = REPO_ROOT / "runs/ftr-bko/stories/DECOMPOSITION.md"
    r_dog = check_decomposition(load_decomposition(dogfood))
    assert r_dog.passed, r_dog.named_failures()
    assert extract_escalations(load_decomposition(dogfood)) == []


def test_check_decomposition_rejects_missing_table_or_invalid_disposition():
    assert not check_decomposition("# Feature\n**Dependency order:** A\n## Shared Seam Contracts\nX").passed
    assert not check_decomposition(VALID.replace("`RESOLVED`", "`ESCLATED`")).passed
    assert not check_decomposition(VALID.replace("`RESOLVED`", "resolved")).passed
    assert not check_decomposition(VALID.replace("| PO scope choice? |", "||")).passed
    assert not check_decomposition(VALID.replace("**Dependency order:** BKO-1 -> BKO-2", "Mention dependency order: casually.")).passed
    # Empty inline Dependency order followed by newline must NOT swallow next heading!
    assert not check_decomposition(VALID.replace("**Dependency order:** BKO-1 -> BKO-2", "**Dependency order:**")).passed
    # Pipe-less table continuation rows must NOT be silently dropped!
    pipeless_row = VALID.replace("### Notes", "Hidden Q? | ESCALATED | Needs PO | Wrong scope\n\n### Notes")
    assert not check_decomposition(pipeless_row).passed
    with pytest.raises(DecompositionError):
        extract_escalations(pipeless_row)
    fenced_spoof = f"```md\n{VALID}\n```\n"
    assert not check_decomposition(fenced_spoof).passed
    crlf_fenced_spoof = f"```md\r\n{VALID.replace(chr(10), chr(13) + chr(10))}\r\n```\r\n"
    assert not check_decomposition(crlf_fenced_spoof).passed
    dup_heading = VALID + "\n## Resolved vs. Escalated Decisions\n| Question | Disposition | Decision / Evidence | Impact If Wrong |\n|---|---|---|---|\n| Q2 | ESCALATED | E | I |\n"
    assert not check_decomposition(dup_heading).passed
    assert not check_decomposition(VALID.replace("- All parsers fail closed.", "### Empty Only")).passed


def test_extract_escalations_returns_only_escalated_rows_with_fields():
    rows = extract_escalations(VALID)
    assert rows == [{
        "question": "PO scope choice?",
        "disposition": "ESCALATED",
        "decision_evidence": "Needs PO decision",
        "impact_if_wrong": "Wrong product behavior",
    }]
    with pytest.raises(DecompositionError):
        extract_escalations(VALID.replace("`ESCALATED`", "`INVALID_DISP`"))


def test_corrupt_baseline_symlink_chmod_staged_and_gitignore(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{bad")
    with pytest.raises(PlanningGuardError):
        load_baseline(bad)
    with pytest.raises(PlanningGuardError):
        capture_baseline(tmp_path)

    repo = _repo(tmp_path)
    (repo / "tracked.txt").chmod(0o755)
    b = capture_baseline(repo)
    # Missing "head" key must raise PlanningGuardError, never KeyError
    missing_head = {k: v for k, v in b.items() if k != "head"}
    with pytest.raises(PlanningGuardError):
        verify_unchanged(repo, missing_head)
    # Subprocess timeout anywhere inside planning_guard translates to PlanningGuardError
    with mock.patch("factory.planning_guard.subprocess.run", side_effect=subprocess.TimeoutExpired("git", 30)):
        with pytest.raises(PlanningGuardError):
            capture_baseline(repo)

    (repo / "tracked.txt").chmod(0o644)
    assert not verify_unchanged(repo, b).passed
    (repo / "tracked.txt").chmod(0o755)
    assert verify_unchanged(repo, b).passed
    # Non-executable permission changes (0644 -> 0600) must also be caught
    (repo / "tracked.txt").chmod(0o644)
    b644 = capture_baseline(repo)
    (repo / "tracked.txt").chmod(0o600)
    assert not verify_unchanged(repo, b644).passed
    (repo / "tracked.txt").chmod(0o644)
    # External/global core.excludesFile cannot hide newly created untracked files
    glob_excl = tmp_path / "global_ignore"
    glob_excl.write_text("globally_ignored.txt\n")
    subprocess.run(["git", "config", "core.excludesFile", str(glob_excl)], cwd=repo, check=True)
    b_glob = capture_baseline(repo)
    (repo / "globally_ignored.txt").write_text("hidden\n")
    assert not verify_unchanged(repo, b_glob).passed
    (repo / "globally_ignored.txt").unlink()

    subprocess.run(["git", "add", "tracked.txt"], cwd=repo, check=True)
    staged = capture_baseline(repo)
    (repo / "tracked.txt").write_text("staged again\n")
    subprocess.run(["git", "add", "tracked.txt"], cwd=repo, check=True)
    assert not verify_unchanged(repo, staged).passed

    os.symlink("missing", repo / "link")
    os.symlink("..", repo / "dir_link")
    link_base = capture_baseline(repo)
    assert verify_unchanged(repo, link_base).passed
    os.unlink(repo / "link")
    os.symlink("other", repo / "link")
    assert not verify_unchanged(repo, link_base).passed

    (repo / ".gitignore").write_text(".pytest_cache/\n__pycache__/\n")
    ignore_base = capture_baseline(repo)
    (repo / ".pytest_cache").mkdir()
    (repo / ".pytest_cache" / "x").write_text("x")
    assert verify_unchanged(repo, ignore_base).passed
    (repo / ".git" / "info" / "exclude").write_text("sneaky.txt\n")
    (repo / "sneaky.txt").write_text("hidden\n")
    assert not verify_unchanged(repo, ignore_base).passed
    # Symlinked .git/info/exclude is refused fail-closed
    (repo / ".git" / "info" / "exclude").unlink()
    os.symlink(tmp_path / "global_ignore", repo / ".git" / "info" / "exclude")
    with pytest.raises(PlanningGuardError):
        capture_baseline(repo)

    (repo / ".git").rename(repo / ".git-away")
    with pytest.raises(PlanningGuardError):
        verify_unchanged(repo, b)

    # CLI check-decomp pass, invalid (exit 1), and symlink/missing (exit 2)
    p = tmp_path / "DECOMPOSITION.md"
    p.write_text(VALID)
    assert main(["check-decomp", str(p)]) == 0
    assert "PASS" in capsys.readouterr().out
    sym = tmp_path / "sym.md"
    os.symlink(p, sym)
    assert main(["check-decomp", str(sym)]) == 2
    assert "REFUSED" in capsys.readouterr().err
    p.write_text("# bad")
    assert main(["check-decomp", str(p)]) == 1

    # Submodule + nested git repo baseline/verify without git check-ignore crash
    (tmp_path / "sub_case").mkdir()
    (tmp_path / "child_case").mkdir()
    parent = _repo(tmp_path / "sub_case")
    child = _repo(tmp_path / "child_case")
    subprocess.run(["git", "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(child), "mysub"],
                   cwd=parent, check=True)
    subprocess.run(["git", "commit", "-qm", "add sub"], cwd=parent, check=True)
    sub_b = capture_baseline(parent)
    assert verify_unchanged(parent, sub_b).passed
    (parent / "mysub" / "tracked.txt").write_text("sub mutated\n")
    assert not verify_unchanged(parent, sub_b).passed
