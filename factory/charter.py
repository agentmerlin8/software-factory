"""Strict, stdlib-only repository charter parsing and policy checks (ADDY-2)."""
from __future__ import annotations

import fnmatch
import json
import re
from collections import namedtuple
from pathlib import Path
from typing import Iterable


class CharterError(ValueError):
    """Charter missing, incomplete, malformed, or policy-invalid (fail-closed)."""


Gates = namedtuple("Gates", ("build_cmd", "test_cmd", "lint_cmd"))
StopIf = namedtuple("StopIf", ("max_changed_lines", "max_pending_reviews"))
Charter = namedtuple("Charter", ("status", "tier", "tests_are_load_bearing", "load_bearing", "gates", "stop_if"))
PathEvaluation = namedtuple("PathEvaluation", ("load_bearing", "matched_paths", "gate_mode", "risk_tier", "human_diff_review"))
BackpressureResult = namedtuple("BackpressureResult", ("passed", "failures"))


_OPEN_FENCE = re.compile(r"^```(?:yaml|yml|json)[ \t]*$", re.I)
_CLOSE_FENCE = re.compile(r"^```[ \t]*$")
_TIERS = {"revival", "greenfield", "oss", "client-production"}
_ROOT_KEYS = {"CHARTER_STATUS", "TIER", "TESTS_ARE_LOAD_BEARING", "LOAD_BEARING", "GATES", "STOP_IF"}
_GATE_KEYS = {"build_cmd", "test_cmd", "lint_cmd"}
_STOP_KEYS = {"max_changed_lines", "max_pending_reviews"}
PROTECTED_SELF_MOD_GLOBS = (
    "CHARTER.md", "controller-policy.json", "workspace.json", ".factory/**", ".github/workflows/**",
    "factory/gates.py", "factory/charter.py", "factory/policy.py", "factory/mutation.py",
    "factory/pr_size.py", "factory/risk.py", "factory/security.py", "factory/announcements.py",
    "factory/boundaries.py", "factory/controller.py",
)


def _loads_strict(raw: str) -> object:
    def _no_dup(pairs: list[tuple[str, object]]) -> dict[str, object]:
        out: dict[str, object] = {}
        for k, v in pairs:
            if k in out:
                raise CharterError(f"duplicate key: {k}")
            out[k] = v
        return out
    try:
        return json.loads(raw, object_pairs_hook=_no_dup,
                          parse_constant=lambda v: (_ for _ in ()).throw(CharterError(f"invalid constant: {v}")))
    except json.JSONDecodeError as exc:
        raise CharterError(f"invalid JSON syntax: {exc}") from exc


def _parse_scalar(raw: str) -> object:
    val = raw.strip()
    if not val:
        raise CharterError("empty scalar value")
    if val[0] in '"[{' or val in ("true", "false", "null") or re.fullmatch(r"-?\d+", val):
        return _loads_strict(val)
    if val.startswith("'") and val.endswith("'") and len(val) >= 2 and "'" not in val[1:-1]:
        return val[1:-1]
    if re.fullmatch(r"[A-Za-z0-9_./*?\[\]!-]+", val):
        return val
    raise CharterError(f"unsupported unquoted YAML value: {val!r}")


def _extract_single_block(text: str) -> str:
    blocks, cur = [], None
    for ln in text.splitlines():
        if cur is None:
            if _OPEN_FENCE.match(ln): cur = []
            elif ln.startswith("```"): raise CharterError(f"unsupported charter fence line: {ln!r}")
        elif _CLOSE_FENCE.match(ln): blocks.append("\n".join(cur)); cur = None
        elif ln.startswith("```"): raise CharterError(f"malformed closing fence line: {ln!r}")
        else: cur.append(ln)
    if cur is not None or len(blocks) != 1:
        raise CharterError("charter must contain exactly one fenced yaml/json policy block")
    return blocks[0]


