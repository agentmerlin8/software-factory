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


def _body_at(text: str, start: int) -> tuple[str, int, int]:
    """Extract a brace-balanced block or braceless arrow expression."""
    i = start
    while i < len(text) and text[i].isspace(): i += 1
    if i >= len(text): return "", i, i
    if text[i] != "{":
        end = min((n for n in (text.find(";", i), text.find("\n", i)) if n >= 0), default=len(text))
        return text[i:end], i, end
    depth = 0
    for j in range(i, len(text)):
        depth += (text[j] == "{") - (text[j] == "}")
        if depth == 0: return text[i:j + 1], i, j + 1
    return text[i:], i, len(text)


def _declarations(text: str, user_handlers: bool = False):
    """Named handler bodies, plus positions and parameter signatures."""
    ident = r"handle\w+" if user_handlers else r"[A-Za-z_$][\w$]*"
    patterns = (rf"function\s+({ident})\s*(\([^)]*\))\s*\{{", rf"const\s+({ident})\s*=\s*((?:\([^)]*\)|[A-Za-z_$][\w$]*))\s*=>")
    for pattern in patterns:
        for m in re.finditer(pattern, text):
            body, lo, hi = _body_at(text, m.end() - (pattern.endswith(r"\{")))
            if body: yield m.group(1), body, lo, hi, m.group(2)
    if user_handlers:
        for m in re.finditer(r"on([A-Z]\w*)\s*=\s*\{\s*((?:\([^)]*\)|[A-Za-z_$][\w$]*))\s*=>", text):
            body, lo, hi = _body_at(text, m.end())
            if body: yield f"<inline on{m.group(1)}>", body, lo, hi, m.group(2)


def _success_region(body: str) -> str:
    """The handler body up to its failure branch (`} catch {`), or all of it.
    Mutation handlers without try/catch are entirely success path."""
    idx = body.find("} catch")
    return body[:idx] if idx != -1 else body


def _passive_callbacks(text: str) -> tuple[set[str], list[tuple[int, int]]]:
    names, spans, bindings = set(), [], set()
    for m in re.finditer(r'addEventListener\s*\(\s*["\']storage["\']\s*,', text):
        lo = m.end()
        callback = re.match(r"\s*(?:function\s*\([^)]*\)\s*\{|(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>)", text[lo:])
        if callback:
            body, start, end = _body_at(text, lo + callback.end() - (text[lo + callback.end() - 1] == "{"))
            if not _STORE_MUTATION.search(body): spans.append((start, end))
        arg = text[lo:text.find("\n", lo) if text.find("\n", lo) >= 0 else len(text)]
        bindings |= set(re.findall(r"^\s*([A-Za-z_$][\w$]*)", arg)) | set(re.findall(r"=>\s*([A-Za-z_$][\w$]*)\s*\(", arg))
    for name, body, lo, hi, params in _declarations(text):
        dual = re.search(r"on[A-Z]\w*\s*=\s*\{[^}]*\b" + re.escape(name) + r"\b", text)
        if (name in bindings or "StorageEvent" in params) and not _STORE_MUTATION.search(body) and not dual:
            names.add(name); spans.append((lo, hi))
    return names, spans


def _active_mutation_handlers(text: str):
    passive, _ = _passive_callbacks(text)
    return [(name, body) for name, body, _, _, _ in _declarations(text, True)
            if name not in passive and _MUTATION.search(body)]


def _component_has_mutation(text: str) -> bool:
    if _STORE_MUTATION.search(text): return True
    _, spans = _passive_callbacks(text)
    for lo, hi in sorted(spans, reverse=True): text = text[:lo] + " " * (hi - lo) + text[hi:]
    return bool(_MUTATION.search(text))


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
        elif p == b == k == 0 and s.startswith(op, i): return i
        i += 1
    return -1


