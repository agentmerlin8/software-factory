"""Deterministic pre-review gates (Fable adoption #2: run BEFORE the LLM).

Checks, each named on failure:
  build    — `npm run build` exits 0
  tests    — the story's named tests pass (`npx vitest run <filter>`)
  manifest — the diff touches only declared files
  secrets  — no credential patterns in the diff

No model output is trusted here; these are mechanical checks on the real
product tree at the reviewed head.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .mutation import check_untouched_tests, prove_new_tests
from .git_diff import diff_entries
from .pr_size import DiffStat

SECRET_PATTERNS = [
    r"ghp_[A-Za-z0-9]{20,}",
    r"github_pat_[A-Za-z0-9_]{20,}",
    r"gho_[A-Za-z0-9]{20,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"xox[baprs]-[A-Za-z0-9-]{10,}",
    r"AKIA[0-9A-Z]{16}",
    r"sk-[A-Za-z0-9]{20,}",
]
_SECRET_RE = re.compile("|".join(SECRET_PATTERNS))


@dataclass
class GateResult:
    passed: bool
    outcomes: dict[str, bool] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)
    compact_proofs: bool = False

    def __init__(self, passed: bool, outcomes: dict[str, bool] | None = None,
                 failures: list[str] | None = None, compact_proofs: bool = False,
                 *, checks: dict[str, bool] | None = None) -> None:
        if checks is not None:
            if outcomes is not None:
                raise TypeError("provide either outcomes or checks, not both")
            outcomes = checks
        self.passed = passed
        self.outcomes = {} if outcomes is None else outcomes
        self.failures = [] if failures is None else failures
        self.compact_proofs = compact_proofs

    @property
    def checks(self) -> dict[str, bool]:
        """Legacy report omits successful proof checks on unconfigured runs."""
        proofs = ("untouched_tests", "prove_tests")
        if self.compact_proofs and all(self.outcomes.get(p) for p in proofs):
            return {k: v for k, v in self.outcomes.items() if k not in proofs}
        return self.outcomes

    def named_failures(self) -> str:
        return ", ".join(self.failures) if self.failures else "none"


def _run(cmd: list[str], cwd: Path, timeout_s: int = 300) -> tuple[int, str]:
    if not cmd:
        return 127, "empty command"
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True,
                           text=True, timeout=timeout_s)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout_s}s"
    except OSError as exc:
        return 127, str(exc)


def check_build(workdir: Path, build_cmd: list[str] | None = None) -> tuple[bool, str]:
    code, out = _run(build_cmd if build_cmd is not None else ["npm", "run", "build"], workdir)
    return code == 0, out[-2000:]


def check_tests(workdir: Path, test_filter: str | None = None,
                test_cmd: list[str] | None = None) -> tuple[bool, str]:
    cmd = list(test_cmd) if test_cmd is not None else ["npx", "vitest", "run"]
    if test_filter:
        cmd.append(test_filter)
    code, out = _run(cmd, workdir, timeout_s=600)
    return code == 0, out[-2000:]


def check_manifest(workdir: Path, base: str, manifest: list[str]) -> tuple[bool, str]:
    code, out = _run(["git", "diff", "--name-only", base, "HEAD"], workdir)
    if code != 0:
        return False, f"git diff failed: {out[-500:]}"
    changed = {ln.strip() for ln in out.splitlines() if ln.strip()}
    allowed = set(manifest)
    # A story may also touch its own test files; manifest should list them.
    unexpected = changed - allowed
    if unexpected:
        return False, f"files outside manifest: {sorted(unexpected)}"
    return True, f"{len(changed)} file(s) changed, all in manifest"


def check_secrets(workdir: Path, base: str) -> tuple[bool, str]:
    code, out = _run(["git", "diff", base, "HEAD"], workdir)
    if code != 0:
        return False, f"git diff failed: {out[-500:]}"
    hits = _SECRET_RE.findall(out)
    if hits:
        return False, f"secret-like patterns in diff: {len(hits)} hit(s)"
    return True, "no secret patterns"


def check_contrast(workdir: Path, css_rel: str = "src/index.css",
                   checks: list | None = None) -> tuple[bool, str]:
    """Deterministic WCAG gate — DISCOVERY-DRIVEN (rounds 2-4 lesson).

    Earlier versions enumerated selectors, so each review round surfaced one
    more nobody had listed (::selection, then focus outlines). Now the audit
    set is derived from the stylesheet itself: every text pair, gradient
    control, selection pair, and focus indicator, in both themes, with
    translucent colors alpha-composited over their real backdrop.
    """
    from .css_audit import audit_stylesheet, discover

    css_path = Path(workdir) / css_rel
    if not css_path.exists():
        return True, f"no {css_rel}; contrast gate skipped"
    css_text = css_path.read_text(encoding="utf-8")
    findings = audit_stylesheet(css_text)
    if findings:
        return False, "; ".join(str(f) for f in findings)
    d = discover(css_text)
    return True, (f"{d.total()} discovered pairings "
                  f"({len(d.flat)} text, {len(d.gradients)} gradient, "
                  f"{len(d.selections)} selection, {len(d.focus)} focus) "
                  f"x 2 themes pass WCAG AA")


def pre_review(workdir: Path, *, base: str, manifest: list[str],
               test_filter: str | None = None,
               skip_build: bool = False,
               build_cmd: list[str] | None = None,
               test_cmd: list[str] | None = None,
               allow_existing_test_edits: bool = False,
               charter=None, allow_policy_edit: bool = False,
               pending_review_count: int | None = None) -> GateResult:
    """Run all gates; return a named result. Fail-closed: any failure blocks."""
    workdir = Path(workdir)
    checks: dict[str, bool] = {}
    failures: list[str] = []
    charter_path = workdir / "CHARTER.md"
    ws_path = workdir / "workspace.json"
    if charter is not None:
        from .charter import Charter, CharterError, parse_charter_dict
        if isinstance(charter, dict):
            try:
                charter = parse_charter_dict(charter)
            except CharterError as exc:
                return GateResult(False, {"charter": False}, [f"charter: {exc}"])
        elif not isinstance(charter, Charter):
            return GateResult(False, {"charter": False}, ["charter: invalid charter object"])
    else:
        from .charter import CharterError, had_baseline_charter, load_charter, load_workspace_charter
        try:
            md_ch = load_charter(charter_path) if (charter_path.exists() or charter_path.is_symlink()) else None
            ws_ch = load_workspace_charter(ws_path)
            if md_ch is not None and ws_ch is not None and md_ch != ws_ch:
                return GateResult(False, {"charter": False}, ["charter: conflicting CHARTER.md and workspace.json charter"])
            charter = md_ch or ws_ch
        except CharterError as exc:
            return GateResult(False, {"charter": False}, [f"charter: {exc}"])
        if charter is None and had_baseline_charter(workdir, base):
            if not allow_policy_edit:
                return GateResult(False, {"charter": False, "self_modification": False},
                                  ["self_modification: unapproved removal of repository charter"])
            checks["self_modification"] = True

    eff_build_cmd, eff_test_cmd = build_cmd, test_cmd
    if charter is not None:
        from .charter import check_self_modification
        checks["charter"] = True
        sm_ok, sm_detail = check_self_modification(workdir, base, charter, allow_policy_edit=allow_policy_edit)
        checks["self_modification"] = sm_ok
        if not sm_ok:
            return GateResult(False, checks, [f"self_modification: {sm_detail}"])
        if eff_build_cmd is None and charter.gates.build_cmd is not None:
            eff_build_cmd = charter.gates.build_cmd
        if eff_test_cmd is None and charter.gates.test_cmd is not None:
            eff_test_cmd = charter.gates.test_cmd

    if not skip_build:
        run_build = not (charter is not None and eff_build_cmd is None and not (workdir / "package.json").exists())
        if run_build:
            ok, detail = check_build(workdir) if eff_build_cmd is None else check_build(workdir, eff_build_cmd)
            checks["build"] = ok
            if not ok:
                failures.append(f"build: {detail[-300:]}")

    if charter is not None and charter.gates.lint_cmd is not None:
        code, detail = _run(charter.gates.lint_cmd, workdir)
        checks["lint"] = code == 0
        if code != 0:
            failures.append(f"lint: {detail[-300:]}")

    ok, detail = check_tests(workdir, test_filter) if eff_test_cmd is None else check_tests(workdir, test_filter, eff_test_cmd)
    checks["tests"] = ok
    if not ok:
        failures.append(f"tests: {detail[-300:]}")

    u_allow = allow_existing_test_edits
    if charter is not None:
        from .charter import evaluate_paths
        _, d_entries, d_err = diff_entries(workdir, base)
        touched = list(manifest) + [p for _, ps in d_entries for p in ps]
        evaluation = evaluate_paths(charter, touched)
        u_allow = False if d_err else (True if allow_existing_test_edits else (not evaluation.load_bearing and not charter.tests_are_load_bearing))
    u_ok, u_detail = check_untouched_tests(workdir, base, allow_existing_test_edits=u_allow)
    pres = prove_new_tests(workdir, base, test_cmd=eff_test_cmd)

    checks["untouched_tests"] = u_ok
    checks["prove_tests"] = pres.ok
    if not u_ok:
        failures.append(f"untouched_tests: {u_detail}")
    if not pres.ok:
        failures.append(f"prove_tests: {pres.verdict}: {pres.detail}")

    ok, detail = check_manifest(workdir, base, manifest)
    checks["manifest"] = ok
    if not ok:
        failures.append(f"manifest: {detail}")
    ok, detail = check_secrets(workdir, base)
    checks["secrets"] = ok
    if not ok:
        failures.append(f"secrets: {detail}")

    # OC-17: review surface is budgeted so a PR converges in <5 rounds.
    from .pr_size import check_repo as check_size
    sres = check_size(Path(workdir), base)
    checks["pr_size"] = sres.passed
    if not sres.passed:
        failures.append(f"pr_size: {sres.named_failures()}")

    if charter is not None:
        from .charter import check_backpressure
        bp = check_backpressure(charter, pending_review_count, sres.product + sres.visual)
        checks["backpressure"] = bp.passed
        if not bp.passed:
            failures.append("backpressure: " + "; ".join(bp.failures))

    from .announcements import check_tree as check_announcements
    ares = check_announcements(Path(workdir))
    checks["announcements"] = ares.passed
    if not ares.passed:
        failures.append(f"announcements: {ares.named_failures()}")

    # Round-3 class: untrusted parse boundaries must validate ELEMENTS.
    from .boundaries import check_tree
    bres = check_tree(Path(workdir))
    checks["boundaries"] = bres.passed
    if not bres.passed:
        failures.append(f"boundaries: {bres.named_failures()}")

    # TOD-2 round-1 class: a changed test must FAIL when a boundary guard is
    # deleted (self-certifying tests pass on the defect). Discovery-driven.
    from .mutation import boundary_mutants
    mres = boundary_mutants(Path(workdir), base, test_cmd=eff_test_cmd)
    checks["boundary_mutants"] = mres.ok
    if not mres.ok:
        failures.append(f"boundary_mutants: {mres.verdict}: {mres.detail}")

    # SEC-GATE: computable security/protocol classes (DSH-1 rounds 1-6).
    # Risk-tiered: network checks activate only on network-surface code.
    # Test files are skipped — they exercise the server, they aren't it
    # (DSH-2: test_server.py false-flagged by network-surface detection).
    from .security import security_gate
    sec_failures = []
    sec_network = False
    for m in manifest:
        p = Path(workdir) / m
        if DiffStat(m, 0, 0).is_test:
            continue
        if p.suffix in (".py", ".ts", ".js", ".tsx") and p.exists():
            sr = security_gate(p.read_text(encoding="utf-8"))
            sec_network = sec_network or sr.network_surface
            sec_failures.extend(f"{m}: {f}" for f in sr.failures)
    checks["security"] = not sec_failures
    if sec_failures:
        failures.append(f"security: {'; '.join(sec_failures)}")

    if any(m.endswith(".css") for m in manifest):
        ok, detail = check_contrast(workdir)
        checks["contrast"] = ok
        if not ok:
            failures.append(f"contrast: {detail}")

    compact = (eff_test_cmd is None and eff_build_cmd is None and charter is None
               and not allow_existing_test_edits and not any(DiffStat(m, 0, 0).is_test for m in manifest))
    return GateResult(all(checks.values()), checks, failures, compact_proofs=compact)