"""Mutation verification — does a regression test actually catch the bug?

Round 9 (Copilot, on MY OWN test): "The concurrency regression test masks lost
updates by merging the other tab's task into the outgoing payload and bypassing
the original write, allowing an unsafe read/append/save implementation to pass."

It was right. The test passed against the buggy code. A green suite that cannot
fail is worse than no suite: it certifies a defect.

The rule this enforces: **a regression test is only evidence if it FAILS on the
pre-fix code (or a deliberate mutant of the fix).** Run it both ways. This is
the test-side analogue of "execute load-bearing claims" — and it applies to
tests an AGENT wrote, which is exactly where self-certification creeps in.

Usage:
    verify_regression(workdir, mutate, restore, test_cmd)
`mutate` reintroduces the defect; `restore` puts the fix back. The test command
must FAIL after mutate and PASS after restore. Anything else is a finding about
the TEST, not the product.

TOD-2 round 1 (cross-family reviewer): a component corrupt-data test led its
payload with `null`, which threw into loadTasks' outer catch and masked a
missing per-entry guard — the test passed on the mutant. The class recurred
because this module was NOT wired into the pre-review gate. `boundary_mutants`
below closes that gap: for each untrusted-boundary guard in the diff, generate
a deletion mutant and require the suite to kill it.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .git_diff import diff_entries, git_bytes


@dataclass
class MutationResult:
    verdict: str            # verified | test-too-weak | test-broken | test-passed-without-fix | misconfigured | inconclusive
    mutant_failed: bool
    fixed_passed: bool
    detail: str = ""
    failing_tests: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.verdict == "verified"


def _run(cmd: list[str], workdir: Path, timeout_s: int = 600,
         env: dict[str, str] | None = None) -> tuple[int, str]:
    if not cmd:
        return 127, "empty command"
    proc = None
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(workdir), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=env, start_new_session=True)
        out, err = proc.communicate(timeout=timeout_s)
        return proc.returncode, (out or "") + (err or "")
    except subprocess.TimeoutExpired:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                # Process already exited before killpg
                proc.kill()
            proc.communicate()
        return 124, "timeout"
    except OSError as exc:
        return 127, str(exc)
    finally:
        if proc is not None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                # Process group already exited and was reaped
                pass


def _failed_names(out: str) -> list[str]:
    names = []
    for line in out.splitlines():
        t = line.strip()
        if t.startswith("×"):
            names.append(t.lstrip("× ").split("  ")[0][:120])
    return names


def boundary_mutants(workdir: Path, base: str,
                     test_cmd: list[str] | None = None,
                     timeout_s: int = 300) -> MutationResult:
    """Deterministic self-certifying-test gate (TOD-2 round-1 class).

    DISCOVERY-DRIVEN, not instance-patched: find every loop that iterates a
    parsed collection (`for (const x of parsed)`) and every guard call inside
    it (`if (!isTask(x) || ...)`, `if (!validate(x)) continue`, ...). Delete
    each guard call in turn and require the story's CHANGED test files to go
    RED. A component corrupt-data test whose payload throws into an outer
    catch (leading `null`) passes on the mutant and certifies the defect —
    the full suite can stay green via store-level tests while the component
    test proves nothing. Scoping the run to the changed test files is what
    exposes that; a whole-suite run hides it.

    Fail-closed: a survivor blocks the gate. Refuse to report on a red
    baseline (every mutant would look killed).
    """
    workdir = Path(workdir)
    if test_cmd is None:
        test_cmd = ["npx", "vitest", "run"]
    code, out = _run(["git", "diff", "--name-only", base, "HEAD"], workdir)
    if code != 0:
        return MutationResult("inconclusive", False, False,
                              f"git diff failed: {out[-200:]}")
    changed = [ln.strip() for ln in out.splitlines() if ln.strip()]
    test_files = [f for f in changed if re.search(r"\.(test|spec)\.[jt]sx?$", f)]
    src_files = [f for f in changed
                 if re.search(r"\.[jt]sx?$", f) and f not in test_files]
    if not test_files:
        return MutationResult("verified", False, True,
                              "no changed test files; boundary-mutation gate skipped")

    sites = _discover_boundary_guards(workdir, src_files)
    if not sites:
        return MutationResult("verified", False, True,
                              "no per-entry boundary guard in diff; nothing to mutate")

    # Discover which INDIVIDUAL tests claim element-validation coverage
    # (seed parsed-but-malformed arrays). Per-FILE runs mask a weak test when
    # a sibling in the same file kills the mutant — TOD-2 M1 proved that.
    claims: list[tuple[str, str]] = []
    for tf in test_files:
        claims.extend(_boundary_claims(tf, (workdir / tf).read_text(encoding="utf-8")))
    if not claims:
        return MutationResult("verified", False, True,
                              "no changed test claims element-validation coverage; "
                              "nothing to verify")

    cmd = test_cmd + test_files
    base_code, _ = _run(cmd, workdir, timeout_s)
    if base_code != 0:
        return MutationResult("inconclusive", False, False,
                              "red baseline — refusing to report sweep results")

    # FRC-8 pre-check: -t isolation requires each claim name to match exactly
    # ONE test in its file. Duplicate names made the gate die mid-sweep with a
    # cryptic "could not isolate" after minutes of mutant runs; refuse up front
    # with the actionable list instead (fail-closed, same verdict class).
    from collections import Counter
    dupes: list[str] = []
    for tf in test_files:
        names = [n for f, n in _boundary_claims(tf, (workdir / tf).read_text(encoding="utf-8"))]
        for name, count in Counter(names).items():
            if count > 1:
                dupes.append(f"{tf}: '{name}' x{count}")
    if dupes:
        return MutationResult(
            "inconclusive", False, False,
            "duplicate claim test names break -t isolation (rename to be "
            "unique in-file): " + "; ".join(dupes))

    survivors: list[str] = []
    killed = 0
    for p, original, start, end, label in sites:
        mutant = original[:start] + original[end:]
        try:
            p.write_text(mutant, encoding="utf-8")
            for tf, name in claims:
                f_code, f_out = _run(test_cmd + [tf, "-t", re.escape(name)],
                                     workdir, timeout_s)
                counts = _vitest_counts(f_out)
                if f_code in (124, 127) or counts is None or sum(counts) != 1:
                    return MutationResult(
                        "inconclusive", False, False,
                        f"could not isolate test '{name}' in {tf} "
                        f"(exit={f_code}, counts={counts})")
                passed, failed = counts
                if failed:
                    killed += 1
                else:
                    survivors.append(
                        f"{tf} :: '{name}' seeds malformed entries yet PASSES "
                        f"with guard '{label}' deleted (self-certifying)")
        finally:
            p.write_text(original, encoding="utf-8")
    if survivors:
        return MutationResult(
            "test-too-weak", False, True,
            "; ".join(survivors) + " — a changed test passes on the defective "
            "code (self-certifying-test class)")
    return MutationResult("verified", True, True,
                          f"{killed} boundary-guard mutant/test pair(s) killed")


_SEED = re.compile(
    r"localStorage\.setItem\(\s*[^,]+,\s*(['\"`])((?:\\.|(?!\1).)*)\1", re.S)
_STRINGIFY_ARRAY = re.compile(r"JSON\.stringify\(\s*\[", re.S)


def _stringify_arrays(text: str):
    """Yield the element-list source of each JSON.stringify([...]) call,
    scanning to the MATCHING close bracket (a non-greedy regex stops at the
    first nested object's `]`)."""
    for m in _STRINGIFY_ARRAY.finditer(text):
        depth = 1
        i = m.end()
        while i < len(text) and depth > 0:
            if text[i] == "[":
                depth += 1
            elif text[i] == "]":
                depth -= 1
            i += 1
        if depth == 0:
            yield text[m.end():i - 1]
_IT = re.compile(r"\bit\(\s*(['\"`])((?:\\.|(?!\1).)*)\1")


def _vitest_counts(out: str) -> tuple[int, int] | None:
    """(passed, failed) from vitest's summary line, or None if absent.

    Example: 'Tests  1 passed | 54 skipped (55)' / 'Tests  1 failed | 2 passed (3)'.
    Skipped tests are ignored; a run that selected zero tests returns None so
    the caller fails closed instead of reading a vacuous green.
    """
    m = re.search(r"Tests\s+(.+)", out)
    if not m:
        return None
    passed = failed = 0
    for n, kind in re.findall(r"(\d+)\s+(passed|failed)", m.group(1)):
        if kind == "passed":
            passed += int(n)
        else:
            failed += int(n)
    if passed + failed == 0:
        return None
    return passed, failed


def _boundary_claims(test_file: str, text: str) -> list[tuple[str, str]]:
    """(file, test-name) pairs whose bodies seed ELEMENT-malformed storage.

    Discovery-driven: parse it() blocks, inspect the actual setItem payloads.
    A claim requires data that PARSES as an array but holds entries a
    per-entry guard would reject (null / non-object / partial objects).
    Unparseable-JSON payloads claim the PARSE boundary, not the element
    guard — deleting the element guard legitimately leaves those green, so
    they are not claims here. Direct guard-call probes (isTask({...})) are
    excluded too: deleting the guard FUNCTION breaks them at import time,
    which is a compile kill, not behavioral evidence.
    """
    claims: list[tuple[str, str]] = []
    matches = list(_IT.finditer(text))
    for i, m in enumerate(matches):
        name = m.group(2)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end]
        if _body_claims_element_validation(body):
            claims.append((test_file, name))
    return claims


