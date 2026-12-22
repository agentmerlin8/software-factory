"""PR-size budget — keep review rounds under the owner's target (OC-17).

Randy (2026-11-15): "Copilot approval should be required the whole way through.
We are going to have to tune our PR sizes so we don't get in a loop on a large
PR that could go 20 rounds. The ideal stat is less than 5 review rounds."

Measured evidence from TOD-1 (the first factory story):
  934-line diff, 522 lines of it UNREQUESTED theme CSS.
  6 of 10 Copilot findings landed in that CSS; 4 in the component.
  7 review rounds and still not approved.

The driver is not "lines" alone — it is REVIEW SURFACE: how many distinct
things a reviewer must scrutinize. Unrequested visual work multiplies surface
without adding acceptance criteria, so it buys rounds without buying value.

This module budgets a change BEFORE dispatch, so an oversized story is split
at planning time rather than discovered in round 6.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

# Owner target: converge in fewer than 5 review rounds.
TARGET_MAX_ROUNDS = 5

# Budgets calibrated on TOD-1 (934 lines / 522 CSS -> 7+ rounds).
MAX_TOTAL_LINES = 400
MAX_CSS_LINES = 120          # visual surface is the expensive kind
MAX_FILES = 6
MAX_UNREQUESTED_LINES = 60   # work with no AC behind it

_VISUAL = re.compile(r"\.(css|scss|sass|less|styl)$", re.I)
# Test files: JS/TS .test./.spec., __tests__/ or tests/ dirs, Python
# test_*.py / *_test.py unittest convention, and fixture/test-data modules
# (fixtures.ts, *.fixtures.ts, testdata.*) — DSH-1/DSH-2: these were
# miscounted as product, false-failing the size budget.
_TEST = re.compile(r"(\.test\.|\.spec\.|__tests__|(^|/)tests?/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)fixtures?\.[^/]*$|\.fixtures?\.[^/]*$|(^|/)testdata\.[^/]*$)", re.I)


@dataclass
class DiffStat:
    path: str
    added: int
    deleted: int

    @property
    def churn(self) -> int:
        return self.added + self.deleted

    @property
    def is_visual(self) -> bool:
        return bool(_VISUAL.search(self.path))

    @property
    def is_test(self) -> bool:
        return bool(_TEST.search(self.path))


@dataclass
class SizeBudget:
    passed: bool
    total: int = 0
    visual: int = 0
    product: int = 0
    tests: int = 0
    files: int = 0
    failures: list[str] = field(default_factory=list)
    advice: list[str] = field(default_factory=list)

    def named_failures(self) -> str:
        return "; ".join(self.failures) if self.failures else "none"


def diff_stats(workdir: Path, base: str = "origin/main",
               head: str = "HEAD") -> list[DiffStat]:
    """Per-file numstat for base...head.

    FRC-1 (CAT-1 001-baseline): when the working tree is DIRTY, measure the
    working tree (temporary index + add -A + diff --cached), never the empty
    base..HEAD diff — a silent pass on uncommitted work let a ~613-line
    product change read as 0 against the 400 cap. Same technique as
    execution._capture_diff_patch; the real index is never touched.
    """
    workdir = Path(workdir)
    st = subprocess.run(["git", "status", "--porcelain", "--untracked-files=normal"],
                        cwd=str(workdir), capture_output=True, text=True)
    if st.returncode == 0 and st.stdout.strip():
        return _dirty_diff_stats(workdir, base)
    p = subprocess.run(["git", "diff", "--numstat", base, head],
                       cwd=str(workdir), capture_output=True, text=True)
    if p.returncode != 0:
        return []
    return _parse_numstat(p.stdout)


def _dirty_diff_stats(workdir: Path, base: str) -> list[DiffStat]:
    """Numstat of base vs the working tree via an isolated temporary index."""
    import os
    import shutil
    import tempfile
    env = {k: v for k, v in os.environ.items()
           if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
    idx_p = subprocess.run(["git", "rev-parse", "--git-path", "index"],
                           cwd=str(workdir), capture_output=True, text=True, env=env)
    obj_p = subprocess.run(["git", "rev-parse", "--git-path", "objects"],
                           cwd=str(workdir), capture_output=True, text=True, env=env)
    if idx_p.returncode != 0 or obj_p.returncode != 0:
        return []
    real_idx = Path(idx_p.stdout.strip())
    real_obj = Path(obj_p.stdout.strip())
    if not real_idx.is_absolute():
        real_idx = workdir / real_idx
    if not real_obj.is_absolute():
        real_obj = workdir / real_obj
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        tmp_idx, tmp_obj = td_p / "index", td_p / "objects"
        for sub in ("info", "pack"):
            (tmp_obj / sub).mkdir(parents=True)
        if real_idx.is_file():
            shutil.copy2(real_idx, tmp_idx)
        iso_env = {**env, "GIT_INDEX_FILE": str(tmp_idx),
                   "GIT_OBJECT_DIRECTORY": str(tmp_obj),
                   "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(real_obj)}
        add = subprocess.run(["git", "add", "-A"], cwd=str(workdir),
                             capture_output=True, text=True, env=iso_env)
        if add.returncode != 0:
            return []
        d = subprocess.run(["git", "diff", "--numstat", "--cached", base],
                           cwd=str(workdir), capture_output=True, text=True, env=iso_env)
        if d.returncode != 0:
            return []
        return _parse_numstat(d.stdout)


def _parse_numstat(stdout: str) -> list[DiffStat]:
    out: list[DiffStat] = []
    for line in stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        a, d, path = parts
        # binary files report '-'
        out.append(DiffStat(path, int(a) if a.isdigit() else 0,
                            int(d) if d.isdigit() else 0))
    return out


def check(stats: list[DiffStat], *,
          max_total: int = MAX_TOTAL_LINES,
          max_visual: int = MAX_CSS_LINES,
          max_files: int = MAX_FILES) -> SizeBudget:
    """Budget a change against the <5-round target.

    The line budget applies to PRODUCT + VISUAL churn; test churn is
    counted and reported separately (owner policy, agentic-software-factory
    skill: "Count test churn separately from product churn; a well-tested
    slice is not an oversized one"). TOD-3 round 1 exposed the drift: a
    467-line diff of which 357 were regression tests was being blocked.
    """
    total = sum(s.churn for s in stats)
    visual = sum(s.churn for s in stats if s.is_visual)
    tests = sum(s.churn for s in stats if s.is_test)
    product = total - visual - tests
    review_surface = product + visual
    failures: list[str] = []
    advice: list[str] = []

    if review_surface > max_total:
        failures.append(
            f"{review_surface} product+visual changed lines exceeds the "
            f"{max_total}-line review budget (tests: {tests}, counted separately)")
        advice.append("split the story: one vertical slice per PR")
    if visual > max_visual:
        failures.append(
            f"{visual} lines of visual/CSS churn exceeds the {max_visual}-line "
            f"budget — visual surface is the highest-cost review surface")
        advice.append(
            "move theming/styling to its own story with its own ACs, or cut it")
    # File budget counts PRODUCT files only — test/fixture files don't
    # consume review surface (same principle as the line budget; DSH-2).
    product_files = sum(1 for s in stats if not s.is_test)
    if product_files > max_files:
        failures.append(
            f"{product_files} product files exceeds the {max_files}-file budget "
            f"(test/fixture files counted separately)")
        advice.append("narrow the manifest; unrelated files belong in another slice")

    return SizeBudget(passed=not failures, total=total, visual=visual,
                      product=product, tests=tests, files=len(stats),
                      failures=failures, advice=advice)


def check_repo(workdir: Path, base: str = "origin/main", *,
               head: str = "HEAD", **kw) -> SizeBudget:
    return check(diff_stats(Path(workdir), base, head), **kw)