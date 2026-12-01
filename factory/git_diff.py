"""Byte-preserving Git queries for policy and regression gates."""
import subprocess
from pathlib import Path


def git_bytes(workdir: Path, args: list[str], stdin: bytes | None = None) -> tuple[int, bytes, bytes]:
    try:
        p = subprocess.run(["git", *args], cwd=str(workdir), input=stdin, capture_output=True)
        return p.returncode, p.stdout, p.stderr
    except OSError as exc:
        return 127, b"", str(exc).encode(errors="replace")


def diff_entries(workdir: Path, base: str) -> tuple[str | None, list[tuple[str, list[str]]], str | None]:
    if not base or base.startswith("-"):
        return None, [], "misconfigured: invalid base ref"
    rc, out, err = git_bytes(workdir, ["rev-parse", "--is-inside-work-tree"])
    if rc != 0 or out.strip() != b"true":
        detail = err.decode(errors="replace").strip() or "workdir is not inside a git work tree"
        return None, [], f"misconfigured: {detail}"
    rc, st_out, _ = git_bytes(workdir, ["status", "--porcelain", "--untracked-files=normal"])
    if rc != 0 or st_out.strip():
        return None, [], "misconfigured: working tree is not clean"
    rc, mb_out, _ = git_bytes(workdir, ["merge-base", base, "HEAD"])
    merge_base = mb_out.strip().decode(errors="replace") if rc == 0 else ""
    if not merge_base:
        return None, [], f"misconfigured: merge-base failed for {base}"
    rc, d_out, _ = git_bytes(workdir, ["diff", "--name-status", "-z", "--find-renames", merge_base, "HEAD"])
    if rc != 0:
        return None, [], "misconfigured: git diff failed"
    entries: list[tuple[str, list[str]]] = []
    toks, i = d_out.split(b"\0"), 0
    while i < len(toks) and toks[i]:
        kind = toks[i].decode(errors="replace")[:1]
        n_paths = 2 if kind in ("R", "C") else 1
        if i + n_paths >= len(toks):
            return None, [], "misconfigured: malformed git diff status"
        entries.append((kind, [toks[i + k].decode(errors="replace") for k in range(1, n_paths + 1)]))
        i += 1 + n_paths
    return merge_base, entries, None
