# HANDOFF — Guided Factory Test Run on Media Ingestion Engine (MIE)

**Created:** 2026-11-30  
**Mode:** Owner-driven, Merlin-guided live run — Randy drives the factory step by step to see every gate, artifact, and review loop in action on real MIE software.

---

## 0. Cold-Start Checks (Run First in the Fresh Session)

1. Load skills immediately:
   - `skill_view(name="agentic-software-factory")`
   - `skill_view(name="media-ingestion-engine")`
   - `skill_view(name="pr-review-rounds")`
   - `skill_view(name="github-projects-v2")`
2. Verify both repositories are clean and synced before touching anything:
   - **Control plane (`software-factory`):** `/home/merlin/Work/software-factory` (`agentmerlin8/software-factory`, `main` == `origin/main`, 296 passed / 8 skipped, all 5 `FTR-BKO` upgrades live).
   - **Product repo (`media-ingestion-engine`):** `/home/merlin/media-ingestion-engine` (`agentmerlin8/media-ingestion-engine`, PRIVATE, `main` == `origin/main` @ `829aad8`, 0 open PRs). Never use `~/.copilot/repos/media-ingestion-engine` (stale legacy cache).
   - Note: MIE currently has 4 leftover worktrees under `/home/merlin/Work/factory-*` from older issue #109 experiments — leave them untouched and create any new story worktree under `/home/merlin/.hermes/cache/scratch/wt-mie-<slug>` off `origin/main`.

---

## 1. Goal of This Session

Randy wants to **test our newly upgraded Software Factory (`software-factory`) by driving it with Merlin's guidance** to build and ship real software for **Media Ingestion Engine (`~/media-ingestion-engine`)**.

Important UX rule for Merlin in this session:
- **Guide, don't black-box.** Explain each stage briefly before/as we run it, show Randy the real CLI commands, sealed dispatch packages, `.readonly-baseline.json`, `.diff.patch` bundles, `DECOMPOSITION.md` `Resolved vs. Escalated Decisions` table, `gates.pre_review` verdict JSON, reviewer verdicts, and PR convergence, and let Randy make the PO/architect calls at every human gate.

---

## 2. What Upgraded Factory Capabilities Are Ready to Exercise

All 5 `FTR-BKO` improvements (`BKO-1..5`) are now live in `/home/merlin/Work/software-factory`:
1. **`CHARTER.md` governance (`BKO-3` / `factory/charter.py`):**
   - Autonomy tier (`oss` / `client-production`), `LOAD_BEARING` path globs (e.g., `src/Mie.Infrastructure/Persistence/Migrations/**`, `dashboard/src/contract/types.ts`, `.github/workflows/**`, `docker-compose*.yml`), `TESTS_ARE_LOAD_BEARING: true`, stack-specific `GATES` (`dotnet` or `dashboard` vitest/tsc), and `STOP_IF` (`max_changed_lines: 400`, `max_pending_reviews: 3`).
