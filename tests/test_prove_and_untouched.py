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

    scribble_script = (
        "s=open('impl.py').read(); "
        "(open('impl.py','w').write('SCRIBBLE\\n') if 'VALUE = 1' in s else None); "
        "raise SystemExit(3 if 'VALUE = 1' in s else 0)"
    )
    result = prove_new_tests(tmp_path, "HEAD~1",
                             [sys.executable, "-c", scribble_script],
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
    scribble_all = (
        "from pathlib import Path; "
        "reverted = Path('old_mod.py').exists(); "
        "(Path('old_mod.py').write_text('JUNK\\n') if reverted else None); "
        "(Path('new_mod.py').write_text('JUNK\\n') if reverted else None); "
        "Path('stray.tmp').write_text('x'); "
        "raise SystemExit(1 if reverted else 0)"
    )
    scribble_cmd = [sys.executable, "-c", scribble_all]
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


def test_copilot_round1_edge_cases(tmp_path):
    import py_compile

    # 1. Missing workdir fails closed without raising FileNotFoundError (4733909696)
    missing_dir = tmp_path / "does_not_exist"
    u_ok, u_msg = check_untouched_tests(missing_dir, "HEAD~1")
    assert not u_ok and "misconfigured" in u_msg
    p_missing = prove_new_tests(missing_dir, "HEAD~1")
    assert p_missing.verdict == "misconfigured"

    # 2. Docs/config-only change alongside test skips cleanly (4733909737)
    doc_repo = tmp_path / "doc_repo"
    doc_repo.mkdir()
    _init(doc_repo)
    (doc_repo / "README.md").write_text("v1\n")
    _commit(doc_repo, "base")
    (doc_repo / "README.md").write_text("v2\n")
    (doc_repo / "tests").mkdir()
    (doc_repo / "tests" / "test_doc.py").write_text("def test_readme(): assert True\n")
    _commit(doc_repo, "docs only")
    doc_res = prove_new_tests(doc_repo, "HEAD~1", [sys.executable, "-m", "pytest", "-q"])
    assert doc_res.verdict == "verified" and "skipped" in doc_res.detail

    # 3. Non-runnable testdata.json + multi-test partial command + equal-size stale .pyc + ignored preservation
    repo = tmp_path / "full_repo"
    repo.mkdir()
    _init(repo)
    (repo / ".gitignore").write_text(".venv/\n.env\nbuild.log\n__pycache__/\n")
    (repo / "impl.py").write_text("VAL = 'A'\n")
    _commit(repo, "base")

    (repo / "impl.py").write_text("VAL = 'B'\n")  # exact equal byte size to 'A'!
    (repo / "tests").mkdir()
    (repo / "tests" / "testdata.json").write_text('{"expected": "B"}\n')
    (repo / "tests" / "test_a.py").write_text("def test_a(): assert True\n")
    (repo / "tests" / "test_b.py").write_text(
        "import json\nfrom pathlib import Path\nimport impl\n"
        "def test_b():\n"
        "    exp = json.loads(Path('tests/testdata.json').read_text())['expected']\n"
        "    assert impl.VAL == exp\n"
    )
    _commit(repo, "feat")

    # Pre-populate .venv/__pycache__, pre-existing ignored .env, AND pre-compiled fixed-HEAD .pyc!
    venv_cache = repo / ".venv" / "pkg" / "__pycache__"
    venv_cache.mkdir(parents=True)
    (venv_cache / "keep.pyc").write_bytes(b"venv-bytecode")
    (repo / ".env").write_text("SECRET=preserve\n")
    py_compile.compile(str(repo / "impl.py"))

    # Pass partial test_cmd naming ONLY test_a.py -> prove_new_tests must also append test_b.py (skipping testdata.json!)
    script_wrap = (
        "from pathlib import Path; import pytest, sys; "
        "Path('.env').write_text('OVERWRITTEN\\n'); "
        "Path('build.log').write_text('noise\\n'); "
        "raise SystemExit(pytest.main(['-q', *sys.argv[1:]]))"
    )
    proved = prove_new_tests(repo, "HEAD~1", [sys.executable, "-c", script_wrap, "tests/test_a.py"])
    assert proved.verdict == "verified", proved.detail
    assert (venv_cache / "keep.pyc").read_bytes() == b"venv-bytecode"
    assert (repo / ".env").read_text() == "SECRET=preserve\n"
    assert not (repo / "build.log").exists()

    # 4. Failed tree recovery (e.g. .git/index.lock blocking reset after scribble) returns inconclusive (4733909670)
    lock_script = (
        "from pathlib import Path; "
        "Path('impl.py').write_text('CORRUPTED\\n'); "
        "Path('.git/index.lock').write_text('locked'); "
        "raise SystemExit(1)"
    )
    locked = prove_new_tests(repo, "HEAD~1", [sys.executable, "-c", lock_script])
    (repo / ".git" / "index.lock").unlink(missing_ok=True)
    assert locked.verdict == "inconclusive"
    assert "restoration failed" in locked.detail


def test_copilot_round2_scoping_symlink_pgid_and_large_ignored_snapshot(tmp_path):
    # 1. Pre-existing `tests` directory selector in test_cmd must NOT mask a tautological new test (4733967805)
    repo = tmp_path / "scope_repo"
    repo.mkdir()
    _init(repo)
    (repo / ".gitignore").write_text("big.bin\n__pycache__/\n")
    (repo / "impl.py").write_text("VAL = 1\n")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_existing.py").write_text(
        "import impl\ndef test_existing():\n    assert impl.VAL == 2\n"
    )
    _commit(repo, "base")

    # Symlink outside repo to ensure mtime step-back never touches external target (4733967849)
    ext_target = tmp_path / "external.py"
    ext_target.write_text("EXT = 1\n")
    orig_ext_mtime = ext_target.stat().st_mtime_ns

    (repo / "impl.py").write_text("VAL = 2\n")
    (repo / "link_mod.py").symlink_to(ext_target)
    (repo / "tests" / "test_taut.py").write_text("def test_taut(): assert True\n")
    _commit(repo, "tautological new test")

    # >2MB ignored file preserved via disk snapshot (4733967835)
    big_bytes = b"Z" * 2_100_000
    (repo / "big.bin").write_bytes(big_bytes)

    # Even though `tests` is in test_cmd (and test_existing.py would fail on VAL==1),
    # _scoped_test_cmd strips `tests` and runs ONLY changed `tests/test_taut.py` -> catches tautology!
    taut_res = prove_new_tests(repo, "HEAD~1", [sys.executable, "-m", "pytest", "tests", "-q"])
    assert taut_res.verdict == "test-passed-without-fix"
    assert ext_target.stat().st_mtime_ns == orig_ext_mtime
    assert (repo / "big.bin").read_bytes() == big_bytes

    # 2. Child worker process group killed before tree restoration on timeout
    worker_script = (
        "import subprocess, sys, time; "
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(2); open(\"impl.py\", \"w\").write(\"LATE\\\\n\")']); "
        "time.sleep(10)"
    )
    t_res = prove_new_tests(repo, "HEAD~1", [sys.executable, "-c", worker_script], timeout_s=1)
    assert t_res.verdict == "inconclusive"
    import time as _time
    _time.sleep(2.3)
    assert (repo / "impl.py").read_text() == "VAL = 2\n"

    # 3. `--ignore <path>` preserved with operand + runner script `python tools/run_tests.py` preserved + directory-replaced ignored file restored
    (repo / "tools").mkdir()
    (repo / "tools" / "run_tests.py").write_text(
        "import pathlib, sys, pytest\n"
        "sys.path.insert(0, '.')\n"
        "p = pathlib.Path('big.bin')\n"
        "p.unlink(missing_ok=True)\n"
        "p.mkdir()\n"
        "(p / 'nested').write_text('bad')\n"
        "raise SystemExit(pytest.main(sys.argv[1:]))\n"
    )
    _commit(repo, "runner tool")
    # Update impl + genuine test in new commit to prove runner script + --ignore + dir-replaced ignored restoration
    (repo / "impl.py").write_text("VAL = 3\n")
    (repo / "tests" / "test_taut.py").write_text(
        "import impl\ndef test_real():\n    assert impl.VAL == 3\n"
    )
    _commit(repo, "genuine test")
    r_tool = prove_new_tests(
        repo, "HEAD~1",
        [sys.executable, "tools/run_tests.py", "--ignore", "tests/test_existing.py", "-q"],
    )
    assert r_tool.verdict == "verified", r_tool.detail
    assert (repo / "big.bin").is_file()
    assert (repo / "big.bin").read_bytes() == big_bytes

    # 4. Subcommand `test` selector stripping + `node --test` selector stripping (4734084860, 4734084878)
    from factory.mutation import _scoped_test_cmd
    assert _scoped_test_cmd(["npx", "vitest", "run", "test"], ["src/new.test.ts"]) == (
        ["npx", "vitest", "run", "src/new.test.ts"], None)
    assert _scoped_test_cmd(["uv", "run", "pytest", "test", "-q"], ["tests/test_new.py"]) == (
        ["uv", "run", "pytest", "-q", "tests/test_new.py"], None)
    assert _scoped_test_cmd(["node", "--test", "tests/existing.test.js"], ["tests/new.test.js"]) == (
        ["node", "--test", "tests/new.test.js"], None)
    assert _scoped_test_cmd(["node", "--test", "--test-reporter", "spec", "tests/existing.test.js"], ["tests/new.test.js"]) == (
        ["node", "--test", "--test-reporter", "spec", "tests/new.test.js"], None)
    assert _scoped_test_cmd(["python3", "tools/test_runner.py", "tests/old_test.py"], ["tests/test_new.py"]) == (
        ["python3", "tools/test_runner.py", "tests/test_new.py"], None)
