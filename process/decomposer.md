# Decomposer — ADO Feature to Story Shift-Left

Stay read-only in `workdir`: inspect code and specs only; do not edit, stage, or commit.
Emit `DECOMPOSITION.md` beside the Feature inputs.

## Required decomposition

1. Declare `**Dependency order:** <non-empty>` inline or add `## Dependency Order` with a non-empty body.
2. Add `## Shared Seam Contracts` with non-empty contracts for interfaces, I/O, failure behavior, and ownership.
3. Add `## Resolved vs. Escalated Decisions` with this exact four-column table:

| Question | Disposition | Decision / Evidence | Impact If Wrong |
|---|---|---|---|
| Ambiguity | `RESOLVED` | Evidence or explicit owner decision | Consequence |

Only `RESOLVED` or `ESCALATED` is valid. Every cell must be non-empty. Put human PO choices in `ESCALATED`; cite codebase evidence for resolved rows. Pipes in inline code or escaped pipes are valid.

## Story slices

Produce at most 6 acceptance criteria per vertical, independently mergeable story. Target <=150 changed lines and use 400 as the hard cap. Every fallible boundary (git, JSON, files, network, subprocess, storage) needs a mandatory failure-mode AC. Define `Manifest` and `Named tests` for every story; no work outside the manifest.

Before finishing, run `PYTHONDONTWRITEBYTECODE=1 python -m factory check-decomp <path>` outside `workdir`. Read-only guards forbid mutating non-ignored files, git index, or git refs in `workdir`.