2. **Shift-left Decomposition & Escalation Table (`BKO-5` / `factory/spec.py` + `process/decomposer.md`):**
   - Decomposer inspects MIE read-only, emits `DECOMPOSITION.md` with `Dependency order`, `## Shared Seam Contracts`, and `## Resolved vs. Escalated Decisions` (`RESOLVED` from codebase evidence vs `ESCALATED` for Randy's PO call) + `<=6`-AC vertical story specs, validated by `python -m factory check-decomp <path>`.
3. **Read-Only Planning & Review Baseline Guard (`BKO-5` / `factory/planning_guard.py`):**
   - `python -m factory dispatch` automatically snapshots `<story>-<role>-<seq>.readonly-baseline.json` before `intake`, `decomposer`, `planner`, `plan_reviewer`, or `reviewer` runs and proves zero mutations to MIE's checkout, index, refs, or permissions on exit.
4. **Centralized Role-to-Model Routing & Stage `diff.patch` Bundles (`BKO-4` / `workspace.json` + `factory/cli.py`):**
   - `workspace.json` routes `decomposer`/`planner`/`plan_reviewer`/`reviewer` -> `copilot/mai-code-2` and `coder`/`intake` -> `copilot/mai-code-2-flash` (with `--provider` / `--model` CLI overrides for cross-family review `gemini-4-carbon`), and archives repo-root-normalized `<story>-<role>-<seq>.diff.patch` alongside `.output.txt` and `.usage.json` out-of-repo in `runs/<run-id>/dispatch/`.
5. **Universal Git-Revert Test Proof & Untouched Pre-Existing Tests (`BKO-2` + `BKO-1` / `factory/mutation.py` + `factory/gates.py` + `factory/announcements.py`):**
   - `gates.pre_review` reverse-patches non-test changes to prove new tests genuinely **FAIL without the fix and PASS with the fix**, blocks silent edits to pre-existing tests (`TESTS_ARE_LOAD_BEARING`), checks `<=400` product+visual lines (`<=150–180` target), and enforces scoped assistive-tech announcements on React/TSX changes.

---

## 3. Step-by-Step Guided Runbook for the New Session

### Step 1 — Pick the MIE Target with Randy (1 clarify / discussion turn)
Ask Randy whether he already has a specific MIE capability in mind or wants to pick from MIE's live open candidates:
- **Option A — New MIE feature idea (full intake/decomposer -> story -> PR -> live stack tour):** Randy describes what he wants MIE to do in plain language; we run shift-left decomposition (`DECOMPOSITION.md` + `Resolved vs. Escalated Decisions` table), resolve any `ESCALATED` PO choices with him, and execute slice 1 end-to-end.
- **Option B — Transcript UI slice (`STORY-040` #100 -> `STORY-041` #101 / `STORY-042` #102 / `STORY-043` #103):**
  - `#100 STORY-040`: Analysis read API — proposals/observations/topics transport for the transcript view (backend/API slice, unblocks the UI screens; UI screens also exercise Randy's Storybook visual gate!).
- **Option C — Crisp single-slice MIE backend warmup:**
  - `#94`: `mie-worker` ignores `OTEL_EXPORTER=none` (console metric export floods worker logs), OR
  - `#80`: `CostEntryRow` Dapper `DateTimeOffset` TypeHandler race, OR
  - `STORY-026` (manual Refresh button on EpisodeListPage — frontend slice with server 409 throttle already built!).

### Step 2 — Set Up the Run Directory & MIE `CHARTER.md`
- Create run workspace in state/control-plane repo: `/home/merlin/Work/software-factory/runs/mie-<slug>/` (`ledger.jsonl`, `stories/`, `dispatch/`).
- Draft (or configure) MIE's `CHARTER.md` for the chosen stack surface:
  - For **.NET backend** slices (`PATH="$HOME/.dotnet:$PATH"`, `DOTNET_ROOT="$HOME/.dotnet"`):
    - `build_cmd`: `["/home/merlin/.dotnet/dotnet", "build", "MediaIngestionEngine.sln", "-c", "Release", "--nologo"]`
    - `lint_cmd`: `["/home/merlin/.dotnet/dotnet", "format", "MediaIngestionEngine.sln", "--verify-no-changes", "--no-restore"]`
    - `test_cmd`: targeted `dotnet test --project tests/<Project>/<Project>.csproj -c Release` (remember the MTP `--project` SDK 10.0.100 rule from `media-ingestion-engine` skill!).
  - For **`dashboard/` frontend** slices:
    - `build_cmd`: `["npm", "--prefix", "dashboard", "run", "build"]` (plus `npx tsc -b`!)
    - `test_cmd`: `["npx", "--prefix", "dashboard", "vitest", "run", "--project", "unit"]`
    - Plus Storybook visual approval gate before route wiring if adding/changing a screen!

### Step 3 — Walk the Factory Pipeline Together
1. **Decompose / Plan (Read-Only Guarded):**
   - Run `decomposer` / `planner` + `plan_reviewer` via `python -m factory dispatch` (`--ledger`, `--dispatch-dir` outside `~/media-ingestion-engine` so `planning_guard` enforces 100% read-only `workdir`!).
   - Validate `DECOMPOSITION.md` with `python -m factory check-decomp` and story spec (`<=6` ACs, mandatory failure-mode AC, `Manifest`, `Named tests`).
   - Review `ESCALATED` rows (if any) with Randy before coding.
2. **Code in Isolated Worktree:**
   - Branch `/home/merlin/.hermes/cache/scratch/wt-mie-<story>` off `origin/main` (`829aad8`).
   - Dispatch `coder` (`copilot/mai-code-2-flash`), inspect generated `<story>-coder-01.diff.patch` and `.usage.json`.
3. **Deterministic Gates + Fresh-Context Cross-Family Review:**
   - Run `gates.pre_review` (`prove_new_tests` fail-without-fix proof, `untouched_tests`, `pr_size`, `manifest`, `secrets`, `announcements`/`security`).
   - Dispatch cold cross-family `reviewer` (`copilot/gemini-4-carbon --reasoning low`, guarded by `planning_guard`) and converge to `VERDICT: PASS` locally BEFORE pushing.
4. **PR + Copilot Review Convergence + Human Merge + Live Stack Verification:**
   - Open PR on `agentmerlin8/media-ingestion-engine`, sync board #4 (`MIE Factory`) / issue stage, request & monitor `copilot-pull-request-reviewer` (note: on private MIE repo, remember `gh api repos/.../pulls/N/reviews` + `pulls/N/comments` work while `gh pr checks` needs local CI repro if fine-grained token 403s — check live auth scopes first!).
   - Hand Randy the converged PR for human squash-merge, then verify live on MIE (`./dev.sh up` / `./dev.sh status` / smoke probe) if runtime-observable!
