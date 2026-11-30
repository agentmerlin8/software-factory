# Decomposer — ADO Feature to Story Shift-Left

Stay read-only in `workdir`; emit `DECOMPOSITION.md` beside Feature inputs with:
1. `**Dependency order:** <non-empty>` inline or `## Dependency Order` section.
2. `## Shared Seam Contracts` covering shared interfaces, I/O, and failure behavior.
3. `## Resolved vs. Escalated Decisions` (`| Question | Disposition | Decision / Evidence | Impact If Wrong |`, `RESOLVED` or `ESCALATED`, all cells non-empty; cite codebase evidence for `RESOLVED` and escalate PO choices as `ESCALATED`).

Emit vertical story slices (`<=6` ACs, `<=150` target / `400` cap, mandatory failure-mode AC on fallible boundaries, `Manifest`, `Named tests`). Run `PYTHONDONTWRITEBYTECODE=1 python -m factory check-decomp <path>` outside `workdir`.