def _body_claims_element_validation(body: str) -> bool:
    for m in _SEED.finditer(body):
        payload = m.group(2).replace('\\"', '"').replace("\\'", "'")
        try:
            data = json.loads(payload)
        except (json.JSONDecodeError, ValueError):
            continue  # parse-boundary claim, not element claim
        if _malformed_array(data):
            return True
    for body_arr in _stringify_arrays(body):
        if _stringify_array_malformed(body_arr):
            return True
    return False


def _malformed_array(data) -> bool:
    """True if the array holds an UNMASKED malformed entry.

    The storage loop processes entries in order; a null entry throws on
    `.id` access and aborts to the outer catch, so every later entry is
    unreachable. A payload led by null is catch-path coverage, NOT an
    element-guard claim — its test legitimately passes with the guard
    deleted (TOD-2 M1's masked variant; the reviewer lens covers that one).
    """
    if not isinstance(data, list):
        return False
    keysets = set()
    for el in data:
        if el is None:
            return False  # throwing entry masks everything after it
        if not isinstance(el, dict):
            return True  # number/string/bool: .id is undefined, no throw
        if any(v is None for v in el.values()):
            return True  # null field value: guard rejects, no throw
        keysets.add(frozenset(el.keys()))
        if len(keysets) > 1:
            return True  # partial objects with inconsistent fields
    return False


