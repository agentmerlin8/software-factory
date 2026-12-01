"""Worker execution, stage artifacts, and terminal ledger evidence."""
import contextlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from .adapters import hermes
from .ledger import Ledger
from .planning_guard import PlanningGuardError, load_baseline, verify_unchanged
from .policy import Route


def _write_nofollow(path: Path, data: bytes) -> None:
    if any(p.is_symlink() for p in (path, *path.parents)): raise OSError(f"refusing symlinked artifact path: {path}")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), 0o644)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode): raise OSError(f"artifact is not a regular file: {path}")
        os.set_blocking(fd, True); os.ftruncate(fd, 0)
    except BaseException:
        os.close(fd); raise
    with os.fdopen(fd, "wb") as fh: fh.write(data)


@contextlib.contextmanager
def _pin_ledger(led_path: Path):
    fd = os.open(led_path, os.O_RDWR | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    try: yield fd, os.fstat(fd)
    finally: os.close(fd)


def _append_pinned(led_fd: int, led_path: Path, pre_st: os.stat_result, **kw) -> bool:
    proc_led = Path(f"/proc/self/fd/{led_fd}")
    try:
        cur_st = led_path.lstat()
        ok = not any(p.is_symlink() for p in (led_path, *led_path.parents)) and (cur_st.st_dev, cur_st.st_ino) == (pre_st.st_dev, pre_st.st_ino)
    except OSError: ok = False
    if not ok: kw.setdefault("detail", {})["ledger_tampered"], kw["outcome"] = True, "fail"
    if ok or proc_led.exists(): Ledger(proc_led if proc_led.exists() else led_path).append("dispatch_completed", **kw)
    return ok


def _check_readonly(baseline: dict | None, baseline_path: Path | None, workdir: Path, detail: dict) -> list[str]:
    if baseline is None or baseline_path is None: return []
    detail["readonly_baseline"], v = str(baseline_path), []
    try:
        if not (g := verify_unchanged(workdir, baseline)).passed: v.extend(g.violations)
    except PlanningGuardError as exc: v.append(str(exc))
    try:
        if load_baseline(baseline_path) != baseline: v.append("readonly baseline file was modified")
    except PlanningGuardError as exc: v.append(f"readonly baseline tampered: {exc}")
    detail["readonly_violation" if v else "readonly_verified"] = v or True
    return v


def _capture_diff_patch(workdir: Path, sha: str, patch_path: Path) -> bytes:
    """Capture repo-root-normalized (<sha>..HEAD or working-tree) diff.patch bundle."""
    workdir = Path(workdir)
    if not sha or "\0" in sha or sha.startswith("-") or not workdir.is_dir():
        raise ValueError("invalid SHA or missing workdir")
    base_env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}

    def git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "--no-optional-locks", *args], cwd=str(cwd),
                              env=env or base_env, capture_output=True, timeout=30)

    top_p = git(workdir, "rev-parse", "--show-toplevel")
    if top_p.returncode != 0 or not top_p.stdout.strip():
        raise ValueError("workdir is not inside a git work tree")
    top = Path(os.fsdecode(top_p.stdout.rstrip(b"\r\n")))
    if git(top, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}").returncode != 0:
        raise ValueError(f"SHA is unreachable: {sha}")
    flags = ("--no-ext-diff", "--no-textconv", "--no-color", "--no-relative",
             "--submodule=short", "--src-prefix=a/", "--dst-prefix=b/", "--binary")
    st = git(top, "status", "--porcelain", "--untracked-files=normal")
    if st.returncode != 0:
        raise RuntimeError("git status failed")
    if not st.stdout.strip():
        head = git(top, "diff", *flags, sha, "HEAD")
        if head.returncode != 0:
            raise RuntimeError("git diff failed")
        patch_bytes = head.stdout
    else:
        idx_p, obj_p = git(top, "rev-parse", "--git-path", "index"), git(top, "rev-parse", "--git-path", "objects")
        if idx_p.returncode != 0 or obj_p.returncode != 0:
            raise RuntimeError("git rev-parse --git-path failed")
        real_idx = Path(os.fsdecode(idx_p.stdout.rstrip(b"\r\n")))
        real_obj = Path(os.fsdecode(obj_p.stdout.rstrip(b"\r\n")))
        real_idx = real_idx if real_idx.is_absolute() else (top / real_idx).resolve()
        real_obj = real_obj if real_obj.is_absolute() else (top / real_obj).resolve()
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            tmp_idx, tmp_obj = td_p / "index", td_p / "objects"
            for sub in ("info", "pack"):
                (tmp_obj / sub).mkdir(parents=True)
            if real_idx.is_file():
                shutil.copy2(real_idx, tmp_idx)
            prev_alt = base_env.get("GIT_ALTERNATE_OBJECT_DIRECTORIES", "")
            alts = f"{real_obj}{os.pathsep}{prev_alt}" if prev_alt else str(real_obj)
            iso_env = {**base_env, "GIT_INDEX_FILE": str(tmp_idx),
                       "GIT_OBJECT_DIRECTORY": str(tmp_obj),
                       "GIT_ALTERNATE_OBJECT_DIRECTORIES": alts}
            if git(top, "add", "-A", env=iso_env).returncode != 0:
                raise RuntimeError("git add temporary index failed")
            wt = git(top, "diff", *flags, "--cached", sha, env=iso_env)
            if wt.returncode != 0:
                raise RuntimeError("git diff cached failed")
            patch_bytes = wt.stdout
    _write_nofollow(patch_path, patch_bytes)
    return patch_bytes


