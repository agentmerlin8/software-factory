"""Story-spec checks — deterministic intake/planning rules (PRE-3, PRE-4).

A defect that originates in the SPECIFICATION cannot be caught by a coder
who builds exactly what was asked. TOD-1 had four happy-path ACs and no
failure-path AC, so nothing tested the storage-throws path.

These checks run at planning time, before any dispatch is sealed.
"""
from __future__ import annotations

import itertools
import re
import stat
from dataclasses import dataclass, field
from pathlib import Path

# Signals that a story touches a fallible boundary.
IO_SIGNALS = re.compile(
    r"\b(localStorage|sessionStorage|IndexedDB|fetch|XMLHttpRequest|axios|"
    r"persist\w*|storage|network|request|upload|download|parse|JSON\.parse|"
    r"readFile|writeFile|database|query|socket|quota)\b", re.I)

# Signals that a failure-mode AC is present. Must describe a SYSTEM/BOUNDARY
# failure, not user-input validation: "empty input is rejected" is an input
# rule, NOT failure handling (that false negative let TOD-1 through).
FAILURE_AC = re.compile(
    r"\b(fails?|failed|failure|throws?|throwing|unavailable|blocked|"
    r"quota|offline|timeout|timed out|corrupt\w*|denied|unwritable|"
    r"read-only|out of (?:space|memory)|error (?:message|state|feedback)|"
    r"storage (?:error|fail\w*)|network (?:error|fail\w*)|"
    r"retry|graceful\w*|degrade\w*|unreadable|unparseable|"
    r"falls? back|fallback|instead of crashing|invalid (?:stored|data|value|"
    r"json|state|input data))\b", re.I)

MAX_ACS = 6  # slice law (DEC-023)


class DecompositionError(ValueError):
    """Raised when a Feature DECOMPOSITION.md cannot be loaded or parsed."""


@dataclass
class SpecResult:
    passed: bool
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def named_failures(self) -> str:
        return "; ".join(self.failures) if self.failures else "none"


def _acceptance_section(text: str) -> str:
    m = re.search(r"##\s*Acceptance criteria(.*?)(?=\n##|\Z)", text, re.S | re.I)
    return m.group(1) if m else ""


def check_story(text: str) -> SpecResult:
    """Validate a story spec before it may be dispatched."""
    failures: list[str] = []
    warnings: list[str] = []

    acs = _acceptance_section(text)
    if not acs.strip():
        failures.append("no 'Acceptance criteria' section")
        return SpecResult(False, failures, warnings)

    numbered = re.findall(r"^\s*\d+\.\s+\S", acs, re.M)
    if not numbered:
        failures.append("acceptance criteria are not numbered/testable")
    elif len(numbered) > MAX_ACS:
        failures.append(
            f"{len(numbered)} ACs exceeds the slice limit ({MAX_ACS}); split the story")

    # PRE-3: fallible boundary requires a failure-mode AC
    touches_io = bool(IO_SIGNALS.search(text))
    has_failure_ac = bool(FAILURE_AC.search(acs))
    if touches_io and not has_failure_ac:
        failures.append(
            "story touches a fallible boundary (I/O/storage/parse) but has NO "
            "failure-mode AC — add one ('when X fails, the user sees Y and "
            "loses no data')")

    if not re.search(r"##\s*Manifest", text, re.I):
        failures.append("no Manifest section (scope cannot be gated)")

    if not re.search(r"##\s*Named tests", text, re.I):
        warnings.append("no 'Named tests' section; the gate cannot verify test intent")

    return SpecResult(passed=not failures, failures=failures, warnings=warnings)


def load_decomposition(path: Path) -> str:
    p = Path(path)
    try:
        if p.is_symlink() or not stat.S_ISREG(p.lstat().st_mode):
            raise DecompositionError(f"DECOMPOSITION.md is not a regular file: {p}")
        return p.read_text(encoding="utf-8")
    except DecompositionError:
        raise
    except (OSError, UnicodeDecodeError) as exc:
        raise DecompositionError(f"cannot read DECOMPOSITION.md: {exc}") from exc

def _strip_fences(text: str) -> str:
    out, ch, n = [], "", 0
    for ln in text.splitlines(keepends=True):
        core = ln.rstrip("\r\n")
        if not ch and (m := re.match(r"^ {0,3}(`{3,}(?=[^`]*$)|~{3,})", core)):
            ch, n = m.group(1)[0], len(m.group(1))
            out.append("\n")
        elif ch:
            if re.match(rf"^ {{0,3}}{re.escape(ch)}{{{n},}}[ \t]*$", core):
                ch, n = "", 0
            out.append("\n")
        else:
            out.append(ln)
    return "".join(out)

def _is_table_line(s: str) -> bool:
    return not s.startswith("###") and (s.startswith("|") or "|" in re.sub(r"(`+).*?\1|\\.", "", s))

