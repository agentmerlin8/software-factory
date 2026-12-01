"""Resolve run-scoped writes relative to the factory checkout."""
import re
from pathlib import Path


def run_directory(name: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", name):
        raise ValueError(f"invalid run identifier: {name!r}")
    path = Path("runs") / name
    for candidate in (path.parent, path, path / "ledger.jsonl", path / "dispatch"):
        if candidate.is_symlink():
            raise ValueError(f"symlinked run path: {candidate}")
    return path