def _stringify_array_malformed(body: str) -> bool:
    """Heuristic for JSON.stringify([...]) literals. Variable elements are
    unknown (assumed valid); a leading null literal masks the rest."""
    depth = 0
    elements: list[str] = []
    cur = ""
    for ch in body:
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        if ch == "," and depth == 0:
            elements.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        elements.append(cur.strip())
    keysets = set()
    for el in elements:
        if not el:
            continue
        if el.startswith("..."):
            # Spread of an existing collection: elements unknown, but the
            # source is loaded/valid data — not a malformed literal claim
            # (TOD-3 round-1 false positive: a concurrency probe spreads a
            # valid array and was misread as partial entries).
            continue
        if re.fullmatch(r"[A-Za-z_$][\w$]*", el):
            keysets.add(None)  # variable: key set unknown
            continue
        if el == "null":
            return False  # masked
        if not el.startswith("{"):
            return True  # numeric/string/bool/array literal
        if re.search(r":\s*null\b", el):
            return True
        keys = frozenset(re.findall(r"(\w+)\s*:", el))
        keysets.add(keys)
    # Unknown (None) alongside any known key set, or two different known
    # key sets, means partial/inconsistent entries.
    if len(keysets) > 1:
        return True
    return False


_LOOP = re.compile(r"for\s*\(\s*(?:const|let|var)\s+(\w+)\s+of\s+(\w+)\s*\)")
_NEG_GUARD = re.compile(r"!\s*([A-Za-z_$][\w$]*)\s*\(\s*(\w+)\s*\)")


