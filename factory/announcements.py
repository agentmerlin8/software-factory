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


def _skip_js(text: str, i: int, q: str) -> tuple[int, str, bool]:
    n, c = len(text), text[i]
    if q:
        return (min(n, i + 2), q, True) if c == "\\" else (i + 1, "" if c == q else q, True)
    if text.startswith("//", i):
        nl = text.find("\n", i)
        return (n if nl < 0 else nl), "", True
    if text.startswith("/*", i):
        end = text.find("*/", i + 2)
        return (n if end < 0 else end + 2), "", True
    return (i + 1, c, True) if c in "'\"`" else (i, "", False)


def _scan_tsx(text: str):
    ends: dict[int, int] = {}
    paren_ends: dict[int, int] = {}
    ops: dict[int, list[tuple[str, int, int]]] = {}
    stack, pstacks, bdepths, modes, q, closing, i, n = [], [], [], ["js"], "", False, 0, len(text)
    while i < n:
        c = text[i]
        if q or (modes[-1] == "js" and (text.startswith(("//", "/*"), i) or c in "'\"`")):
            i, q, _ = _skip_js(text, i, q); continue
        if modes[-1] == "tag" and c in "'\"": q = c
        elif c == "{":
            stack.append(i); pstacks.append([]); bdepths.append(0); ops[i] = []; modes.append("js")
        elif c == "}" and modes[-1] != "tag":
            if stack: ends[stack.pop()] = i + 1; pstacks.pop(); bdepths.pop()
            if len(modes) > 1: modes.pop()
        elif modes[-1] == "tag" and text.startswith("/>", i):
            modes.pop(); i += 2; continue
        elif modes[-1] == "tag" and c == ">":
            modes.pop()
            if closing and modes[-1] == "jsx": modes.pop()
            elif not closing and not _VOID_TAG.search(text[text.rfind("<", 0, i):i]): modes.append("jsx")
        elif (c == "<" and re.match(r"</?[A-Za-z>]", text[i:i + 3])
              and (text.startswith("</", i) or modes[-1] == "jsx" or not i or not re.match(r"[A-Za-z0-9_$]", text[i - 1]))):
            closing = text.startswith("</", i); modes.append("tag")
        elif modes[-1] == "js" and stack:
            if c == "(": pstacks[-1].append(i)
            elif c == ")" and pstacks[-1]: paren_ends[pstacks[-1].pop()] = i + 1
            elif c == "[": bdepths[-1] += 1
            elif c == "]": bdepths[-1] = max(0, bdepths[-1] - 1)
            elif bdepths[-1] == 0:
                pd = len(pstacks[-1])
                if text.startswith("?.", i): i += 2; continue
                hit = next((t for t in ("&&", "||", "??") if text.startswith(t, i)), "")
                if hit: ops[stack[-1]].append((hit, i, pd)); i += 2; continue
                if c in "?:": ops[stack[-1]].append((c, i, pd))
        i += 1
    for open_idx in stack: ends[open_idx] = n
    return ends, sorted(ends.items()), ops, paren_ends


def _balanced(text: str, start: int, open_ch: str, close_ch: str) -> int:
    if start >= len(text) or text[start] != open_ch: return -1
    depth, q, i, n = 0, "", start, len(text)
    while i < n:
        nxt, q, skipped = _skip_js(text, i, q)
        if skipped: i = nxt; continue
        depth += (text[i] == open_ch) - (text[i] == close_ch)
        if depth == 0: return i + 1
        i += 1
    return -1


def _expr_span(text: str, start: int, brace_ends: dict[int, int]) -> tuple[str, int, int]:
    i, n = start, len(text)
    while i < n and text[i].isspace(): i += 1
    if i >= n: return "", i, i
    if text[i] == "{":
        hi = brace_ends.get(i, n)
        return text[i:hi], i, hi
    p, k, q, j = 0, 0, "", i
    while j < n:
        nxt, q, skipped = _skip_js(text, j, q)
        if skipped: j = nxt; continue
        c = text[j]
        if c == "(": p += 1
        elif c == ")":
            if p == 0 and k == 0: break
            p -= 1
        elif c == "{": j = brace_ends.get(j, j + 1); continue
        elif c == "}" and p == 0 and k == 0: break
        elif c == "[": k += 1
        elif c == "]":
            if p == 0 and k == 0: break
            k -= 1
        elif p == 0 and k == 0 and c in ";,": break
        elif p == 0 and k == 0 and c == "\n":
            pref = text[i:j].rstrip()
            if pref and not pref.endswith(("=>", "&&", "||", "?", ":", "+", "-")): break
        j += 1
    return text[i:j], i, j


