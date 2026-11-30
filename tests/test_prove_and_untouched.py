import subprocess
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import gates
from factory.mutation import check_untouched_tests, prove_new_tests


def _git(repo, *args, check=True):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True,
                          text=True, check=check)


def _init(repo):
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")


def _commit(repo, msg="commit"):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg)


def test_prove_new_tests_passes_when_reverted_impl_turns_new_test_red(tmp_path):
    _init(tmp_path)
    (tmp_path / "impl.py").write_text("VALUE = 1\n")
    _commit(tmp_path, "base")
    (tmp_path / "tests").mkdir()
    (tmp_path / "impl.py").write_text("VALUE = 2\n")
    (tmp_path / "tests" / "test_impl.py").write_text(
        "def test_value():\n    from impl import VALUE\n    assert VALUE == 2\n")
    _commit(tmp_path, "fixed")

    result = prove_new_tests(tmp_path, "HEAD~1",
                             [sys.executable, "-m", "pytest", "-q"])
    assert result.verdict == "verified"
    assert result.mutant_failed and result.fixed_passed


def test_prove_new_tests_fails_when_new_test_passes_without_impl(tmp_path):
    _init(tmp_path)
    (tmp_path / "impl.py").write_text("VALUE = 1\n")
    _commit(tmp_path, "base")
    (tmp_path / "tests").mkdir()
    (tmp_path / "impl.py").write_text("VALUE = 2\n")
    (tmp_path / "tests" / "test_impl.py").write_text(
        "def test_tautology():\n    assert True\n")
    _commit(tmp_path, "fixed")

    result = prove_new_tests(tmp_path, "HEAD~1",
                             [sys.executable, "-m", "pytest", "-q"])
    assert result.verdict == "test-passed-without-fix"
    assert not result.ok


def test_prove_new_tests_restores_working_tree_on_failure_and_refuses_dirty_tree(tmp_path):
    _init(tmp_path)
    (tmp_path / "impl.py").write_text("VALUE = 1\n")
    _commit(tmp_path, "base")
    (tmp_path / "tests").mkdir()
    (tmp_path / "impl.py").write_text("VALUE = 2\n")
    (tmp_path / "tests" / "test_impl.py").write_text("raise RuntimeError('no run')\n")
    _commit(tmp_path, "fixed")

    result = prove_new_tests(tmp_path, "HEAD~1",
                             [sys.executable, "-c",
                              "s=open('impl.py').read(); "
                              "(open('impl.py','w').write('SCRIBBLE\\n') if 'VALUE = 1' in s else None); "
                              "raise SystemExit(3 if 'VALUE = 1' in s else 0)"],
                             timeout_s=5)
    assert result.verdict == "verified"
    assert (tmp_path / "impl.py").read_text() == "VALUE = 2\n"
    assert not _git(tmp_path, "diff", "--quiet", check=False).returncode

    (tmp_path / "impl.py").write_text("DIRTY\n")
    dirty = prove_new_tests(tmp_path, "HEAD~1",
                            [sys.executable, "-m", "pytest", "-q"])
    assert dirty.verdict == "misconfigured"
    assert "working tree is not clean" in dirty.detail