def _discover_boundary_guards(workdir: Path, src_files: list[str]
                              ) -> list[tuple[Path, str, int, int, str]]:
    """(path, text, start, end, label) for each deletable guard call inside a
    loop over a collection. The guard must test the loop variable; the
    collection must look parsed/loaded (not a literal)."""
    sites: list[tuple[Path, str, int, int, str]] = []
    for rel in src_files:
        p = workdir / rel
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        lines = text.splitlines(keepends=True)
        offsets = [0]
        for ln in lines:
            offsets.append(offsets[-1] + len(ln))
        for i, ln in enumerate(lines):
            loop = _LOOP.search(ln)
            if not loop:
                continue
            var = loop.group(1)
            # Scan the loop body (brace-balanced) for negated guard calls on
            # the loop variable.
            depth = 0
            started = False
            for j in range(i, len(lines)):
                depth += lines[j].count("{") - lines[j].count("}")
                if "{" in lines[j]:
                    started = True
                if started and depth <= 0:
                    body_end = j
                    break
            else:
                body_end = len(lines) - 1
            for j in range(i, body_end + 1):
                for m in _NEG_GUARD.finditer(lines[j]):
                    if m.group(2) != var:
                        continue
                    s = offsets[j] + m.start()
                    e = offsets[j] + m.end()
                    # Swallow a following `|| ` so the mutant stays parseable.
                    tail = re.match(r"\s*\|\|\s*", text[e:e + 8])
                    if tail:
                        e += tail.end()
                    else:
                        # FRC-9: a STANDALONE guard (`if (!g(x)) continue;`)
                        # has no || tail — deleting just the call leaves
                        # `if () continue;`, a parse error, and every claim
                        # run reports inconclusive regardless of test quality.
                        # Delete the WHOLE if-statement instead: semantically
                        # the guard is gone (malformed entries flow through),
                        # and the mutant stays parseable.
                        stmt = re.match(
                            r"[ \t]*if\s*\(\s*" + re.escape(m.group(0)) +
                            r"\s*\)\s*(?:continue|return|break)\s*;[ \t]*",
                            lines[j])
                        if stmt and stmt.start() <= m.start() and stmt.end() >= m.end():
                            s = offsets[j] + stmt.start()
                            e = offsets[j] + stmt.end()
                            # keep the line's newline so line structure holds
                            if text[e:e + 1] == "\n":
                                e += 1
                            sites.append((p, text, s, e, m.group(0).strip()))
                            continue
                    sites.append((p, text, s, e, m.group(0).strip()))
    return sites