def _parse_block(block: str) -> dict[str, object]:
    stripped = block.strip()
    if not stripped: raise CharterError("empty charter block")
    if stripped.startswith("{"):
        res = _loads_strict(stripped)
        if not isinstance(res, dict): raise CharterError("charter block must be an object")
        return res
    out, cur_key = {}, None
    for raw_ln in block.splitlines():
        if "\t" in raw_ln: raise CharterError("tabs are not allowed in charter YAML")
        ln = raw_ln.rstrip()
        if not ln.strip() or ln.lstrip().startswith("#"): continue
        indent, body = len(ln) - len(ln.lstrip(" ")), ln.strip()
        if indent == 0 and ":" in body:
            k, rest = (s.strip() for s in body.split(":", 1))
            if not k or k in out: raise CharterError(f"duplicate or empty charter key: {k!r}")
            out[k], cur_key = (_parse_scalar(rest), None) if rest else (None, k)
        elif indent == 2 and cur_key is not None and body.startswith("- "):
            cur = out[cur_key] if out[cur_key] is not None else []
            if not isinstance(cur, list): raise CharterError(f"mixed list/map under {cur_key}")
            out[cur_key] = cur; cur.append(_parse_scalar(body[2:]))
        elif indent == 2 and cur_key is not None and ":" in body:
            cur = out[cur_key] if out[cur_key] is not None else {}
            if not isinstance(cur, dict): raise CharterError(f"mixed map/list under {cur_key}")
            out[cur_key] = cur
            sk, srest = (s.strip() for s in body.split(":", 1))
            if not sk or sk in cur: raise CharterError(f"duplicate or empty nested key: {sk!r}")
            cur[sk] = _parse_scalar(srest)
        else: raise CharterError(f"invalid charter line: {raw_ln!r}")
    return out


def _cmd(value: object, name: str) -> list[str] | None:
    if value is None: return None
    if not isinstance(value, list) or not value or any(not isinstance(v, str) or not v.strip() or "\x00" in v for v in value):
        raise CharterError(f"{name} must be null or a non-empty list[str] without NUL bytes")
    return list(value)


def _norm_rel(raw: str) -> str:
    p = raw.replace("\\", "/").strip()
    while p.startswith("./"): p = p[2:]
    return p


def parse_charter_dict(data: object) -> Charter:
    if not isinstance(data, dict) or set(data) != _ROOT_KEYS or data["CHARTER_STATUS"] != "ready":
        raise CharterError("charter must be a ready object with exact required keys")
    tier, tests, globs = data["TIER"], data["TESTS_ARE_LOAD_BEARING"], data["LOAD_BEARING"]
    if not isinstance(tier, str) or tier not in _TIERS or not isinstance(tests, bool):
        raise CharterError("invalid TIER or TESTS_ARE_LOAD_BEARING")
    if not isinstance(globs, list) or not globs:
        raise CharterError("LOAD_BEARING must be a non-empty list")
    normalized: list[str] = []
    for raw_glob in globs:
        if not isinstance(raw_glob, str) or not raw_glob.strip():
            raise CharterError("LOAD_BEARING entries must be non-empty strings")
        glob = _norm_rel(raw_glob).rstrip("/")
        if not glob or glob.startswith("/") or ".." in glob.split("/"):
            raise CharterError(f"invalid load-bearing glob: {raw_glob!r}")
        normalized.append(glob)
    gates, stop = data["GATES"], data["STOP_IF"]
    if not isinstance(gates, dict) or set(gates) != _GATE_KEYS or not isinstance(stop, dict) or set(stop) != _STOP_KEYS:
        raise CharterError("invalid GATES or STOP_IF schema")
    max_lines, max_reviews = stop["max_changed_lines"], stop["max_pending_reviews"]
    if isinstance(max_lines, bool) or not isinstance(max_lines, int) or max_lines < 1 or isinstance(max_reviews, bool) or not isinstance(max_reviews, int) or max_reviews < 0:
        raise CharterError("invalid STOP_IF integer bounds")
    return Charter("ready", tier, tests, normalized,
                   Gates(_cmd(gates["build_cmd"], "build_cmd"), _cmd(gates["test_cmd"], "test_cmd"), _cmd(gates["lint_cmd"], "lint_cmd")),
                   StopIf(max_lines, max_reviews))


def _read_regular_utf8(path: Path, label: str) -> str:
    p = Path(path)
    try:
        if p.is_symlink() or not p.is_file(): raise CharterError(f"{label} missing or not a regular file")
        return p.read_text(encoding="utf-8")
    except CharterError: raise
    except (OSError, UnicodeDecodeError) as exc: raise CharterError(f"cannot read {label}: {exc}") from exc


def load_charter(path: Path) -> Charter:
    return parse_charter_dict(_parse_block(_extract_single_block(_read_regular_utf8(path, "charter"))))


