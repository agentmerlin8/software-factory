"""FRC-1 (CAT-1 001-baseline): pr_size must not false-pass on a dirty tree.

The gate diffed base..HEAD; with uncommitted work the diff was EMPTY and
pr_size reported true while real product churn was ~613 vs the 400 cap.
A silent true on an empty diff is the worst option: measure the working
tree (like execution._capture_diff_patch) or refuse — never false-pass.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.pr_size import check_repo, diff_stats


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    (repo / "src").mkdir()
    (repo / "src" / "App.tsx").write_text("export const x = 1;\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    return repo


def test_dirty_tree_over_budget_is_measured_not_false_passed(tmp_path):
    """The exact 001-baseline shape: 500 uncommitted product lines must FAIL."""
    repo = _make_repo(tmp_path)
    (repo / "src" / "App.tsx").write_text(
        "export const x = 1;\n" + "".join(f"const l{i} = {i};\n" for i in range(500)))
    b = check_repo(repo, "HEAD")
    assert not b.passed, "dirty over-budget tree must not false-pass"
    assert "review budget" in b.named_failures()


def test_dirty_tree_under_budget_passes(tmp_path):
    repo = _make_repo(tmp_path)
    (repo / "src" / "App.tsx").write_text("export const x = 2;\n")
    b = check_repo(repo, "HEAD")
    assert b.passed, b.named_failures()


def test_untracked_product_files_count_toward_budget(tmp_path):
    repo = _make_repo(tmp_path)
    (repo / "src" / "Big.tsx").write_text("".join(f"const l{i} = {i};\n" for i in range(500)))
    b = check_repo(repo, "HEAD")
    assert not b.passed, "untracked new product file must count"


def test_clean_tree_behavior_unchanged(tmp_path):
    repo = _make_repo(tmp_path)
    (repo / "src" / "App.tsx").write_text(
        "export const x = 1;\n" + "".join(f"const l{i} = {i};\n" for i in range(500)))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "big")
    b = check_repo(repo, "HEAD~1")
    assert not b.passed
    assert "review budget" in b.named_failures()


def test_dirty_tree_test_churn_still_counted_separately(tmp_path):
    repo = _make_repo(tmp_path)
    (repo / "src" / "App.tsx").write_text("export const x = 2;\n")
    (repo / "src" / "App.test.tsx").write_text(
        "".join(f"test('t{i}', () => {{}});\n" for i in range(600)))
    b = check_repo(repo, "HEAD")
    assert b.passed, b.named_failures()
    assert b.tests >= 600
