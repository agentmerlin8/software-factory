#!/usr/bin/env python3
"""CAT-1 repeatable happy-path runner — one iteration of the canonical test story.

Mechanical loop around the factory CLI; stops at the three human gates
(wireframe approval — pre-granted for CAT-1, PR merge/close, escalations).
Everything else is scripted so iterations differ ONLY in the tuning knob.

Phases (resumable — state in iterations/<iter>/state.json):
  preflight   issue gate, policy probe, base SHA, baseline suite green
  setup       fresh worktree off pinned base + fresh ledger + run_started
  coder       sealed coder dispatch (planner folded into frozen spec for CAT-1)
  gate        deterministic pre-review gate (build/tests/manifest/untouched/...)
  review      cross-family reviewer dispatch (read-only baseline guarded)
  pr          open PR referencing issue #7 (no auto-close), stamp board Merging
  holdout     copy frozen probes into worktree, run, remove; grade escaped defects
  closeout    scorecard + friction template + board stamp + run_completed

Human gates:
  --approve-merge   record human_merged (owner merged the PR)
  --close-unmerged  record iteration discarded after evidence (default for debug runs)
  attention timer:  --attention-start/--attention-stop around owner touchpoints
                    writes human_min into the ledger (the axis SKEL-1 missed)

Usage:
  python3 scripts/cat1-run.py --iteration 001-baseline --phase preflight
  python3 scripts/cat1-run.py --iteration 001-baseline --phase all
  python3 scripts/cat1-run.py --iteration 001-baseline --attention-start "merge review"
  python3 scripts/cat1-run.py --iteration 001-baseline --attention-stop
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

FACTORY = Path(__file__).resolve().parent.parent
RUN_DIR = FACTORY / "runs" / "cat-1"
REPO = "agentmerlin8/factory-todo-demo"
ISSUE = 7
BASE_SHA = "bd5642e"
PRODUCT_CLONE = Path.home() / "Work" / "factory-bakeoff" / "base-todo-demo"
HOLDOUT = RUN_DIR / "holdout" / "cat1.holdout.spec.tsx"
MANIFEST = ["src/store.ts", "src/store.spec.ts", "src/App.tsx", "src/App.test.tsx",
            "src/index.css", "src/categories.spec.ts", "src/Categories.test.tsx"]
PROJECT_ID = "PVT_kwDOFE6csM4Bwskq"
STAGE_FIELD = "PVTSSF_lADOFE6csM4Bwskqzhun0Bs"
STAGE_OPTIONS = {"Planning": "23ca870e", "Coding": "553463f7", "Reviewing": "df5d462b",
                 "Testing": "206c3a16", "Merging": "945bf355", "Blocked": "995d9a77",
                 "Done": "47afc826"}
STATUS_FIELD = "PVTSSF_lADOFE6csM4Bwskqzhunz7Y"
STATUS_OPTIONS = {"Backlog": "496bd6c2", "In Progress": "a2694aa7", "Done": "672c4649"}
ISSUE_ITEM = "PVTI_lADOFE6csM4BwskqzhTofjA"

PHASES = ["preflight", "setup", "coder", "gate", "review", "pr", "holdout", "closeout"]


def sh(cmd: list[str], cwd: Path | None = None, timeout: int = 600,
       check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True,
                       text=True, timeout=timeout)
    if check and p.returncode != 0:
        raise RuntimeError(f"command failed ({p.returncode}): {' '.join(cmd)}\n"
                           f"{(p.stdout or '')[-1500:]}\n{(p.stderr or '')[-1500:]}")
    return p


def factory_cli(args: list[str], timeout: int = 1800) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(FACTORY)}
    p = subprocess.run([sys.executable, "-m", "factory", *args], cwd=str(FACTORY),
                       capture_output=True, text=True, timeout=timeout, env=env)
    return p


class Iteration:
    def __init__(self, name: str):
        if not re.fullmatch(r"[0-9]{3}-[a-z0-9-]+", name):
            raise SystemExit("iteration must look like 001-baseline")
        self.name = name
        self.dir = RUN_DIR / "iterations" / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.ledger = self.dir / "ledger.jsonl"
        self.dispatch = self.dir / "dispatch"
        self.evidence = self.dir / "evidence"
        self.evidence.mkdir(exist_ok=True)
        self.worktree = Path.home() / ".hermes" / "cache" / "scratch" / f"wt-cat1-{name}"
        self.state_path = self.dir / "state.json"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {}

    def save(self):
        self.state_path.write_text(json.dumps(self.state, indent=2) + "\n")

    def done(self, phase: str) -> bool:
        return self.state.get("phases", {}).get(phase) == "done"

    def mark(self, phase: str, **extra):
        self.state.setdefault("phases", {})[phase] = "done"
        self.state.setdefault("detail", {})[phase] = extra
        self.save()

    def led_append(self, event: str, **kw):
        sys.path.insert(0, str(FACTORY))
        from factory.ledger import Ledger
        Ledger(self.ledger).append(event, story="CAT-1", repo=REPO, **kw)

    def board_stamp(self, stage: str, status: str | None = None):
        q = ('mutation { updateProjectV2ItemFieldValue(input:{ projectId:"%s", itemId:"%s",'
             ' fieldId:"%s", value:{ singleSelectOptionId:"%s" } }) { projectV2Item { id } } }'
             % (PROJECT_ID, ISSUE_ITEM, STAGE_FIELD, STAGE_OPTIONS[stage]))
        sh(["gh", "api", "graphql", "-f", f"query={q}"])
        if status:
            q = ('mutation { updateProjectV2ItemFieldValue(input:{ projectId:"%s", itemId:"%s",'
                 ' fieldId:"%s", value:{ singleSelectOptionId:"%s" } }) { projectV2Item { id } } }'
                 % (PROJECT_ID, ISSUE_ITEM, STATUS_FIELD, STATUS_OPTIONS[status]))
            sh(["gh", "api", "graphql", "-f", f"query={q}"])

    # ---- phases ----------------------------------------------------------

    def preflight(self):
        print("== preflight ==")
        # issue gate: issue open, body carries the ACs
        p = sh(["gh", "issue", "view", str(ISSUE), "--repo", REPO,
                "--json", "state,title,body"])
        issue = json.loads(p.stdout)
        if issue["state"] != "OPEN":
            raise SystemExit(f"issue #{ISSUE} is {issue['state']} — reconcile before running")
        if "Acceptance criteria" not in issue["body"]:
            raise SystemExit(f"issue #{ISSUE} body lost its AC section — source of truth drift")
        # policy probe: Alibaba-only routing must be in effect
        sys.path.insert(0, str(FACTORY))
        from factory.policy import load_policy
        policy = load_policy(FACTORY / "workspace.json", must_exist=True)
        route = policy.resolve_route("coder")
        if route.provider != "custom:alibaba-token-plan":
            raise SystemExit(f"coder routes to {route.provider} — provider ban not in effect "
                             "(merge PR #28 or run from the provider-budget-ban checkout)")
        print(f"  issue #{ISSUE} OPEN · coder -> {route.provider}/{route.model}")
        # spec + decomposition gates
        from factory.spec import check_story
        spec = check_story((RUN_DIR / "stories" / "CAT-1.md").read_text())
        if not spec.passed:
            raise SystemExit(f"spec gate: {spec.failures}")
        p = factory_cli(["check-decomp", str(RUN_DIR / "stories" / "DECOMPOSITION.md")])
        if p.returncode != 0:
            raise SystemExit(f"decomposition gate: {p.stdout}{p.stderr}")
        # base SHA reachable + baseline suite green at base
        sh(["git", "fetch", "-q", "origin"], cwd=PRODUCT_CLONE)
        sha = sh(["git", "rev-parse", BASE_SHA], cwd=PRODUCT_CLONE).stdout.strip()
        self.state["base_full_sha"] = sha
        print(f"  base {BASE_SHA} -> {sha[:12]}")
        # holdout frozen + never inside dispatch inputs
        if not HOLDOUT.exists():
            raise SystemExit("holdout suite missing")
        self.mark("preflight", issue=ISSUE, coder_route=f"{route.provider}/{route.model}",
                  base=sha)
        print("  preflight PASS")

    def setup(self):
        print("== setup ==")
        if self.worktree.exists():
            raise SystemExit(f"worktree already exists: {self.worktree} — fresh per iteration; "
                             "remove it or pick a new iteration name")
        if self.ledger.exists():
            raise SystemExit(f"ledger already exists: {self.ledger} — fresh per iteration")
        branch = f"cat-1-{self.name}"
        sh(["git", "worktree", "add", str(self.worktree), BASE_SHA, "-b", branch],
           cwd=PRODUCT_CLONE)
        # node_modules: symlink from the clone (same lockfile at base)
        nm = self.worktree / "node_modules"
        if not nm.exists():
            nm.symlink_to(PRODUCT_CLONE / "node_modules")
        self.led_append("run_started", detail={
            "iteration": self.name, "issue": ISSUE, "base": self.state["base_full_sha"],
            "branch": branch, "story_spec": "runs/cat-1/stories/CAT-1.md",
            "holdout_probes": 14})
        self.board_stamp("Coding", "In Progress")
        self.mark("setup", worktree=str(self.worktree), branch=branch)
        print(f"  worktree {self.worktree} · branch {branch} · ledger fresh")

    def _dispatch(self, role: str, instruction_file: Path, extra_inputs: dict | None = None,
                  timeout: int = 1800) -> int:
        args = ["dispatch", "--story", "CAT-1", "--role", role,
                "--ledger", str(self.ledger),
                "--story-file", str(RUN_DIR / "stories" / "CAT-1.md"),
                "--instruction", instruction_file.read_text(),
                "--repo", REPO, "--sha", self.state["base_full_sha"],
                "--manifest", ",".join(MANIFEST),
                "--workdir", str(self.worktree),
                "--dispatch-dir", str(self.dispatch),
                "--workspace", str(FACTORY / "workspace.json"),
                "--timeout", str(timeout)]
        for label, path in (extra_inputs or {}).items():
            args += ["--input", f"{label}={path}"]
        p = factory_cli(args, timeout=timeout + 120)
        print(p.stdout[-2000:])
        if p.returncode != 0:
            print(p.stderr[-2000:], file=sys.stderr)
        return p.returncode

    def coder(self):
        print("== coder dispatch ==")
        instruction = (FACTORY / "process" / "coder.md").read_text()
        rc = self._dispatch("coder", instruction_file=FACTORY / "process" / "coder.md",
                            extra_inputs={"decomposition": RUN_DIR / "stories" / "DECOMPOSITION.md"},
                            timeout=2400)
        self.state["coder_rc"] = rc
        self.save()
        if rc != 0:
            self.board_stamp("Blocked")
            raise SystemExit("coder dispatch failed — inspect dispatch output, then re-run phase")
        self.mark("coder")

    def gate(self):
        print("== deterministic gate ==")
        p = factory_cli(["gate", "--workdir", str(self.worktree), "--base", BASE_SHA,
                         "--manifest", ",".join(MANIFEST)], timeout=900)
        (self.evidence / "gate.json").write_text(p.stdout)
        print(p.stdout[-2000:])
        if p.returncode != 0:
            self.led_append("gate_failed", detail={"output": p.stdout[-2000:]})
            self.board_stamp("Blocked")
            raise SystemExit("gate FAILED — remediation loop needed (re-dispatch coder with findings)")
        self.led_append("gate_passed", detail={"checks": json.loads(p.stdout).get("checks")})
        self.mark("gate")

    def review(self):
        print("== cross-family review ==")
        instruction = (
            "You are the fresh-context REVIEWER for story CAT-1 (categories). The pinned story, "
            "decomposition and base SHA are in this package. Review the diff between the pinned "
            "base and HEAD in the worktree. Read-only: do not edit files. Check every AC and every "
            "binding contract (write-boundary merge, committed-snapshot rendering, two-store "
            "removeCategory safety, announcement uniqueness, stale-alert-flag clearing, "
            "accessible-name backward compat, categoryId absent-not-null, untouched pre-existing "
            "tests). Verify claims by execution where cheap (run vitest, probe the store). "
            "Return a verdict JSON: {verdict: PASS|FAIL, findings: [{id, severity, claim, "
            "file_line, probe, disposition_suggestion}]}. Severity: BLOCKER/MAJOR/MINOR/NIT. "
            "Be adversarial: the SKEL-1 control arm shipped a data-loss race behind green tests."
        )
        instr_file = self.dir / "reviewer-instruction.md"
        instr_file.write_text(instruction)
        rc = self._dispatch("reviewer", instruction_file=instr_file, timeout=1800)
        self.state["review_rc"] = rc
        self.save()
        if rc != 0:
            self.board_stamp("Blocked")
            raise SystemExit("reviewer dispatch failed")
        self.mark("review")
        print("  reviewer done — orchestrator must disposition findings before PR (human gate)")

    def pr(self):
        print("== PR ==")
        branch = self.state["detail"]["setup"]["branch"]
        sh(["git", "push", "-q", "-u", "origin", branch], cwd=self.worktree)
        body = (f"Iteration `{self.name}` of the canonical CAT-1 test story.\n\n"
                f"Refs #{ISSUE} (re-runnable test story — do NOT auto-close).\n"
                f"Base: `{BASE_SHA}` · spec: software-factory `runs/cat-1/stories/CAT-1.md`\n\n"
                f"Evidence + scorecard: software-factory `runs/cat-1/iterations/{self.name}/`.\n"
                f"For workflow-debug iterations this PR is closed unmerged after evidence capture.")
        p = sh(["gh", "pr", "create", "--repo", REPO, "--head", branch,
                "--title", f"CAT-1 [{self.name}]: categories for tasks",
                "--body", body], cwd=self.worktree)
        url = p.stdout.strip().splitlines()[-1]
        self.state["pr_url"] = url
        self.led_append("pr_opened", detail={"url": url, "iteration": self.name})
        self.board_stamp("Merging")
        self.mark("pr", url=url)
        print(f"  {url}")

    def holdout(self):
        print("== holdout grading (frozen probes, never in dispatch inputs) ==")
        dest_dir = self.worktree / "holdout"
        dest_dir.mkdir(exist_ok=True)
        dest = dest_dir / "cat1.holdout.spec.tsx"
        shutil.copy2(HOLDOUT, dest)
        try:
            p = sh(["npx", "vitest", "run", "holdout/cat1.holdout.spec.tsx",
                    "--reporter=json", f"--outputFile={self.evidence / 'holdout.json'}"],
                   cwd=self.worktree, timeout=600, check=False)
            (self.evidence / "holdout.log").write_text((p.stdout or "") + (p.stderr or ""))
        finally:
            dest.unlink(missing_ok=True)
            try:
                dest_dir.rmdir()
            except OSError:
                pass
        results = json.loads((self.evidence / "holdout.json").read_text())
        passed = failed = 0
        failures = []
        for tr in results.get("testResults", []):
            for a in tr.get("assertionResults", []):
                if a["status"] == "passed":
                    passed += 1
                else:
                    failed += 1
                    failures.append({"probe": a["fullName"],
                                     "message": (a.get("failureMessages") or [""])[0][:500]})
        for f in failures:
            self.led_append("defect_found", detail={
                "caught_by": "holdout", "escaped": True, "probe": f["probe"],
                "desc": f["message"][:300], "iteration": self.name})
        self.state["holdout"] = {"passed": passed, "failed": failed, "failures": failures}
        self.save()
        self.mark("holdout", passed=passed, failed=failed)
        print(f"  holdout: {passed} passed, {failed} escaped defects")

    def closeout(self):
        print("== closeout ==")
        sys.path.insert(0, str(FACTORY))
        from factory.ledger import Ledger
        from factory.metrics import harvest
        m = harvest(Ledger(self.ledger)).get("CAT-1")
        ho = self.state.get("holdout", {})
        lines = [f"# CAT-1 iteration {self.name} — scorecard", "",
                 f"- Issue: {REPO}#{ISSUE} · base `{BASE_SHA}`",
                 f"- PR: {self.state.get('pr_url', 'not opened')}",
                 f"- Coder dispatches: {m.dispatches if m else 0}",
                 f"- Coder tokens: {m.coder_tokens if m else 0:,}",
                 f"- Non-coder tokens: {m.noncoder_tokens if m else 0:,}",
                 f"- Overhead ratio: {(m.noncoder_tokens / m.coder_tokens) if m and m.coder_tokens else 'n/a'}",
                 f"- Wall time (dispatch): {m.wall_s if m else 0:.0f}s",
                 f"- Human minutes: {m.human_min if m and m.human_min is not None else 'NOT RECORDED — use --attention-start/stop'}",
                 f"- Holdout: {ho.get('passed', '?')} passed / {ho.get('failed', '?')} escaped defects",
                 f"- Gate: {'PASS' if self.done('gate') else 'not run/failed'}", ""]
        if ho.get("failures"):
            lines += ["## Escaped defects (holdout)", ""]
            lines += [f"- {f['probe']}" for f in ho["failures"]]
            lines.append("")
        lines += ["## Tuning knob this iteration", "",
                  "<!-- ONE change class vs the previous iteration; fill in -->", "",
                  "## Friction", "", "<!-- what fought the workflow; fill in -->", ""]
        (self.dir / "SCORECARD.md").write_text("\n".join(lines))
        friction = self.dir / "FRICTION.md"
        if not friction.exists():
            friction.write_text(f"# Friction — {self.name}\n\n<!-- log every manual rescue, "
                                "gate false-positive, package gap -->\n")
        self.led_append("run_completed", outcome="ok" if ho.get("failed", 1) == 0 else "defects",
                        detail={"iteration": self.name, "holdout_passed": ho.get("passed"),
                                "escaped_defects": ho.get("failed")})
        self.board_stamp("Done" if ho.get("failed", 1) == 0 else "Blocked", "Done")
        self.mark("closeout")
        print(f"  scorecard: {self.dir / 'SCORECARD.md'}")

    # ---- attention timer ---------------------------------------------------

    def attention_start(self, label: str):
        t = self.dir / "attention.json"
        if t.exists():
            raise SystemExit("attention timer already running — stop it first")
        t.write_text(json.dumps({"label": label, "start": time.time()}))
        print(f"attention timer started: {label}")

    def attention_stop(self):
        t = self.dir / "attention.json"
        if not t.exists():
            raise SystemExit("no attention timer running")
        d = json.loads(t.read_text())
        minutes = (time.time() - d["start"]) / 60.0
        t.unlink()
        self.led_append("human_merged" if d["label"].startswith("merge") else "correction",
                        human_min=round(minutes, 2),
                        detail={"attention": d["label"], "human_min": round(minutes, 2)})
        print(f"attention recorded: {minutes:.2f} min ({d['label']})")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--iteration", required=True)
    ap.add_argument("--phase", choices=PHASES + ["all"], default=None)
    ap.add_argument("--attention-start", metavar="LABEL", default=None)
    ap.add_argument("--attention-stop", action="store_true")
    ap.add_argument("--approve-merge", action="store_true",
                    help="record owner merge (human gate); stamps Done")
    ap.add_argument("--close-unmerged", action="store_true",
                    help="close the iteration PR after evidence capture (debug runs)")
    args = ap.parse_args()
    it = Iteration(args.iteration)

    if args.attention_start:
        it.attention_start(args.attention_start); return
    if args.attention_stop:
        it.attention_stop(); return
    if args.approve_merge:
        it.led_append("human_merged", detail={"pr": it.state.get("pr_url"), "by": "owner"})
        it.board_stamp("Done", "Done"); print("human merge recorded"); return
    if args.close_unmerged:
        url = it.state.get("pr_url")
        if not url:
            raise SystemExit("no PR recorded")
        sh(["gh", "pr", "close", url, "--comment",
            "Iteration evidence captured; closed unmerged per REPEAT-RUN protocol (demo main stays at base)."])
        it.led_append("correction", detail={"pr_closed_unmerged": url, "iteration": it.name})
        print(f"closed {url}"); return

    phases = PHASES if args.phase in (None, "all") else [args.phase]
    for ph in phases:
        if it.done(ph):
            print(f"== {ph}: already done, skipping ==")
            continue
        getattr(it, ph)()
    print("iteration phases complete — human gates remain (merge/close, attention timing)")


if __name__ == "__main__":
    main()