def verify_regression(workdir: Path, *, mutate: Callable[[], None],
                      restore: Callable[[], None],
                      test_cmd: list[str],
                      timeout_s: int = 600) -> MutationResult:
    """Prove a regression test can fail.

    Order matters: mutate FIRST (so a crash leaves the tree dirty and obvious),
    and ALWAYS restore in a finally block.
    """
    workdir = Path(workdir)
    mutant_code, mutant_out = 1, ""
    try:
        mutate()
        mutant_code, mutant_out = _run(test_cmd, workdir, timeout_s)
    finally:
        restore()
    fixed_code, fixed_out = _run(test_cmd, workdir, timeout_s)

    mutant_failed = mutant_code != 0
    fixed_passed = fixed_code == 0

    if mutant_failed and fixed_passed:
        return MutationResult(
            "verified", True, True,
            "test fails on the mutant and passes on the fix — it is evidence",
            _failed_names(mutant_out))
    if not mutant_failed and fixed_passed:
        return MutationResult(
            "test-too-weak", False, True,
            "test PASSES on the defective code — it cannot detect the bug it "
            "claims to cover (round-9 class: self-certifying test)")
    if mutant_failed and not fixed_passed:
        return MutationResult(
            "test-broken", True, False,
            "test fails on the FIX too — the test or the fix is wrong",
            _failed_names(fixed_out))
    return MutationResult(
        "inconclusive", False, False,
        f"test failed on both (mutant={mutant_code}, fixed={fixed_code}); "
        f"check the suite baseline first")


_DOC_OR_CFG = re.compile(
    r"(\.(md|rst|txt|adoc|json|ya?ml|toml|ini|cfg|conf|lock|env|gitignore|"
    r"dockerignore|editorconfig|csv|svg|png|jpg|jpeg|gif|ico)$|"
    r"(^|/)(LICENSE|README|CHANGELOG|OWNERS|CODEOWNERS)(\.[^/]*)?$)", re.I)
_RUNNABLE_TEST = re.compile(
    r"(\.(test|spec)\.[cm]?[jt]sx?$|(^|/)__tests__/.*\.[cm]?[jt]sx?$|"
    r"(^|/)test_[^/]*\.py$|_test\.py$)", re.I)
_HEAVY_IGNORED = (".venv/", "venv/", "node_modules/", ".git/")


def _ignored_snapshot(workdir: Path, snap_root: Path) -> tuple[set[str] | None, str | None]:
    rc, out, err = git_bytes(workdir, ["ls-files", "--others", "-i", "--exclude-standard", "-z"])
    if rc != 0:
        detail = err.decode(errors="replace").strip() or "failed to enumerate ignored files"
        return None, f"misconfigured: {detail[-200:]}"
    saved: set[str] = set()
    for raw in out.split(b"\0"):
        if not raw:
            continue
        rel = raw.decode(errors="replace")
        if rel.startswith(_HEAVY_IGNORED):
            continue
        fp = workdir / rel
        dst = snap_root / rel
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            if fp.is_symlink():
                os.symlink(os.readlink(fp), dst)
            elif fp.is_file():
                shutil.copy2(fp, dst)
            else:
                return None, f"misconfigured: unsupported ignored entry {rel}"
            saved.add(rel)
        except OSError as exc:
            return None, f"misconfigured: could not snapshot ignored file {rel}: {exc}"
    return saved, None