def _skip_ts_type(text: str, pos: int, target: str) -> int:
    i, n = pos, len(text)
    while i < n and text[i].isspace(): i += 1
    if i >= n or text[i] != ":": return i
    i += 1
    while i < n and text[i].isspace(): i += 1
    if target == "{" and i < n and text[i] == "{":
        i = _balanced(text, i, "{", "}")
        if i < 0: return -1
    p = a = b = k = 0
    q = ""
    while i < n:
        nxt, q, skipped = _skip_js(text, i, q)
        if skipped: i = nxt; continue
        c = text[i]
        if p == a == b == k == 0:
            if target == "=>" and text.startswith("=>", i): return i
            if target == "{" and c == "{": return i
            if target == "=" and c == "=" and not text.startswith(("=>", "=="), i) and text[i - 1] not in "!<>=":
                return i
        if c == "(": p += 1
        elif c == ")": p = max(0, p - 1)
        elif c == "<": a += 1
        elif c == ">" and not text.startswith("=>", i - 1): a = max(0, a - 1)
        elif c == "{": b += 1
        elif c == "}": b = max(0, b - 1)
        elif c == "[": k += 1
        elif c == "]": k = max(0, k - 1)
        elif p == a == b == k == 0 and c == ";": break
        i += 1
    return -1


def _parse_callable(text: str, pos: int, brace_ends: dict[int, int]):
    n, i = len(text), pos
    while i < n and text[i].isspace(): i += 1
    start_i = i
    m_async = re.match(r"async\b(?:\s+|$)", text[i:])
    if m_async: i += m_async.end()
    m_fn = re.match(r"function\b\s*(?:[A-Za-z_$][\w$]*\s*)?", text[i:])
    if m_fn:
        j = i + m_fn.end()
        if j < n and text[j] == "<":
            j = _balanced(text, j, "<", ">")
            if j < 0: return None
        while j < n and text[j].isspace(): j += 1
        p_end = _balanced(text, j, "(", ")")
        if p_end < 0: return None
        b_pos = _skip_ts_type(text, p_end, "{")
        if b_pos < 0 or b_pos >= n or text[b_pos] != "{": return None
        body, _, hi = _expr_span(text, b_pos, brace_ends)
        return text[j:p_end], body, start_i, hi
    j = i
    if j < n and text[j] == "<":
        cand = _balanced(text, j, "<", ">")
        if cand > 0:
            j = cand
            while j < n and text[j].isspace(): j += 1
    if j < n and text[j] == "(":
        p_end = _balanced(text, j, "(", ")")
        if p_end < 0: return None
        params, a_pos = text[j:p_end], _skip_ts_type(text, p_end, "=>")
    else:
        m_id = re.match(r"([A-Za-z_$][\w$]*)", text[j:])
        if not m_id or m_id.group(1) in {"async", "function", "return", "new", "typeof", "void"}: return None
        params, a_pos = m_id.group(1), j + m_id.end()
    if a_pos < 0: return None
    while a_pos < n and text[a_pos].isspace(): a_pos += 1
    if not text.startswith("=>", a_pos): return None
    body, _, hi = _expr_span(text, a_pos + 2, brace_ends)
    return (params, body, start_i, hi) if body else None


def _declarations(text: str, brace_ends: dict[int, int], user_handlers: bool = False):
    ident = r"handle\w+" if user_handlers else r"[A-Za-z_$][\w$]*"
    for m in re.finditer(rf"\b(?:async\s+)?function\s+({ident})\b", text):
        parsed = _parse_callable(text, m.start(), brace_ends)
        if parsed: yield m.group(1), parsed[1], parsed[2], parsed[3], parsed[0], False
    for m in re.finditer(rf"\b(?:const|let|var)\s+({ident})\b", text):
        eq = _skip_ts_type(text, m.end(), "=")
        if eq < 0: continue
        while eq < len(text) and text[eq].isspace(): eq += 1
        if eq >= len(text) or text[eq] != "=" or text.startswith(("==", "=>"), eq): continue
        parsed = _parse_callable(text, eq + 1, brace_ends)
        if parsed: yield m.group(1), parsed[1], m.start(), parsed[3], parsed[0], False
    if user_handlers:
        for m in re.finditer(r"on([A-Z]\w*)\s*=\s*\{", text):
            parsed = _parse_callable(text, m.end(), brace_ends)
            if parsed: yield f"<inline on{m.group(1)}>", parsed[1], parsed[2], parsed[3], parsed[0], True


