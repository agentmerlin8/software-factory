"""Read-only planning baseline guard (BKO-5 / DRC-1)."""
from __future__ import annotations
import hashlib, json, math, os, stat, subprocess
from dataclasses import dataclass, field
from pathlib import Path

READONLY_ROLES = frozenset({"intake", "decomposer", "planner", "plan_reviewer", "reviewer"})
_DROP_ENV = {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"}

class PlanningGuardError(ValueError): pass

@dataclass
class GuardResult:
    passed: bool
    violations: list[str] = field(default_factory=list)
    def named_violations(self) -> str: return "; ".join(self.violations) if self.violations else "none"

def _git(cwd: Path, *args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k not in _DROP_ENV}
    try: return subprocess.run(["git", "--no-optional-locks", "-c", "core.excludesFile=/dev/null", *args], cwd=str(cwd), env=env, input=stdin, capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc: raise PlanningGuardError(f"git command failed: {exc}") from exc

def _sha256(data: bytes) -> str: return hashlib.sha256(data).hexdigest()

def _entry_digest(path: Path) -> str:
    try:
        if path.is_symlink(): return "symlink:" + _sha256(os.fsencode(os.readlink(path)))
        st = path.lstat()
        return f"file:{stat.S_IMODE(st.st_mode):04o}:{_sha256(path.read_bytes())}" if stat.S_ISREG(st.st_mode) else f"other:{stat.S_IFMT(st.st_mode)}:{stat.S_IMODE(st.st_mode):04o}"
    except FileNotFoundError: return "deleted"
    except OSError as exc: raise PlanningGuardError(f"cannot read workdir entry {path}: {exc}") from exc

def _key(raw: bytes) -> str:
    try: return raw.decode("utf-8")
    except UnicodeDecodeError: return f"{raw.decode('utf-8', 'backslashreplace')}\0hex:{raw.hex()}"

def _ignored(root: Path, probes: list[bytes]) -> set[bytes]:
    if not probes: return set()
    res = _git(root, "check-ignore", "-z", "--stdin", stdin=b"\0".join(probes) + b"\0")
    if res.returncode not in (0, 1): raise PlanningGuardError("git check-ignore failed")
    return {p for p in res.stdout.split(b"\0") if p}

def _subrepo_digest(sub: Path) -> str:
    if (sub / ".git").exists(): return "subrepo:" + _sha256(json.dumps(capture_baseline(sub), sort_keys=True).encode())
    return "gitlink:" + _sha256(b"\0".join(sorted(os.fsencode(p.relative_to(sub).as_posix()) + b":" + _entry_digest(p).encode() for p in sub.rglob("*"))))

def _scan_extras(root: Path, t_set: set[bytes], u_set: set[bytes], tracked: dict[str, str], untracked: dict[str, str]) -> None:
    known = t_set | u_set
    known_dirs = {f[:idx] for f in known for idx in range(len(f)) if f[idx:idx + 1] == b"/"}
    specials: list[tuple[bytes, Path]] = []
    for cur_dir, dirs, fnames in os.walk(root, topdown=True, followlinks=False):
        cur_p = Path(cur_dir)
        rel_d = b"" if cur_p == root else os.fsencode(cur_p.relative_to(root).as_posix())
        pfx = rel_d + b"/" if rel_d else b""
        files = [fn for fn in fnames if not (cur_p == root and fn == ".git")]
        next_dirs, has_child = [], bool(files)
        for d in dirs:
            if d == ".git": continue
            rd, dp = pfx + os.fsencode(d), cur_p / d
            if dp.is_symlink():
                has_child = True
                if rd not in known: specials.append((rd, dp))
            elif rd in t_set: has_child, tracked[_key(rd)] = True, _subrepo_digest(dp)
            elif (dp / ".git").exists():
                if not _ignored(root, [rd + b"/"]): has_child, untracked[_key(rd)] = True, _subrepo_digest(dp)
            else: next_dirs.append(d)
        if cand := [pfx + os.fsencode(d) + b"/" for d in next_dirs if (pfx + os.fsencode(d)) not in known_dirs]:
            ign = _ignored(root, cand)
            next_dirs = [d for d in next_dirs if (pfx + os.fsencode(d) + b"/") not in ign]
        dirs[:] = next_dirs
        specials.extend(((rf, cur_p / fn) for fn in files if (rf := pfx + os.fsencode(fn)) not in known))
        if rel_d and not dirs and not has_child and rel_d not in known_dirs and rel_d not in t_set: untracked[_key(rel_d) + "/"] = "dir"
    if specials:
        ign_f = _ignored(root, [rf for rf, _ in specials])
        untracked.update({_key(rf): _entry_digest(fp) for rf, fp in specials if rf not in ign_f})

def capture_baseline(workdir: Path) -> dict:
    wd = Path(workdir)
    if not wd.is_dir(): raise PlanningGuardError("workdir is missing or not a directory")
    top = _git(wd, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or not top.stdout.strip(): raise PlanningGuardError("workdir is not inside a git work tree")
    root = Path(os.fsdecode(top.stdout.rstrip(b"\r\n"))).resolve()
    if not wd.resolve().is_relative_to(root): raise PlanningGuardError("workdir resolves outside git work tree")
    refs, hp, rp = _git(root, "show-ref", "--head"), _git(root, "rev-parse", "--verify", "-q", "HEAD"), _git(root, "symbolic-ref", "-q", "HEAD")
    cfg, exp = _git(root, "config", "--local", "--list", "-z"), _git(root, "rev-parse", "--git-path", "info/exclude")
    if refs.returncode not in (0, 1) or cfg.returncode != 0 or exp.returncode != 0 or (hp.returncode != 0 and refs.stdout.strip()):
        raise PlanningGuardError("cannot determine git HEAD/refs/config")
    ex_p = Path(os.fsdecode(exp.stdout.rstrip(b"\r\n")))
    ex_p = ex_p if ex_p.is_absolute() else (root / ex_p)
    if ex_p.is_symlink() or ex_p.parent.is_symlink(): raise PlanningGuardError("symlinked git exclude path refused")
    ex_b = _entry_digest(ex_p).encode()
    head = hp.stdout.strip().decode("ascii", "replace") if hp.returncode == 0 else None
    head_ref = rp.stdout.rstrip(b"\r\n").decode("utf-8", "replace") if rp.returncode == 0 else ""
    stage, vflags, files, others = _git(root, "ls-files", "--stage", "-z"), _git(root, "ls-files", "-v", "-z"), _git(root, "ls-files", "-z"), _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    if stage.returncode != 0 or vflags.returncode != 0 or files.returncode != 0 or others.returncode != 0:
        raise PlanningGuardError("cannot snapshot git worktree files")
    t_raw, u_raw = [r for r in files.stdout.split(b"\0") if r], [r for r in others.stdout.split(b"\0") if r]
    tracked = {_key(r): _entry_digest(root / os.fsdecode(r)) for r in t_raw}
    untracked = {_key(r): _entry_digest(root / os.fsdecode(r)) for r in u_raw}
    _scan_extras(root, set(t_raw), set(u_raw), tracked, untracked)
    return {"schema": 1, "top_level": str(root), "head": head, "head_ref": head_ref,
            "refs_sha256": _sha256(refs.stdout + b"\0" + cfg.stdout + b"\0" + ex_b),
            "index_sha256": _sha256(stage.stdout + b"\0" + vflags.stdout), "tracked": tracked, "untracked": untracked}

def _validate(b: object) -> dict:
    req = ("top_level", "head_ref", "refs_sha256", "index_sha256")
    if not isinstance(b, dict) or type(b.get("schema")) is not int or b.get("schema") != 1:
        raise PlanningGuardError("invalid baseline schema")
    if "head" not in b or any(not isinstance(b.get(k), str) for k in req) or not isinstance(b["head"], (str, type(None))):
        raise PlanningGuardError("invalid baseline metadata")
    for k in ("tracked", "untracked"):
        if not isinstance(v := b.get(k), dict) or not all(isinstance(a, str) and isinstance(z, str) for a, z in v.items()):
            raise PlanningGuardError(f"invalid baseline {k} map")
    return b

def save_baseline(baseline: dict, path: Path) -> Path:
    _validate(baseline)
    p = Path(path)
    if p.is_symlink() or (p.exists() and not stat.S_ISREG(p.lstat().st_mode)): raise PlanningGuardError(f"baseline path must be a regular file: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(baseline, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return p

def load_baseline(path: Path) -> dict:
    p = Path(path)
    def no_dup(pairs):
        out = {}
        for k, val in pairs:
            if k in out: raise PlanningGuardError(f"duplicate JSON key: {k}")
            out[k] = val
        return out
    def fin(raw: str) -> float:
        if not math.isfinite(val := float(raw)): raise PlanningGuardError(f"non-finite JSON float: {raw}")
        return val
    try:
        if any(a.is_symlink() for a in (p, *p.parents)): raise PlanningGuardError(f"baseline is not a regular file: {p}")
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            os.close(fd)
            raise PlanningGuardError(f"baseline is not a regular file: {p}")
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            raw_txt = fh.read()
        nc = lambda s: (_ for _ in ()).throw(PlanningGuardError(f"invalid JSON constant: {s}"))
        return _validate(json.loads(raw_txt, object_pairs_hook=no_dup, parse_float=fin, parse_constant=nc))
    except PlanningGuardError: raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc: raise PlanningGuardError(f"corrupt baseline JSON: {exc}") from exc

def verify_unchanged(workdir: Path, baseline: dict) -> GuardResult:
    _validate(baseline)
    cur = capture_baseline(workdir)
    if cur["top_level"] != baseline["top_level"]: raise PlanningGuardError("baseline repository mismatch")
    v = [msg for cond, msg in (
        (cur["head"] != baseline["head"], f"HEAD changed: {baseline['head']} -> {cur['head']}"),
        (cur["head_ref"] != baseline["head_ref"], f"HEAD ref changed: {baseline['head_ref']} -> {cur['head_ref']}"),
        (cur["refs_sha256"] != baseline["refs_sha256"], "git refs changed"),
        (cur["index_sha256"] != baseline["index_sha256"], "git index changed"),
    ) if cond]
    for label, add_verb, k in (("tracked", "added", "tracked"), ("untracked", "created", "untracked")):
        old, new = baseline[k], cur[k]
        for x in sorted(set(old) | set(new)):
            if (a := old.get(x)) != (b := new.get(x)):
                v.append(f"{label} {add_verb if a is None else ('deleted' if b in (None, 'deleted') else 'modified')}: {x}")
    return GuardResult(passed=not v, violations=v)