def _restore_tree(workdir: Path, saved_ignored: set[str], snap_root: Path,
                  patch_bytes: bytes | None = None) -> str | None:
    ap_rc = git_bytes(workdir, ["apply", "--binary"], stdin=patch_bytes)[0] if patch_bytes else 1
    st_rc, st_out, _ = git_bytes(workdir, ["status", "--porcelain", "--untracked-files=normal"])
    if ap_rc != 0 or st_rc != 0 or st_out.strip():
        r_rc, _, r_err = git_bytes(workdir, ["reset", "--hard", "HEAD"])
        c_rc, _, c_err = git_bytes(workdir, ["clean", "-fd"])
        v_rc, v_out, _ = git_bytes(workdir, ["status", "--porcelain", "--untracked-files=normal"])
        if r_rc != 0 or c_rc != 0 or v_rc != 0 or v_out.strip():
            msg = (r_err or c_err).decode(errors="replace").strip() or "dirty status remained"
            return f"working tree restoration failed: {msg[-200:]}"
    rc, cur_out, cur_err = git_bytes(workdir, ["ls-files", "--others", "-i", "--exclude-standard", "-z"])
    if rc != 0:
        detail = cur_err.decode(errors="replace").strip() or "failed to enumerate ignored files"
        return f"working tree restoration failed: {detail[-200:]}"
    cur = {r.decode(errors="replace") for r in cur_out.split(b"\0")
           if r and not r.decode(errors="replace").startswith(_HEAVY_IGNORED)}
    for added_rel in sorted(cur - saved_ignored, reverse=True):
        fp = workdir / added_rel
        try:
            fp.unlink(missing_ok=True)
            par = fp.parent
            while par != workdir and par.exists() and not any(par.iterdir()):
                par.rmdir()
                par = par.parent
        except OSError:
            return f"working tree restoration failed: could not remove {added_rel}"
    for rel in sorted(saved_ignored):
        src = snap_root / rel
        fp = workdir / rel
        try:
            if fp.is_symlink() or fp.is_file():
                fp.unlink()
            elif fp.is_dir():
                shutil.rmtree(fp)
            fp.parent.mkdir(parents=True, exist_ok=True)
            if src.is_symlink():
                os.symlink(os.readlink(src), fp)
            else:
                shutil.copy2(src, fp)
        except OSError:
            return f"working tree restoration failed: could not restore {rel}"
    return None


_VALUE_FLAGS = {
    "-c", "-k", "-m", "-o", "-p", "-n", "-r", "-W", "-X", "-C", "-t", "--maxfail", "--tb",
    "--capture", "--basetemp", "--rootdir", "--confcutdir", "--import-mode", "--ignore",
    "--ignore-glob", "--deselect", "--cov", "--cov-config", "--cov-report", "--junitxml",
    "--log-level", "--durations", "--color", "--shard", "--pool", "--project", "--environment",
    "--reporter", "--outputFile", "--testNamePattern", "--config", "--dir", "--root", "--bail",
    "--require", "--import", "--loader", "--conditions", "--env-file", "--test-reporter",
    "--test-reporter-destination", "--test-name-pattern", "--test-skip-pattern", "--test-concurrency",
}
_BOOL_FLAGS = {
    "-q", "-v", "-x", "-s", "-l", "-u", "-B", "-E", "-I", "-O", "-S", "--quiet", "--verbose",
    "--exitfirst", "--lf", "--ff", "--nf", "--strict-markers", "--strict-config", "--no-header",
    "--no-summary", "--pdb", "--run", "--watch", "--passWithNoTests", "--globals", "--silent",
    "--isolated", "--no-warnings", "--experimental-vm-modules", "--test", "--test-only",
}


def _consume_flag(cmd: list[str], i: int, kept: list[str]) -> tuple[int, str | None]:
    tok, n = cmd[i], len(cmd)
    if tok in _VALUE_FLAGS:
        if i + 1 >= n: return -1, f"misconfigured: option {tok} missing argument"
        kept.extend([tok, cmd[i + 1]]); return i + 2, None
    if tok.startswith("--"):
        if "=" in tok or tok in _BOOL_FLAGS:
            kept.append(tok); return i + 1, None
        return -1, f"misconfigured: ambiguous option {tok} in test_cmd; pass {tok}=<value>"
    if len(tok) > 1 and all(f"-{ch}" in _BOOL_FLAGS for ch in tok[1:]):
        kept.append(tok); return i + 1, None
    return -1, f"misconfigured: ambiguous short option {tok} in test_cmd"


def _is_test_selector(tok: str) -> bool:
    from .pr_size import DiffStat
    target = tok.split("::", 1)[0].rstrip("/")
    return DiffStat(target, 0, 0).is_test or Path(target).name in {
        "test", "tests", "spec", "specs", "__tests__", "src"}