def _passive_callbacks(text: str, brace_ends: dict[int, int]) -> tuple[set[str], list[tuple[int, int]]]:
    names, spans, bindings, reg_spans = set(), [], set(), []
    for m in re.finditer(r'(?:add|remove)EventListener\s*\(\s*["\']storage["\']\s*,', text):
        is_add = m.group(0).startswith("add")
        cb = _parse_callable(text, m.end(), brace_ends) if is_add else None
        if cb:
            reg_spans.append((m.start(), cb[3]))
            if not _STORE_MUTATION.search(cb[1]): spans.append((cb[2], cb[3]))
            bindings |= set(re.findall(r"\b([A-Za-z_$][\w$]*)\s*\(", cb[1]))
        else:
            arg, a_lo, a_hi = _expr_span(text, m.end(), brace_ends)
            reg_spans.append((m.start(), a_hi))
            id_m = re.match(r"^([A-Za-z_$][\w$]*)\b", arg)
            if is_add and id_m: bindings.add(id_m.group(1))
    for name, body, lo, hi, params, _ in _declarations(text, brace_ends):
        masked = text
        for s_lo, s_hi in sorted([(lo, hi), *reg_spans], reverse=True):
            masked = masked[:s_lo] + " " * (s_hi - s_lo) + masked[s_hi:]
        used_outside = bool(re.search(r"\b" + re.escape(name) + r"\b", masked))
        pure_storage_param = bool(re.search(r"\bStorageEvent\b", params)) and "|" not in params
        if (name in bindings or pure_storage_param) and not _STORE_MUTATION.search(body) and not used_outside:
            names.add(name); spans.append((lo, hi))
    return names, spans


def _unmount_literals(inner: str, state: str) -> set[str]:
    if "||" in inner or "&&" in inner or inner.startswith("!"): return set()
    if re.fullmatch(rf"(?:Boolean\s*\(\s*{re.escape(state)}\s*\)|!!\s*{re.escape(state)}|{re.escape(state)})", inner):
        return set(_FALSY_LITS)
    cmp_m = re.fullmatch(rf"(.+?)\s*(!==|===|!=|==)\s*(.+)", inner)
    if not cmp_m: return set()
    lhs, op, rhs = cmp_m.group(1).strip(), cmp_m.group(2), cmp_m.group(3).strip()
    other = rhs if lhs == state else (lhs if rhs == state else None)
    if other is None: return set()
    if op == "!==": return {other} if other in _FALSY_LITS else set()
    if op == "!=": return {"null", "undefined"} if other in {"null", "undefined"} else set()
    if op == "===" and re.fullmatch(r'(?:"[^"]+"|\'[^\']+\'|true|[1-9]\d*)', other):
        return {"null", "undefined"}
    return set()


def _guaranteed_unmount(success: str, setter: str, unmounts: set[str]) -> bool:
    mut_m = _MUTATION.search(success) if unmounts else None
    if not mut_m: return False
    post = [m for m in re.finditer(rf"\b{re.escape(setter)}\s*\(\s*([^)]*?)\s*\)", success) if m.start() >= mut_m.start()]
    if not post or post[-1].group(1).strip() not in unmounts: return False
    target, i, n = post[-1], 0, post[-1].start()
    while i < n and success[i].isspace(): i += 1
    if i < n and success[i] == "{": i += 1
    depth, pdepth, try_depths, q, stmt_start, mut_seen = 1, 0, set(), "", i, False
    while i < n:
        nxt, q, skipped = _skip_js(success, i, q)
        if skipped: i = nxt; continue
        c = success[i]
        if c == "(": pdepth += 1
        elif c == ")": pdepth = max(0, pdepth - 1)
        elif c == "{":
            hdr = success[stmt_start:i].strip()
            depth += 1
            if hdr == "try" and (depth - 1 == 1 or (depth - 1) in try_depths): try_depths.add(depth)
            stmt_start = i + 1
        elif c == "}":
            stmt = success[stmt_start:i]
            if _MUTATION.search(stmt): mut_seen = True
            if mut_seen and re.search(r"\breturn\b", stmt): return False
            try_depths.discard(depth); depth = max(0, depth - 1); stmt_start = i + 1
        elif pdepth == 0 and c in ";\n":
            stmt = success[stmt_start:i]
            if _MUTATION.search(stmt): mut_seen = True
            if mut_seen and re.search(r"\breturn\b", stmt): return False
            st = stmt.strip()
            is_ctrl = (st == "else" or bool(re.match(r"^(?:if|else\s+if|for|while|with)\s*\(.*\)$", st, re.S)))
            if c == ";" or (st and not is_ctrl and not st.endswith(("=>", "&&", "||", "?", ":"))):
                stmt_start = i + 1
        i += 1
    return (depth == 1 or depth in try_depths) and not success[stmt_start:target.start()].strip()


