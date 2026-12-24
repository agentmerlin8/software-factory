"""FRC-8 regression: duplicate claim test names refused UP FRONT.

CAT-1 003-contracts: four tests shared the name "propagates storage READ
errors (strict mutation read)". The gate's -t isolation matched 4 tests,
counts=(4,0), and boundary_mutants died mid-sweep with a cryptic "could not
isolate" AFTER running mutants — minutes of wasted sweep on an otherwise
green tree. The pre-check refuses before any mutant run, naming the file,
the duplicated name, and the count, with the actionable fix (rename unique).

Fake test_cmd keeps this hermetic (no vitest/node): the baseline run must
succeed (exit 0) so the pre-check is reached; any mutant run would also
"succeed" via the fake, so a missing pre-check would produce a survivor or
verified verdict instead of the duplicate-name refusal — the assertions
below distinguish those.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.mutation import boundary_mutants

STORE = '''
export function loadTasks() {
  const parsed = JSON.parse(raw);
  const out = [];
  for (const entry of parsed) {
    if (!isTask(entry) || seen.has(entry.id)) continue;
    out.push(entry);
  }
  return out;
}
'''

DUP_TESTS = '''
it("propagates storage READ errors (strict mutation read)", () => {
  localStorage.setItem("todo-demo:tasks", JSON.stringify([{ id: "x" }, { id: "y", title: "partial" }]));
  expect(loadTasks()).toEqual([]);
});
it("propagates storage READ errors (strict mutation read)", () => {
  localStorage.setItem("todo-demo:tasks", JSON.stringify([{ id: "z" }, { id: "w", title: "partial" }]));
  expect(loadTasks()).toEqual([]);
});
'''

UNIQUE_TESTS = '''
it("propagates storage READ errors (addTask strict read)", () => {
  localStorage.setItem("todo-demo:tasks", JSON.stringify([{ id: "x" }, { id: "y", title: "partial" }]));
  expect(loadTasks()).toEqual([]);
});
it("drops malformed entries on load", () => {
  localStorage.setItem("todo-demo:tasks", JSON.stringify([{ id: "z" }, { id: "w", title: "partial" }]));
  expect(loadTasks()).toEqual([]);
});
'''


def _repo(tmp_path: Path, tests: str) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    (tmp_path / "seed.txt").write_text("base\n")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=tmp_path, check=True)
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tmp_path,
                          capture_output=True, text=True, check=True).stdout.strip()
    (tmp_path / "store.ts").write_text(STORE)
    (tmp_path / "store.spec.ts").write_text(tests)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "story"], cwd=tmp_path, check=True)
    return base


def test_duplicate_claim_names_refused_before_sweep(tmp_path):
    base = _repo(tmp_path, DUP_TESTS)
    # Runner always reports a vacuous green (1 passed). WITHOUT the pre-check
    # the sweep would run mutants and die mid-flight with "could not isolate";
    # WITH it, the refusal happens before any mutant run and names the dupes.
    result = boundary_mutants(tmp_path, base,
                              test_cmd=["sh", "-c", "echo 'Tests  1 passed (1)'"],
                              timeout_s=30)
    assert result.verdict == "inconclusive"
    assert "duplicate claim test names" in result.detail
    assert "propagates storage READ errors (strict mutation read)" in result.detail
    assert "x2" in result.detail
    assert "could not isolate" not in result.detail


def test_unique_claim_names_pass_precheck(tmp_path):
    base = _repo(tmp_path, UNIQUE_TESTS)
    result = boundary_mutants(tmp_path, base,
                              test_cmd=["sh", "-c", "echo 'Tests  1 failed (1)'; exit 1"],
                              timeout_s=30)
    # With a runner that always reports 1 failed, every claim x guard pair is
    # killed — the point is the pre-check did NOT refuse (no duplicate message).
    assert "duplicate claim test names" not in result.detail


def test_duplicate_refusal_names_the_file(tmp_path):
    base = _repo(tmp_path, DUP_TESTS)
    result = boundary_mutants(tmp_path, base,
                              test_cmd=["sh", "-c", "echo 'Tests  1 passed (1)'"],
                              timeout_s=30)
    assert result.verdict == "inconclusive"
    assert "store.spec.ts" in result.detail