def _scoped_test_cmd(base_cmd: list[str], runnable_tests: list[str]) -> tuple[list[str] | None, str | None]:
    """Preserve runner entry-point + options, strip existing test selectors, and append `runnable_tests`."""
    kept = [base_cmd[0]]
    exe = Path(base_cmd[0]).name.lower()
    i, n = 1, len(base_cmd)
    if exe in {"npx", "npm", "pnpm", "yarn", "bun", "uv", "poetry"}:
        if i < n and base_cmd[i] in {"run", "exec", "dlx"}:
            kept.append(base_cmd[i]); i += 1
        if i < n and base_cmd[i] == "vitest":
            kept.append(base_cmd[i]); i += 1
            if i < n and base_cmd[i] == "run": kept.append(base_cmd[i]); i += 1
        elif i < n and (base_cmd[i] in {"jest", "pytest", "py.test"} or (
                base_cmd[i] == "test" and (i == 1 or (i == 2 and exe in {"npm", "pnpm", "yarn", "bun"} and base_cmd[1] == "run")))):
            kept.append(base_cmd[i]); i += 1
        elif i < n and Path(base_cmd[i]).name.lower().startswith(("python", "pypy", "node", "deno")):
            exe = Path(base_cmd[i]).name.lower(); kept.append(base_cmd[i]); i += 1
    if exe.startswith(("python", "pypy", "node", "deno")):
        saw_runner = False
        if exe.startswith("deno") and i < n and base_cmd[i] == "test":
            kept.append(base_cmd[i]); i += 1; saw_runner = True
        while i < n and base_cmd[i].startswith("-"):
            tok = base_cmd[i]
            if tok in ("-m", "-c"):
                if i + 1 >= n: return None, f"misconfigured: option {tok} missing argument"
                kept.extend(base_cmd[i:i + 2]); i += 2; saw_runner = True; break
            if tok == "--test" or tok.startswith("--test-"):
                saw_runner = True
            i, err = _consume_flag(base_cmd, i, kept)
            if err: return None, err
        if not saw_runner:
            if i >= n or base_cmd[i].startswith("-"):
                return None, f"misconfigured: bare interpreter {exe} requires -m, --test, or a runner script"
            kept.append(base_cmd[i]); i += 1
    while i < n:
        if base_cmd[i].startswith("-"):
            i, err = _consume_flag(base_cmd, i, kept)
            if err: return None, err
        elif _is_test_selector(base_cmd[i]):
            i += 1
        else:
            return None, f"misconfigured: unsupported non-test positional argument {base_cmd[i]!r} in test_cmd"
    return [*kept, *runnable_tests], None


def check_untouched_tests(workdir: Path, base: str,
                          *, allow_existing_test_edits: bool = False) -> tuple[bool, str]:
    _, entries, error = diff_entries(Path(workdir), base)
    if error:
        return False, error
    from .pr_size import DiffStat
    if not allow_existing_test_edits:
        for kind, paths in entries:
            if kind == "R" and DiffStat(paths[0], 0, 0).is_test:
                return False, f"pre-existing test edit blocked: {paths[0]} -> {paths[1]}"
            if kind in ("M", "D", "T") and DiffStat(paths[0], 0, 0).is_test:
                return False, f"pre-existing test edit blocked: {paths[0]}"
    return True, "untouched test files gate passed"