def _strip_outer_parens(s: str) -> str:
    s = s.strip()
    while s.startswith("(") and _balanced(s, 0, "(", ")") == len(s): s = s[1:-1].strip()
    return s


def _mount_guard(text: str, role_start: int, pairs: list[tuple[int, int]],
                 frame_ops: dict[int, list[tuple[str, int, int]]],
                 paren_ends: dict[int, int],
                 states: dict[str, str]) -> tuple[list[str], list[str], set[str], tuple[int, int] | None]:
    for brace, guard_end in reversed([(lo, hi) for lo, hi in pairs if lo < role_start < hi]):
        expr_lo, expr_hi, outer_p = brace + 1, guard_end - 1, 0
        while True:
            while expr_lo < expr_hi and text[expr_lo].isspace(): expr_lo += 1
            while expr_hi > expr_lo and text[expr_hi - 1].isspace(): expr_hi -= 1
            if (expr_lo < expr_hi and text[expr_lo] == "(" and paren_ends.get(expr_lo) == expr_hi
                    and expr_lo < role_start < expr_hi - 1):
                expr_lo += 1; expr_hi -= 1; outer_p += 1
            else: break
        f_ops = [(op, pos) for op, pos, pd in frame_ops.get(brace, []) if pd == outer_p and expr_lo <= pos < expr_hi]
        if any(op in {"||", "??"} for op, _ in f_ops): continue
        before = [(op, pos) for op, pos in f_ops if pos < role_start]
        if not before: continue
        first_op, first_pos = before[0]
        subtree_end = expr_hi
        if first_op == "?":
            if any(op == ":" and pos > first_pos for op, pos in before): continue
            cond = text[expr_lo:first_pos]
            colons = [pos for op, pos in f_ops if op == ":" and pos > first_pos]
            if colons: subtree_end = colons[0]
        elif first_op == "&&": cond = text[expr_lo:before[-1][1]]
        else: continue
        if ".map(" in cond: continue
        inner = _strip_outer_parens(cond)
        names = [n for n in dict.fromkeys(re.findall(r"[A-Za-z_$][\w$]*", inner)) if n in states]
        if names:
            setters = list(dict.fromkeys(states[n] for n in names))
            unmounts = _unmount_literals(inner, names[0]) if len(names) == 1 else set()
            return names, setters, unmounts, (expr_lo, subtree_end)
    return [], [], set(), None