def load_workspace_charter(workspace_path: Path) -> Charter | None:
    p = Path(workspace_path)
    if not p.exists() and not p.is_symlink(): return None
    data = _loads_strict(_read_regular_utf8(p, "workspace.json"))
    if not isinstance(data, dict): raise CharterError("workspace.json must be an object")
    return None if "charter" not in data else parse_charter_dict(data["charter"])


def had_baseline_charter(workdir: Path, base: str) -> bool:
    from .mutation import _diff_entries, _git_bytes
    merge_base, _, err = _diff_entries(Path(workdir), base)
    if err or not merge_base: return False
    if _git_bytes(Path(workdir), ["cat-file", "-e", f"{merge_base}:CHARTER.md"])[0] == 0: return True
    rc, raw, _ = _git_bytes(Path(workdir), ["show", f"{merge_base}:workspace.json"])
    if rc != 0: return False
    try:
        ws = json.loads(raw.decode("utf-8"))
        return isinstance(ws, dict) and "charter" in ws
    except (UnicodeDecodeError, json.JSONDecodeError):
        return True


def _match_glob(glob: str, path: str) -> bool:
    pat_segs, path_segs = tuple(s for s in glob.split("/") if s), tuple(s for s in path.split("/") if s)

    def _rec(pi: int, si: int) -> bool:
        if pi == len(pat_segs):
            return si == len(path_segs)
        if pat_segs[pi] == "**":
            return (si < len(path_segs)) if (pi == len(pat_segs) - 1 and len(pat_segs) > 1) else (_rec(pi + 1, si) or (si < len(path_segs) and _rec(pi, si + 1)))
        return si < len(path_segs) and fnmatch.fnmatchcase(path_segs[si], pat_segs[pi]) and _rec(pi + 1, si + 1)

    return _rec(0, 0)


def evaluate_paths(charter: Charter, changed_paths: Iterable[str]) -> PathEvaluation:
    matched: list[str] = []
    for raw in changed_paths:
        if not isinstance(raw, str):
            matched.append(repr(raw)); continue
        path = _norm_rel(raw)
        if not path or path.startswith("/") or ".." in path.split("/"):
            matched.append(raw); continue
        if any(_match_glob(g, path) for g in charter.load_bearing) and path not in matched:
            matched.append(path)
    return PathEvaluation(True, matched, "deep", "large", True) if matched else PathEvaluation(False, [], "full", "normal", charter.tier in ("oss", "client-production"))


def check_backpressure(charter: Charter, pending_review_count: int | None, changed_lines: int) -> BackpressureResult:
    failures: list[str] = []
    if isinstance(pending_review_count, bool) or not isinstance(pending_review_count, int) or pending_review_count < 0:
        failures.append("pending_review_count must be a non-negative int")
    elif pending_review_count > charter.stop_if.max_pending_reviews:
        failures.append(f"pending_review_count ({pending_review_count}) exceeds max_pending_reviews ({charter.stop_if.max_pending_reviews})")
    if isinstance(changed_lines, bool) or not isinstance(changed_lines, int) or changed_lines < 0:
        failures.append("changed_lines must be a non-negative int")
    elif changed_lines > charter.stop_if.max_changed_lines:
        failures.append(f"changed_lines ({changed_lines}) exceeds max_changed_lines ({charter.stop_if.max_changed_lines})")
    return BackpressureResult(not failures, failures)


def check_self_modification(workdir: Path, base: str, charter: Charter | None = None,
                            *, allow_policy_edit: bool = False) -> tuple[bool, str]:
    from .mutation import _diff_entries, _git_bytes
    merge_base, entries, error = _diff_entries(Path(workdir), base)
    if error or not merge_base: return False, error or "invalid base"
    if allow_policy_edit: return True, "policy edits explicitly allowed"
    extra = [g for g in (charter.load_bearing if charter else []) if any(k in g for k in ("CHARTER", "policy", ".factory", "gates", "workflows"))]
    for kind, paths in entries:
        for raw_p in paths:
            norm = _norm_rel(raw_p)
            if not any(_match_glob(g, norm) for g in (*PROTECTED_SELF_MOD_GLOBS, *extra)): continue
            if kind == "A" and norm == "CHARTER.md" and _git_bytes(Path(workdir), ["cat-file", "-e", f"{merge_base}:CHARTER.md"])[0] != 0:
                continue
            return False, f"protected policy/gate edit blocked ({kind}): {norm}"
    return True, "self-modification guard passed"