def _mount_guard(text: str, role_start: int):
    stack, modes, quote, closing, i = [], ["js"], "", False, 0
    while i < role_start:
        c = text[i]
        if quote:
            if c == "\\": i += 2; continue
            if c == quote: quote = ""
        elif modes[-1] == "js" and text.startswith("//", i):
            nl = text.find("\n", i); i = role_start if nl < 0 or nl >= role_start else nl; continue
        elif modes[-1] == "js" and text.startswith("/*", i):
            end = text.find("*/", i + 2); i = role_start if end < 0 or end + 2 >= role_start else end + 2; continue
        elif c in "'\"`" and modes[-1] != "jsx": quote = c
        elif c == "{": stack.append(i); modes.append("js")
        elif c == "}" and modes[-1] != "tag":
            if stack: stack.pop()
            if len(modes) > 1: modes.pop()
        elif modes[-1] == "tag" and text.startswith("/>", i): modes.pop(); i += 2; continue
        elif modes[-1] == "tag" and c == ">":
            modes.pop()
            if closing and modes[-1] == "jsx": modes.pop()
            elif not closing and not re.search(r"<\s*(?:input|br|hr|img|meta|link)\b", text[text.rfind("<", 0, i):i], re.I): modes.append("jsx")
        elif c == "<" and (not i or not re.match(r"[A-Za-z0-9_$]", text[i - 1])) and re.match(r"</?[A-Za-z>]", text[i:i + 3]):
            closing = text.startswith("</", i); modes.append("tag")
        i += 1
    states = dict(re.findall(r"const\s*\[\s*(\w+)\s*,\s*(\w+)\s*\]\s*=\s*useState", text))
    for brace in reversed(stack):
        region = text[brace + 1:role_start]
        if ".map(" in region: continue
        q, both = _top_pos(region, "?"), _top_pos(region, "&&")
        if q >= 0 and (both < 0 or q < both):
            if _top_pos(region[q + 1:], ":") >= 0: continue
            cond = region[:q]
            if re.match(r"^\s*!", cond.strip(" ()")) or re.search(r"(?<!!)(?:===|==)\s*(?:null|undefined|false|['\"]['\"])", cond): continue
        elif both >= 0: cond = region[:both]
        else: continue
        inner = cond.strip().strip("()").strip()
        falsy_keeps_mounted = bool(inner.startswith("!") or re.search(r"(?<!!)(?:===|==)\s*(?:null|undefined|false|['\"]['\"])", inner)
                                   or re.search(r"\b(?:null|undefined|false|['\"]['\"])\s*(?:===|==)", inner))
        names = [n for n in dict.fromkeys(re.findall(r"[A-Za-z_$][\w$]*", inner)) if n in states]
        if names:
            setters = list(dict.fromkeys(states[n] for n in names))
            can_unmount = (not falsy_keeps_mounted and "||" not in inner and len(setters) == 1 and
                           not re.search(r"!==?\s*(?!null\b|undefined\b|false\b|['\"]['\"])\S", inner))
            return names, setters, can_unmount
    return [], [], False


def check_stale_alert_flags(text: str, name: str) -> list[str]:
    """Every flag gating a conditional assertive alert must be cleared on
    every mutation handler's success path — else a successful mutation
    leaves a stale error visible (and assertively announced)."""
    alerts = []
    for m in _ALERT_FLAG_ROLE.finditer(text):
        flags = set(re.findall(r"[A-Za-z_$][\w$]*", m.group(1))) - {"true", "false", "null", "undefined", "alert"}
        alerts.append((flags, *_mount_guard(text, m.start())))
    failures = []
    for hname, body in _active_mutation_handlers(text):
        success = _success_region(body)
        for flags, guards, setters, can_unmount in alerts:
            if guards:
                if not any(re.search(r"\b" + re.escape(x) + r"\b", body) for x in flags | set(guards) | set(setters)): continue
                if can_unmount and re.search(r"\b" + re.escape(setters[0]) + r"\s*\(\s*(?:null|undefined|false|[\"'][\"'])\s*\)", success): continue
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

    if not _component_has_mutation(text):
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
    failures.extend(check_stale_alert_flags(text, p.name))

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