def test_untouched_tests_blocks_modified_existing_test_and_allows_new_test_file(tmp_path):
    _init(tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_old.py").write_text("def test_old(): assert True\n")
    _commit(tmp_path, "base")
    (tmp_path / "tests" / "test_old.py").write_text("def test_old(): assert False\n")
    _commit(tmp_path, "modified")

    ok, detail = check_untouched_tests(tmp_path, "HEAD~1")
    assert not ok
    ok, detail = check_untouched_tests(tmp_path, "HEAD~1", allow_existing_test_edits=True)
    assert ok

    _git(tmp_path, "reset", "--hard", "HEAD~1")
    (tmp_path / "tests" / "test_new.py").write_text("def test_new(): assert True\n")
    _commit(tmp_path, "new test")
    ok, detail = check_untouched_tests(tmp_path, "HEAD~1")
    assert ok, detail

    _git(tmp_path, "mv", "tests/test_old.py", "tests/old_test.py")
    _commit(tmp_path, "rename test")
    ok, detail = check_untouched_tests(tmp_path, "HEAD~1")
    assert not ok


def test_pre_review_runs_configurable_pytest_cmd_and_wired_proof_gates(tmp_path):
    _init(tmp_path)
    (tmp_path / "a.txt").write_text("base\n")
    _commit(tmp_path, "base")
    (tmp_path / "a.txt").write_text("fixed\n")
    _commit(tmp_path, "fixed")

    with mock.patch.object(gates, "check_build", return_value=(True, "")) as build, \
         mock.patch.object(gates, "check_tests", return_value=(True, "")) as tests, \
         mock.patch.object(gates, "check_untouched_tests", return_value=(True, "")) as untouched, \
         mock.patch.object(gates, "prove_new_tests", return_value=mock.Mock(ok=True)) as prove:
        result = gates.pre_review(tmp_path, base="HEAD~1", manifest=["a.txt"],
                                  build_cmd=["make", "build"],
                                  test_cmd=[sys.executable, "-m", "pytest", "-q"])

    build.assert_called_once_with(tmp_path, ["make", "build"])
    tests.assert_called_once_with(tmp_path, None, [sys.executable, "-m", "pytest", "-q"])
    untouched.assert_called_once()
    prove.assert_called_once()
    assert "untouched_tests" in result.checks
    assert "prove_tests" in result.checks


def test_flag_injection_timeout_and_broken_command_fail_closed(tmp_path):
    _init(tmp_path)
    (tmp_path / "impl.py").write_text("VALUE = 1\n")
    _commit(tmp_path, "base")

    bad = prove_new_tests(tmp_path, "-bad")
    assert bad.verdict == "misconfigured"
    assert bad.detail == "misconfigured: invalid base ref"

    (tmp_path / "impl.py").write_text("VALUE = 2\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_impl.py").write_text("def test_ok(): assert True\n")
    _commit(tmp_path, "fixed")

    timed = prove_new_tests(tmp_path, "HEAD~1",
                            [sys.executable, "-c", "import time; time.sleep(5)"], timeout_s=1)
    assert timed.verdict == "inconclusive"
    assert "timeout" in timed.detail

    broken = prove_new_tests(tmp_path, "HEAD~1", ["definitely-not-a-command"])
    assert broken.verdict == "misconfigured"


def test_added_deleted_renamed_product_files_and_untracked_tree_restoration(tmp_path):
    _init(tmp_path)
    (tmp_path / "old_mod.py").write_text("OLD = 1\n")
    (tmp_path / "move_me.py").write_text("MOVED = 1\n")
    _commit(tmp_path, "base")

    # Commit deletes old_mod.py, renames move_me.py -> moved.py, adds new_mod.py, and adds test
    (tmp_path / "old_mod.py").unlink()
    _git(tmp_path, "mv", "move_me.py", "moved.py")
    (tmp_path / "moved.py").write_text("MOVED = 2\n")
    (tmp_path / "new_mod.py").write_text("NEW = 42\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_changes.py").write_text(
        "from pathlib import Path\n"
        "def test_all():\n"
        "    assert not Path('old_mod.py').exists()\n"
        "    from moved import MOVED\n"
        "    from new_mod import NEW\n"
        "    assert MOVED == 2 and NEW == 42\n"
    )
    _commit(tmp_path, "changes")

    # Test command scribbles on recreated old_mod.py, creates colliding new_mod.py, and drops untracked junk
    scribble_cmd = [
        sys.executable, "-c",
        "from pathlib import Path; "
        "reverted = Path('old_mod.py').exists(); "
        "(Path('old_mod.py').write_text('JUNK\\n') if reverted else None); "
        "(Path('new_mod.py').write_text('JUNK\\n') if reverted else None); "
        "Path('stray.tmp').write_text('x'); "
        "raise SystemExit(1 if reverted else 0)"
    ]
    res = prove_new_tests(tmp_path, "HEAD~1", scribble_cmd)
    assert res.verdict == "verified"
    assert not (tmp_path / "old_mod.py").exists()
    assert not (tmp_path / "stray.tmp").exists()
    assert (tmp_path / "new_mod.py").read_text() == "NEW = 42\n"
    assert _git(tmp_path, "status", "--porcelain").stdout == ""

    # Pre-existing untracked file is refused cleanly without deleting it
    (tmp_path / "user_untracked.py").write_text("keep\n")
    untracked_res = prove_new_tests(tmp_path, "HEAD~1", [sys.executable, "-m", "pytest", "-q"])
    assert untracked_res.verdict == "misconfigured"
    assert (tmp_path / "user_untracked.py").read_text() == "keep\n"