def _split_md_row(line: str) -> list[str]:
    s = line.strip()
    bs = (len(s[:-1]) - len(s[:-1].rstrip("\\"))) if len(s) >= 2 else 0
    if len(s) < 2 or not (s.startswith("|") and s.endswith("|")) or bs % 2 == 1:
        raise DecompositionError("malformed markdown table row")
    inner, cells, buf, i, n, tick = s[1:-1], [], [], 0, len(s) - 2, 0
    while i < n:
        c = inner[i]
        if not tick and c == "\\":
            run = len(inner[i:]) - len(inner[i:].lstrip("\\"))
            buf.append("\\" * (run // 2))
            i += run
            if run % 2 == 1 and i < n:
                buf.append(inner[i] if inner[i] in ("|", "`", "\\") else "\\" + inner[i])
                i += 1
        elif c == "`":
            run = len(inner[i:]) - len(inner[i:].lstrip("`"))
            buf.append("`" * run)
            tick = 0 if tick == run else (tick or run)
            i += run
        elif not tick and c == "|":
            cells.append("".join(buf).strip())
            buf, i = [], i + 1
        else:
            buf.append(c)
            i += 1
    if tick:
        raise DecompositionError("unclosed inline code span in decisions table")
    return cells + ["".join(buf).strip()]

def _parse_decisions_table(text: str) -> list[dict]:
    if not isinstance(text, str):
        raise DecompositionError("decomposition text must be a string")
    clean = _strip_fences(text)
    matches = list(re.finditer(r"^##\s+Resolved vs\.?\s+Escalated Decisions\s*$", clean, re.M | re.I))
    if len(matches) != 1:
        raise DecompositionError("expected exactly one '## Resolved vs. Escalated Decisions' section")
    rest = clean[matches[0].end():]
    nxt = re.search(r"^#{1,2}\s+", rest, re.M)
    sec_lines = [ln.strip() for ln in (rest[:nxt.start()] if nxt else rest).splitlines()]
    tbls = [list(g) for k, g in itertools.groupby(sec_lines, key=_is_table_line) if k]
    if len(tbls) != 1 or len(tbls[0]) < 3:
        raise DecompositionError("decisions section must contain one valid markdown table with >=1 row")
    tbl, want = tbls[0], ["question", "disposition", "decision / evidence", "impact if wrong"]
    if [h.strip().lower() for h in _split_md_row(tbl[0])] != want:
        raise DecompositionError("decisions table must have columns: Question | Disposition | Decision / Evidence | Impact If Wrong")
    sep = _split_md_row(tbl[1])
    if len(sep) != 4 or any(not re.fullmatch(r":?-{3,}:?", c.strip()) for c in sep):
        raise DecompositionError("malformed decisions table separator row")
    rows: list[dict] = []
    for raw_line in tbl[2:]:
        if len(cells := _split_md_row(raw_line)) != 4:
            raise DecompositionError("decisions table row must have exactly 4 cells")
        q, raw_disp, ev, imp = cells
        d = raw_disp.strip()
        d = d[1:-1].strip() if len(d) >= 2 and d.startswith("`") and d.endswith("`") and "`" not in d[1:-1] else d
        if d not in ("RESOLVED", "ESCALATED") or any(not c.strip("` \t") for c in (q, d, ev, imp)):
            raise DecompositionError(f"invalid or empty decision row (disposition={raw_disp!r})")
        rows.append({"question": q, "disposition": d, "decision_evidence": ev, "impact_if_wrong": imp})
    return rows

def _has_prose(sec_match: re.Match | None) -> bool:
    return bool(sec_match and any(ln.strip() and not ln.lstrip().startswith("#") for ln in sec_match.group(1).splitlines()))

def check_decomposition(text: str) -> SpecResult:
    if not isinstance(text, str) or not text.strip():
        return SpecResult(False, ["decomposition text is empty or not a string"])
    clean, failures = _strip_fences(text), []
    dep_in = re.search(r"^[ \t]*(?:[-*][ \t]+)?(?:\*\*|__)?Dependency order(?:\*\*|__)?[ \t]*:[ \t]*(?:\*\*|__)?[ \t]*([^\s#].*)$", clean, re.M | re.I)
    dep_sec = re.search(r"^##\s+Dependency Order\b[^\n]*\n([\s\S]*?)(?=^#{1,2}\s+|\Z)", clean, re.M | re.I)
    if not ((dep_in and dep_in.group(1).strip("*_` \t")) or _has_prose(dep_sec)):
        failures.append("missing non-empty dependency order declaration")
    seam = re.search(r"^##\s+Shared Seam Contracts\b[^\n]*\n([\s\S]*?)(?=^#{1,2}\s+|\Z)", clean, re.M | re.I)
    if not _has_prose(seam):
        failures.append("missing non-empty 'Shared Seam Contracts' section")
    try:
        _parse_decisions_table(text)
    except DecompositionError as exc:
        failures.append(str(exc))
    return SpecResult(passed=not failures, failures=failures)

def extract_escalations(text: str) -> list[dict]:
    return [r for r in _parse_decisions_table(text) if r["disposition"] == "ESCALATED"]
