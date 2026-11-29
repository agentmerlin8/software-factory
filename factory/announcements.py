"""Announcement coverage — the round-5 escape class (PRE-7).

Round 5: a successful add updated the list visually but announced nothing to
screen readers. Errors were covered (`role="alert"`), successes were not.

The general rule: **every state mutation a sighted user can see must be
announced to an assistive-tech user.** Error-only live regions are the common
failure shape — the author remembers the sad path and forgets the happy one.

This is a static check over the component source: it finds mutation handlers
and verifies a live region exists AND that success paths feed it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# A live region: role=status / aria-live (polite or assertive).
_LIVE_REGION = re.compile(
    r'role\s*=\s*["\']status["\']|aria-live\s*=\s*["\'](?:polite|assertive)["\']')
# Includes the conditional JSX form role={cond ? "alert" : undefined}, which
# is how error-only announcement is usually written.
_ASSERTIVE_ONLY = re.compile(
    r'role\s*=\s*["\']alert["\']|aria-live\s*=\s*["\']assertive["\']|'
    r'role\s*=\s*\{[^}]*["\']alert["\'][^}]*\}')

# Handlers that mutate persisted state (the store seam calls).
_STORE_MUTATION = re.compile(
    r"\b(addTask|saveTasks|deleteTask|removeTask|toggleTask|updateTask|"
    r"saveFilter|clearTasks)\s*\(")
_MUTATION = re.compile(
    r"\b(addTask|saveTasks|deleteTask|removeTask|toggleTask|updateTask|"
    r"setTasks|saveFilter|clearTasks)\s*\(")

# Evidence a success path announces: a setter feeding the live region.
_ANNOUNCE_SETTER = re.compile(
    r"\bset(Announcement|Status|Message|LiveMessage|Notice)\s*\(\s*[^)\s]")

# A flag that drives a CONDITIONAL assertive alert, e.g.
#   role={rejected || storageFailed ? "alert" : undefined}
# Any such flag left true after a successful mutation shows a stale error
# (TOD-2/3/4 recurring class: the shared alert prioritizes the flag).
_ALERT_FLAG_ROLE = re.compile(
    r'role\s*=\s*\{\s*([^}]*?)\s*\?\s*["\']alert["\']')
_VOID_TAG = re.compile(r"<\s*(?:input|br|hr|img|meta|link)\b", re.I)
_FALSY_LITS = {"null", "undefined", "false", '""', "''"}


def _scan_tsx(text: str) -> tuple[dict[int, int], list[tuple[int, int]]]:
    """Map every TSX `{` index to its matching `}` end-offset, respecting JS
    strings/escapes/comments, TypeScript `<T>` generics, and JSX text prose."""
    ends: dict[int, int] = {}
    stack, modes, quote, closing, i, n = [], ["js"], "", False, 0, len(text)
    while i < n:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = ""
        elif modes[-1] == "js" and text.startswith("//", i):
            nl = text.find("\n", i)
            i = n if nl < 0 else nl
            continue
        elif modes[-1] == "js" and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        elif c in "'\"`" and modes[-1] != "jsx":
            quote = c
        elif c == "{":
            stack.append(i)
            modes.append("js")
        elif c == "}" and modes[-1] != "tag":
            if stack:
                ends[stack.pop()] = i + 1
            if len(modes) > 1:
                modes.pop()
        elif modes[-1] == "tag" and text.startswith("/>", i):
            modes.pop()
            i += 2
            continue
        elif modes[-1] == "tag" and c == ">":
            modes.pop()
            if closing and modes[-1] == "jsx":
                modes.pop()
            elif not closing and not _VOID_TAG.search(text[text.rfind("<", 0, i):i]):
                modes.append("jsx")
        elif (c == "<" and (not i or not re.match(r"[A-Za-z0-9_$]", text[i - 1]))
              and re.match(r"</?[A-Za-z>]", text[i:i + 3])):
            closing = text.startswith("</", i)
            modes.append("tag")
        i += 1
    for open_idx in stack:
        ends[open_idx] = n
    return ends, sorted(ends.items())


def _expr_span(text: str, start: int, brace_ends: dict[int, int]) -> tuple[str, int, int]:
    """Extract a `{...}` block or concise arrow expression up to `,`/`;`/`)`/`}`."""
    i, n = start, len(text)
    while i < n and text[i].isspace():
        i += 1
    if i >= n:
        return "", i, i
    if text[i] == "{":
        hi = brace_ends.get(i, n)
        return text[i:hi], i, hi
    p = b = k = 0
    q = ""
    j = i
    while j < n:
        c = text[j]
        if q:
            if c == "\\":
                j += 2
                continue
            if c == q:
                q = ""
        elif text.startswith("//", j):
            nl = text.find("\n", j)
            j = n if nl < 0 else nl
            continue
        elif text.startswith("/*", j):
            end = text.find("*/", j + 2)
            j = n if end < 0 else end + 2
            continue
        elif c in "'\"`":
            q = c
        elif c == "(": p += 1
        elif c == ")":
            if p == 0 and b == 0 and k == 0:
                break
            p -= 1
        elif c == "{":
            j = brace_ends.get(j, j + 1)
            continue
        elif c == "}":
            if p == 0 and b == 0 and k == 0:
                break
            b = max(0, b - 1)
        elif c == "[": k += 1
        elif c == "]":
            if p == 0 and b == 0 and k == 0:
                break
            k -= 1
        elif p == 0 and b == 0 and k == 0 and c in ";,":
            break
        elif p == 0 and b == 0 and k == 0 and c == "\n":
            prefix = text[i:j].rstrip()
            if prefix and not prefix.endswith(("=>", "&&", "||", "?", ":", "+", "-")):
                break
        j += 1
    return text[i:j], i, j


def _declarations(text: str, brace_ends: dict[int, int], user_handlers: bool = False):
    ident = r"handle\w+" if user_handlers else r"[A-Za-z_$][\w$]*"
    patterns = (
        rf"function\s+({ident})\s*(\([^)]*\))\s*\{{",
        rf"const\s+({ident})\s*=\s*((?:\([^)]*\)|[A-Za-z_$][\w$]*))\s*=>",
    )
    for pat in patterns:
        for m in re.finditer(pat, text):
            body, lo, hi = _expr_span(text, m.end() - pat.endswith(r"\{"), brace_ends)
            if body:
                yield m.group(1), body, lo, hi, m.group(2), False
    if user_handlers:
        for m in re.finditer(r"on([A-Z]\w*)\s*=\s*\{\s*((?:\([^)]*\)|[A-Za-z_$][\w$]*))\s*=>", text):
            body, lo, hi = _expr_span(text, m.end(), brace_ends)
            if body:
                yield f"<inline on{m.group(1)}>", body, lo, hi, m.group(2), True


def _success_region(body: str) -> str:
    m = re.search(r"\}\s*catch\b", body)
    return body[:m.start()] if m else body


def _passive_callbacks(text: str, brace_ends: dict[int, int]) -> tuple[set[str], list[tuple[int, int]]]:
    names, spans, bindings = set(), [], set()
    event_props = [text[m.end() - 1:brace_ends.get(m.end() - 1, m.end())]
                   for m in re.finditer(r"on[A-Z]\w*\s*=\s*\{", text)]
    for m in re.finditer(r'addEventListener\s*\(\s*["\']storage["\']\s*,', text):
        arg, start, end = _expr_span(text, m.end(), brace_ends)
        cb = re.match(r"^(?:function\s*\([^)]*\)\s*\{|(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>)", arg)
        if cb:
            if not _STORE_MUTATION.search(arg):
                spans.append((start, end))
            bindings |= set(re.findall(r"=>\s*([A-Za-z_$][\w$]*)\s*\(", arg))
        else:
            id_m = re.match(r"^([A-Za-z_$][\w$]*)\b", arg)
            if id_m:
                bindings.add(id_m.group(1))
    for name, body, lo, hi, params, _ in _declarations(text, brace_ends):
        dual = any(re.search(r"\b" + re.escape(name) + r"\b", ep) for ep in event_props)
        if (name in bindings or "StorageEvent" in params) and not _STORE_MUTATION.search(body) and not dual:
            names.add(name)
            spans.append((lo, hi))
    return names, spans


def _top_pos(s: str, op: str) -> int:
    p = b = k = i = 0
    q = ""
    while i < len(s):
        c = s[i]
        if q:
            if c == "\\": i += 2; continue
            if c == q: q = ""
        elif c in "'\"`": q = c
        elif c == "(": p += 1
        elif c == ")": p = max(0, p - 1)
        elif c == "{": b += 1
        elif c == "}": b = max(0, b - 1)
        elif c == "[": k += 1
        elif c == "]": k = max(0, k - 1)
        elif p == b == k == 0 and s.startswith(op, i):
            return i
        i += 1
    return -1


def _unmount_literals(inner: str, state: str) -> set[str]:
    if "||" in inner or "&&" in inner or inner.startswith("!"):
        return set()
    if re.fullmatch(rf"(?:Boolean\s*\(\s*{re.escape(state)}\s*\)|!!\s*{re.escape(state)}|{re.escape(state)})", inner):
        return set(_FALSY_LITS)
    cmp_m = re.fullmatch(rf"(.+?)\s*(!==|===|!=|==)\s*(.+)", inner)
    if not cmp_m:
        return set()
    lhs, op, rhs = cmp_m.group(1).strip(), cmp_m.group(2), cmp_m.group(3).strip()
    other = rhs if lhs == state else (lhs if rhs == state else None)
    if other is None:
        return set()
    if op == "!==":
        return {other} if other in _FALSY_LITS else set()
    if op == "!=":
        if other in {"null", "undefined"}:
            return {"null", "undefined"}
        return {other} if other in _FALSY_LITS else set()
    return {"null", "undefined", "false"} if other not in _FALSY_LITS else set()


def _mount_guard(text: str, role_start: int, pairs: list[tuple[int, int]], states: dict[str, str]):
    enclosing = [(lo, hi) for lo, hi in pairs if lo < role_start < hi]
    for brace, guard_end in reversed(enclosing):
        region = text[brace + 1:role_start]
        q, both = _top_pos(region, "?"), _top_pos(region, "&&")
        subtree_end = guard_end
        if q >= 0 and (both < 0 or q < both):
            if _top_pos(region[q + 1:], ":") >= 0:
                continue
            cond = region[:q]
            if (re.match(r"^\s*!", cond.strip(" ()"))
                    or re.search(r"(?<!!)(?:===|==)\s*(?:null|undefined|false|['\"]['\"])", cond)):
                continue
            full_after_q = text[brace + 1 + q + 1:guard_end - 1]
            colon_full = _top_pos(full_after_q, ":")
            if colon_full >= 0:
                subtree_end = brace + 1 + q + 1 + colon_full
        elif both >= 0:
            cond = region[:both]
        else:
            continue
        if ".map(" in cond:
            continue
        inner = cond.strip()
        while inner.startswith("(") and inner.endswith(")") and _top_pos(inner[1:-1], ")") < 0:
            inner = inner[1:-1].strip()
        names = [n for n in dict.fromkeys(re.findall(r"[A-Za-z_$][\w$]*", inner)) if n in states]
        if names:
            setters = list(dict.fromkeys(states[n] for n in names))
            unmounts = _unmount_literals(inner, names[0]) if len(names) == 1 else set()
            return names, setters, unmounts, (brace, subtree_end)
    return [], [], set(), None


def check_stale_alert_flags(text: str, name: str, brace_ends: dict[int, int] | None = None,
                            pairs: list[tuple[int, int]] | None = None) -> list[str]:
    """Every flag gating a conditional assertive alert must be cleared on
    every mutation handler's success path — else a successful mutation
    leaves a stale error visible (and assertively announced)."""
    if brace_ends is None or pairs is None:
        brace_ends, pairs = _scan_tsx(text)
    states = dict(re.findall(r"const\s*\[\s*(\w+)\s*,\s*(\w+)\s*\]\s*=\s*useState", text))
    alerts = []
    for m in _ALERT_FLAG_ROLE.finditer(text):
        flags = set(re.findall(r"[A-Za-z_$][\w$]*", m.group(1))) - {"true", "false", "null", "undefined", "alert"}
        alerts.append((flags, *_mount_guard(text, m.start(), pairs, states)))
    if not alerts:
        return []
    passive, _ = _passive_callbacks(text, brace_ends)
    handlers = [(h, b, lo, inl) for h, b, lo, _, _, inl in _declarations(text, brace_ends, True)
                if h not in passive and _MUTATION.search(b)]
    failures = []
    for hname, body, h_lo, is_inline in handlers:
        success = _success_region(body)
        for flags, guards, setters, unmounts, span in alerts:
            if guards and span is not None:
                g_lo, g_hi = span
                in_subtree = (g_lo <= h_lo < g_hi) if is_inline else bool(
                    re.search(r"\b" + re.escape(hname) + r"\b", text[g_lo:g_hi]))
                touches = any(re.search(r"\b" + re.escape(x) + r"\b", body)
                              for x in flags | set(guards) | set(setters)
                              | {"set" + f[0].upper() + f[1:] for f in flags})
                if not in_subtree and not touches:
                    continue
                if unmounts:
                    lits = "|".join(re.escape(v) for v in sorted(unmounts))
                    if re.search(rf"\b{re.escape(setters[0])}\s*\(\s*(?:{lits})\s*\)", success):
                        continue
            for flag in sorted(flags):
                if not re.search(r"\bset" + flag[0].upper() + re.escape(flag[1:]) + r"\s*\(\s*false\s*\)", success):
                    failures.append(f"{name}: {hname} mutates state but its success path never clears '{flag}' — stale alert")
    return failures


@dataclass
class AnnouncementResult:
    passed: bool
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def named_failures(self) -> str:
        return "; ".join(self.failures) if self.failures else "none"


def check_file(path: Path) -> AnnouncementResult:
    """A component that mutates state must announce success, not just errors."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return AnnouncementResult(False, [f"{p.name}: unreadable/decode failure"])
    failures: list[str] = []
    warnings: list[str] = []
    brace_ends, pairs = _scan_tsx(text)
    _, passive_spans = _passive_callbacks(text, brace_ends)
    active_text = text
    for lo, hi in sorted(passive_spans, reverse=True):
        active_text = active_text[:lo] + " " * (hi - lo) + active_text[hi:]
    if not _STORE_MUTATION.search(text) and not _MUTATION.search(active_text):
        return AnnouncementResult(True)  # no mutations, nothing to announce

    has_live = bool(_LIVE_REGION.search(text))
    has_assertive_only = bool(_ASSERTIVE_ONLY.search(text)) and not has_live

    if not has_live:
        if has_assertive_only:
            failures.append(
                f"{p.name}: mutates state and has an ASSERTIVE error region but "
                f"NO polite status/aria-live region — successful mutations are "
                f"silent to screen readers (error-only announcement)")
        else:
            failures.append(
                f"{p.name}: mutates state but declares NO live region "
                f"(role=status / aria-live) — changes are invisible to "
                f"assistive tech")
        return AnnouncementResult(False, failures, warnings)

    if not _ANNOUNCE_SETTER.search(text):
        failures.append(
            f"{p.name}: has a live region but nothing feeds it on success "
            f"(no announcement setter call) — an empty live region announces "
            f"nothing")

    # TOD-4 round-1 class (recurred across TOD-2/3/4): a flag gating the
    # shared assertive alert must be cleared on every mutation success path.
    failures.extend(check_stale_alert_flags(text, p.name, brace_ends, pairs))

    return AnnouncementResult(passed=not failures, failures=failures,
                              warnings=warnings)


def check_tree(root: Path, glob: str = "src/**/*.tsx") -> AnnouncementResult:
    failures: list[str] = []
    warnings: list[str] = []
    for p in sorted(Path(root).glob(glob)):
        if ".test." in p.name:
            continue
        r = check_file(p)
        failures.extend(r.failures)
        warnings.extend(r.warnings)
    return AnnouncementResult(passed=not failures, failures=failures,
                              warnings=warnings)