def prove_new_tests(workdir: Path, base: str, test_cmd: list[str] | None = None,
                    timeout_s: int = 300) -> MutationResult:
    workdir = Path(workdir)
    merge_base, entries, error = diff_entries(workdir, base)
    if error or not merge_base:
        return MutationResult("misconfigured", False, False, error or "invalid base")
    from .pr_size import DiffStat
    runnable_tests: list[str] = []
    non_test_paths: list[str] = []
    for kind, paths in entries:
        for path in paths:
            if not DiffStat(path, 0, 0).is_test and path not in non_test_paths:
                non_test_paths.append(path)
        if (kind in ("A", "M", "C", "R", "T") and DiffStat(paths[-1], 0, 0).is_test
                and _RUNNABLE_TEST.search(paths[-1]) and (workdir / paths[-1]).exists()):
            if paths[-1] not in runnable_tests:
                runnable_tests.append(paths[-1])
    code_paths = [p for p in non_test_paths if not _DOC_OR_CFG.search(p)]
    if not code_paths or not runnable_tests:
        return MutationResult("verified", False, True, "no paired code and runnable test changes; proof skipped")
    p_rc, patch_bytes, _ = git_bytes(workdir, ["diff", "--binary", merge_base, "HEAD", "--", *non_test_paths])
    if p_rc != 0 or not patch_bytes:
        return MutationResult("misconfigured", False, False, "failed to build non-test diff")
    base_cmd = list(test_cmd) if test_cmd is not None else ["npx", "vitest", "run"]
    if not base_cmd:
        return MutationResult("misconfigured", False, False, "empty test command")
    run_cmd, cmd_err = _scoped_test_cmd(base_cmd, runnable_tests)
    if cmd_err or run_cmd is None:
        return MutationResult("misconfigured", False, False, cmd_err or "invalid test command")
    with tempfile.TemporaryDirectory() as cache_td:
        snap_root = Path(cache_td) / "ignored_snap"
        saved_ignored, snap_err = _ignored_snapshot(workdir, snap_root)
        if snap_err or saved_ignored is None:
            return MutationResult("misconfigured", False, False, snap_err or "ignored snapshot failed")
        p_cache = shlex.quote(str(Path(cache_td) / "pytest"))
        iso_env = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPYCACHEPREFIX": str(Path(cache_td) / "pyc"),
            "PYTEST_ADDOPTS": f"{os.environ.get('PYTEST_ADDOPTS', '')} -o cache_dir={p_cache}".strip(),
        }
        reverted, restore_err = False, None
        try:
            ap_rc, _, _ = git_bytes(workdir, ["apply", "-R", "--binary"], stdin=patch_bytes)
            if ap_rc != 0:
                return MutationResult("misconfigured", False, False, "reverse patch failed")
            reverted = True
            for rel in non_test_paths:
                fp = workdir / rel
                if not fp.is_symlink() and fp.is_file():
                    try:
                        st = fp.stat()
                        os.utime(fp, ns=(st.st_atime_ns, st.st_mtime_ns - 2_000_000_000))
                    except OSError:
                        # Best-effort mtime step-back; PYTHONPYCACHEPREFIX already isolates bytecode
                        pass
            m_code, m_out = _run(run_cmd, workdir, timeout_s, env=iso_env)
        finally:
            if reverted:
                restore_err = _restore_tree(workdir, saved_ignored, snap_root, patch_bytes)
        if restore_err:
            return MutationResult("inconclusive", False, False, restore_err)
        if m_code == 124:
            return MutationResult("inconclusive", False, False, f"timeout after {timeout_s}s")
        if m_code == 127:
            return MutationResult("misconfigured", False, False, m_out[-200:])
        f_restore_err = None
        try:
            f_code, _ = _run(run_cmd, workdir, timeout_s, env=iso_env)
        finally:
            f_restore_err = _restore_tree(workdir, saved_ignored, snap_root)
        if f_restore_err:
            return MutationResult("inconclusive", m_code != 0, False, f_restore_err)
    if f_code != 0:
        return MutationResult("inconclusive", m_code != 0, False, f"tests fail on fixed HEAD (exit={f_code})")
    if m_code == 0:
        return MutationResult("test-passed-without-fix", False, True, "tests passed with non-test changes reverted")
    return MutationResult("verified", True, True,
                          "new/changed tests fail without non-test changes and pass with them",
                          _failed_names(m_out))