def execute_sealed(path: Path, *, ledger: Ledger, route: Route, story: str, role: str,
                   workdir: Path, sha: str, toolsets: str, timeout: int,
                   baseline: dict | None, baseline_path: Path | None) -> int:
    """Execute one sealed stage and record its evidence and terminal outcome."""
    usage_path = path.with_suffix(".usage.json")
    ledger.append("dispatch_started", story=story, role=role,
               model=route.model, detail={"package": str(path),
                                          "provider": route.provider, "model": route.model})
    led_path = ledger.path
    with _pin_ledger(led_path) as (led_fd, pre_st):
        try:
            res = hermes.run(path, model=route.model, workdir=workdir, usage_path=usage_path,
                             toolsets=toolsets, provider=route.provider, timeout_s=timeout)
            if not isinstance(res.usage, dict): raise hermes.AdapterError("usage metadata must be a JSON object")
            _ = res.model, res.tokens, res.cost_usd
        except (OSError, UnicodeDecodeError, TypeError, ValueError, AttributeError, hermes.AdapterError) as exc:
            err_d = {"error": str(exc), "provider": route.provider, "model": route.model}
            _check_readonly(baseline, baseline_path, workdir, err_d)
            _append_pinned(led_fd, led_path, pre_st, story=story, role=role, model=route.model, outcome="fail", detail=err_d)
            print(f"REFUSED: {exc}", file=sys.stderr); return 2
        out_path, patch_path = path.with_suffix(".output.txt"), path.with_suffix(".diff.patch")
        detail = {"exit": res.exit_code, "usage": str(usage_path), "output": str(out_path), "provider": route.provider, "model": res.model or route.model}
        violations = _check_readonly(baseline, baseline_path, workdir, detail)
        try: _write_nofollow(out_path, (res.stdout + ("\n--- STDERR ---\n" + res.stderr if res.stderr else "")).encode("utf-8"))
        except OSError as exc: detail["output_error"] = str(exc)
        try:
            detail["diff_patch_bytes"] = len(_capture_diff_patch(workdir, sha, patch_path))
            detail["diff_patch"] = str(patch_path)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc: detail["diff_patch_error"] = str(exc)
        if baseline is not None:
            for v in _check_readonly(baseline, baseline_path, workdir, detail):
                if v not in violations: violations.append(v)
            if violations: detail["readonly_violation"] = violations; detail.pop("readonly_verified", None)
        ok_led = _append_pinned(led_fd, led_path, pre_st, story=story, role=role, model=res.model or route.model,
                                tokens=res.tokens, cost_usd=res.cost_usd, wall_s=res.wall_s,
                                outcome="fail" if (violations or not res.ok) else "ok", detail=detail)
        if violations or not ok_led:
            print("REFUSED: " + "; ".join(violations or ["ledger destination tampered"]), file=sys.stderr); return 2
    print(f"exit={res.exit_code} wall={res.wall_s:.1f}s "
          f"tokens={res.tokens} model={res.model}")
    if not res.ok:
        print(res.stderr[-1000:], file=sys.stderr)
    return 0 if res.ok else 1