def _strip_string_literals(expr: str) -> str:
    """FRC-10: remove quoted string CONTENT from a derived-flag expression.

    `const alertMessage = rejected ? "Give the task a name…" : …` — the words
    inside the message strings ("task", "tasks", "name") are prose, not flag
    references. Tokenizing them made the resolver demand clears for unrelated
    state (e.g. `tasks`, the task LIST) — false blockers on every handler.
    Replace each literal with a placeholder token so structure survives.
    """
    out: list[str] = []
    i, n = 0, len(expr)
    quote = ""
    while i < n:
        c = expr[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = ""
                out.append("_STR_")
            i += 1
            continue
        if c in "\"'`":
            quote = c
            i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _resolve_derived_flags(flags: set[str], text: str, states: dict[str, str]) -> set[str]:
    """FRC-4: a flag with no useState setter may be a DERIVED const
    (`const alertActive = rejected || categoryError !== "" || storageFailed`).
    Resolve it to the underlying state flags it reads (bounded depth, cycle
    safe). Unresolvable names are kept as-is (fail-closed: the original
    literal-setter demand still applies)."""
    consts = dict(re.findall(r"\bconst\s+(\w+)\s*=\s*([^;\n]+)", text))
    resolved: set[str] = set()
    pending = list(flags)
    seen: set[str] = set()
    while pending:
        f = pending.pop()
        if f in seen:
            continue
        seen.add(f)
        if f in states or f not in consts:
            resolved.add(f)
            continue
        names = set(re.findall(r"[A-Za-z_$][\w$]*", _strip_string_literals(consts[f]))) - {
            "true", "false", "null", "undefined", "alert", "_STR_", f}
        underlying = {n for n in names if n in states or n in consts}
        if underlying:
            pending.extend(underlying)
        else:
            resolved.add(f)
    return resolved


def _called_helpers(body: str, text: str, brace_ends: dict[int, int]) -> set[str]:
    """Names of plain function helpers CALLED in body (one level, cycle-safe
    enough for the clear-detection use: we only union their bodies)."""
    declared = {m.group(1) for m in re.finditer(r"\bfunction\s+(\w+)\s*\(", text)}
    called = {m.group(1) for m in re.finditer(r"\b(\w+)\s*\(", body)}
    return called & declared


def _success_clears(setter: str, success: str, text: str,
                    brace_ends: dict[int, int], depth: int = 2) -> bool:
    """Direct clear in the success path, or via a called helper (FRC-4:
    clearAlerts() pattern). Bounded depth; only plain function declarations."""
    clear = re.compile(r"\b" + re.escape(setter) + r"\s*\(\s*(false|null|\"\"|'')\s*\)")
    if clear.search(success):
        return True
    if depth <= 0:
        return False
    for h in _called_helpers(success, text, brace_ends):
        m = re.search(r"\bfunction\s+" + re.escape(h) + r"\s*\([^)]*\)\s*\{", text)
        if not m:
            continue
        lo = m.end() - 1
        hi = brace_ends.get(lo)
        if hi is None:
            continue
        if _success_clears(setter, text[lo:hi], text, brace_ends, depth - 1):
            return True
    return False


def check_stale_alert_flags(text: str, name: str, brace_ends: dict[int, int] | None = None,
                            pairs: list[tuple[int, int]] | None = None,
                            frame_ops: dict[int, list[tuple[str, int, int]]] | None = None,
                            paren_ends: dict[int, int] | None = None) -> list[str]:
    """Every flag gating a conditional assertive alert must be cleared on
    every mutation handler's success path — else a successful mutation
    leaves a stale error visible (and assertively announced)."""
    if brace_ends is None or pairs is None or frame_ops is None or paren_ends is None:
        brace_ends, pairs, frame_ops, paren_ends = _scan_tsx(text)
    states = dict(re.findall(r"const\s*\[\s*(\w+)\s*,\s*(\w+)\s*\]\s*=\s*useState", text))
    alerts: list[tuple[set[str], list[str], list[str], set[str], tuple[int, int] | None]] = []
    for m in _ALERT_FLAG_ROLE.finditer(text):
        fl = set(re.findall(r"[A-Za-z_$][\w$]*", m.group(1))) - {"true", "false", "null", "undefined", "alert"}
        fl = _resolve_derived_flags(fl, text, states)
        g, s, u, sp = _mount_guard(text, m.start(), pairs, frame_ops, paren_ends, states)
        alerts.append((fl, g, s, u, sp))
    if not alerts:
        return []
    passive, p_spans = _passive_callbacks(text, brace_ends)
    handlers = [(h, b, lo, inl) for h, b, lo, hi, _, inl in _declarations(text, brace_ends, True)
                if h not in passive and not any(pl <= lo and hi <= ph for pl, ph in p_spans) and _MUTATION.search(b)]
    failures = []
    for hname, body, h_lo, is_inline in handlers:
        m_catch = re.search(r"\}\s*catch\b", body)
        success = body[:m_catch.start()] if m_catch else body
        for flags, guards, setters, unmounts, span in alerts:
            if guards and span is not None:
                g_lo, g_hi = span
                in_subtree = (g_lo <= h_lo < g_hi) if is_inline else bool(
                    re.search(r"\b" + re.escape(hname) + r"\b", text[g_lo:g_hi]))
                touches = any(re.search(r"\b" + re.escape(x) + r"\b", body)
                              for x in flags | set(guards) | set(setters) | {"set" + f[0].upper() + f[1:] for f in flags})
                if not in_subtree and not touches: continue
                if setters and _guaranteed_unmount(success, setters[0], unmounts): continue
            for flag in sorted(flags):
                setter = states.get(flag)
                if setter is None:
                    # No useState setter and not resolvable to state: nothing
                    # can clear it — a literal demand would be a false blocker.
                    continue
                if not _success_clears(setter, success, text, brace_ends):
                    failures.append(
                        f"{name}: {hname} mutates state but its success path never "
                        f"clears '{flag}' — a stale assertive alert can survive a "
                        f"successful mutation (stale-alert-flag class)")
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
    brace_ends, pairs, frame_ops, paren_ends = _scan_tsx(text)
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
    failures.extend(check_stale_alert_flags(text, p.name, brace_ends, pairs, frame_ops, paren_ends))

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
