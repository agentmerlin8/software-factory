# HANDOFF — Software Factory rewrite

**For a fresh session picking up remotely. Read this first, then the docs.**

> **FTR-BKO (#13: OSS Bake-Off Factory Improvements) is COMPLETE (5 of 5 merged):**
> - **Merged:** `BKO-1` (#14, PR #19 @ `d063eb4`), `BKO-2` (#15, PR #20 @ `3571bae`), `BKO-3` (#16, PR #21 @ `beefd4b`), `BKO-4` (#17, PR #22 @ `5c9eee9`, 3 rounds), `BKO-5` (#18, PR #23 @ `03f5509`, 5 rounds). Suite: `296 passed, 8 skipped`. All 5 OSS bake-off upgrades (`announcements` scoping, `prove_new_tests` + `untouched_tests`, `CHARTER.md` + `LOAD_BEARING` + self-mod guard, centralized `workspace.json` Copilot role-to-model routing + stage `diff.patch` bundles, and `planning_guard` read-only baseline enforcement + `DECOMPOSITION.md` `Resolved vs. Escalated Decisions` table + `process/decomposer.md`) are LIVE on `main`!
> - **Ledger & specs:** `runs/ftr-bko/ledger.jsonl` (`run_completed`) and `runs/ftr-bko/stories/{DECOMPOSITION,BKO-1..5}.md`.
Last updated: 2026-12-21 · provider budget ban live (`copilot` structurally refused) · `FTR-BKO` 5/5 complete · `main` == `origin/main`, clean.

> **2026-12-21 — PROVIDER BUDGET BAN (owner directive, Randy):** the Copilot plan
> is OVER BUDGET → **no Copilot tokens for the rest of December 2026**; factory
> work runs strictly on the Alibaba token-plan pool. Implemented structurally,
> not by discipline:
> - `workspace.json`: every role → `custom:alibaba-token-plan`
>   (`intake`/`coder` = `deepseek-v4.1-flash`, `decomposer`/`planner` =
>   `qwen3.8-max`, `plan_reviewer`/`reviewer` = `glm-5.3`), `copilot_review: "off"`,
>   `banned_providers: ["copilot"]`, `allowed_providers: ["custom:alibaba-token-plan"]`.
> - `factory/policy.py`: `banned_providers` + `allowed_providers` are enforced —
>   a banned or non-allowlisted provider is REFUSED from config **and** from a CLI
>   `--provider` override; a model-only route is refused while a policy is set
>   (it would fall through to the process default provider); banning `copilot`
>   requires `copilot_review="off"`.
> - Default Hermes model/route moved to `deepseek-v4.1-flash` via
>   `custom:alibaba-token-plan` (config backup: `config.yaml.bak-precopilotban-*`).
> - Cross-family review is preserved INSIDE the pool: planner `qwen3.8-max` vs
>   plan_reviewer `glm-5.3`; coder `deepseek-v4.1-flash` vs reviewer `glm-5.3`
>   (second reviewer slot: `qwen3.8-flash`).
> - Proof: unit suite `306 passed, 8 skipped`; four CLI refusal paths exit 2 with
>   no ledger row; a real dispatch through the live route completed via Alibaba
>   (2,327 in / 46 out tokens, `detail.provider = custom:alibaba-token-plan`).

## 0. Cold start (do this before anything else)

```bash
cd ~/Work/software-factory
git fetch -q origin && git status -sb        # expect: clean, main == origin/main
gh issue list --repo agentmerlin8/software-factory --state open
```

- Repo: `agentmerlin8/software-factory` (**PUBLIC** since 2026-11-14, Randy's call —
  public+Free unlocks branch protection; see EXP-3), local `~/Work/software-factory`.
- Old repo `agentmerlin8/ai-software-factory` is PRIVATE, kept as a read-only
  salvage source. Do NOT refactor it.
- Board: https://github.com/orgs/agentmerlin8/projects/5 (org project #5).
- This is a META/design session's product. The next work is BUILD (experiments
  + walking skeleton), not more design review.

## 1. What this project is

A CLI-driven "software factory": plain description → guided intake with live
Storybook wireframes → PRD + design docs → features → stories → plan / fresh-
context review / code / cross-family review / test → merged PR → CI/CD →
deployable artifact. Trunk-based. GitHub-native control plane. All state in a
dedicated state repo (Obsidian-vault shaped), separate from product repos.
Target audience: **engineering professionals** building software autonomously.
First demo: a to-do app built from a description, not pre-specced.

**The current strategy (Fable review 2, ratified): BUILD WITH CUTS.** Do not
freeze contracts before executing. Build a minimum factory (v1), run 5 real
to-do stories locally with a control arm, and test whether the factory beats a
coding agent directly. If it doesn't win on human-minutes or defects at an
acceptable cost multiple, STOP and reconsider (the kill criterion, OC-16).

## 2. Read order (the repo is the state)

1. `README.md` — overview + board guide.
2. `docs/vision.md` — the design, 13 sections. §11 is the walking-skeleton
   roadmap (v1 first); §5 is the full architecture (north star, marked).
3. `docs/open-calls.md` — **all 16 owner calls (OC-1…OC-16) RATIFIED.** This is
   the decision record. Do not re-litigate ratified calls.
4. `docs/design-review-2-disposition-2026-11-14.md` — Fable review 2 (issue #2),
   the "build with cuts" verdict, OC-12…16.
5. `docs/design-review-disposition-2026-11-14.md` — Fable review 1 (issue #1).
6. `docs/grill-round3-…`, `grill-round4-…`, `grill-record-…`,
   `grill-disposition-…`, `grill-regrill-round2-…` — the four grill rounds.
7. `docs/lineage.md` — what we salvage vs scrap from the old kit.
8. `docs/fable-review-2-prompt.md` — the prompt used for Fable review 2.

## 3. The 16 ratified decisions (summary — full text in open-calls.md)

- OC-1: keep old repo, private, read-only salvage.
- OC-2: cloud = GitHub Actions (north star; CUT from v1).
- OC-3: trunk-based, squash, one commit per story; feature-acceptance gate.
- OC-4: autonomy = gate policy, measured promotion (Level 3 CUT from v1).
- OC-5: dogfood after one story end-to-end (north star).
- OC-6: Storybook spike early (informs SKEL-2).
- OC-7: harness-agnostic intake, Hermes first.
- OC-8: state in a DEDICATED state repo (Obsidian vault), separate from product
  repos AND from ~/Notes; scoped person/team/org; mineable. (team/org + mining
  CUT from v1.)
- OC-9: merge/Copilot-review/remediation policy configurable (modes 2/3 + knobs
  CUT from v1; v1 = mode 1 human-merges-every-story).
- OC-10: escalation by deterministic decision class + assumption log (not
  confidence).
- OC-11: engineers are the audience; architecture approval gates first-class.
- OC-12: **walking skeleton replaces the P1 contract freeze.** Contracts v0;
  freeze after ~10 real stories; intake pulled forward.
- OC-13: **v1 cut list** (see §4).
- OC-14: **controller-writer security** — agents never hold a state-repo write
  token; a controller job (no model/product code) validates+appends; two
  identities (agent App / controller App); works on Free plan.
- OC-15: **merge = update-before-review + "require branches up to date"**; cut
  merge-tree protocol + auto-revert; post-merge compare is an alarm only.
- OC-16: **baseline + kill criterion** — control arm; stop if factory doesn't
  win; process-overhead-ratio metric; seeded-defect calibration moved to v1.

## 4. v1 scope (OC-13 cuts) — what NOT to build yet

CUT from v1: cloud adapter; merge modes 2/3 + Level 3; claim leases; team/org
scope; state-vault mining; multi-repo stories; flag registry; board custom
fields (use labels); LIVE/SCREENSHOT wireframe tiers (use a local Storybook
URL); Copilot-review/remediation knobs; PRD-versioning gate / reduced-assurance
/ regression suite (add on first real case); 4 design approvals (use 1);
Obsidian renders beyond one status file. Full vision = north star, post-v1.

## 5. Current work items (the board)

| Issue | Item | Status | Stage | Next |
|---|---|---|---|---|
| #13 | FTR-BKO: Fold 5 OSS Bake-Off Improvements | Done | Done | All 5 slices (`BKO-1..5`) merged & verified on `main` |
| #14 | BKO-1: Announcement gate scoping (`OWN-1`) | Done | Done | Merged PR #19 @ `d063eb4` |
| #15 | BKO-2: Git-revert test proof & untouched tests (`ADDY-1`) | Done | Done | Merged PR #20 @ `3571bae` |
| #16 | BKO-3: Repository Charter `CHARTER.md` (`ADDY-2`) | Done | Done | Merged PR #21 @ `beefd4b` (4 rounds < 5 target) |
| #17 | BKO-4: Role-to-model routing & `diff.patch` bundles (`FAB-1`) | Done | Done | Merged PR #22 @ `5c9eee9` (3 rounds < 5 target) |
| #18 | BKO-5: Read-only planning guard & decision table (`DRC-1`) | Done | Done | Merged PR #23 @ `03f5509` (5 rounds <= 5 target) |
| #12 | PROD-1: Factory dashboard | In Progress | Merging | `DSH-5` PR #5 open in `agentmerlin8/factory-dashboard` |
| #3–#9 | v1 Walking Skeleton (`SKEL-1..5`, `EXP-1..2`) | Done | Done | Complete 2026-11-15; all 3 hypotheses proven |

**Current state:** `FTR-BKO` (#13) is complete (`296 passed, 8 skipped`). **NEXT SESSION HANDOFF:** See **`HANDOFF-MIE-TEST-RUN.md`** — Randy wants to test-drive the upgraded Software Factory with Merlin's guidance to build real software for **Media Ingestion Engine (`~/media-ingestion-engine`)**.
Note on board sync: `.github/workflows/auto-add-to-board.yml` currently references retired `BOARD_PAT`, so update Project #5 (`PVT_kwDOFE6csM4Brohy`) item `Status` and `Stage` fields directly via `gh api graphql` at each stage transition.
EXP-1/EXP-2/EXP-3 are DONE (2026-11-14) — results in `docs/experiments/`.
Key findings that shape the build: (a) repo is now PUBLIC (Randy's call) —
public+Free unlocks branch protection/rulesets/strict up-to-date gate
(EXP-3 verified: stale merge refused 405, updated passes); OC-15's original
mechanism stands, controller workaround withdrawn; (b) GITHUB_TOKEN
approvals are org-blocked, App approvals work; (c) controller App needs
`checks: write` added; (d) Actions concurrency cancels pending runs —
controller needs retry/requeue; (e) SKEL-4 must register a REAL required
status check — `strict:true` with an empty checks list is a no-op.
The org stays **Free**; the controller-writer model (OC-14) still holds
(agents never hold state-repo write tokens), with branch protection now
available as defense-in-depth.

## 6. Board mechanics (IDs for scripting)

- Project node id: `PVT_kwDOFE6csM4Brohy` (org project #5).
- Status field `PVTSSF_lADOFE6csM4Brohyzhp6VnA`: Backlog `4d1655fd`,
  In Progress `f5520423`, Done `410c13ad`.
- Stage field `PVTSSF_lADOFE6csM4Brohyzhp6V2g`: Planning `2376bfca`,
  Coding `2dae1f9f`, Reviewing `302d7aae`, Testing `5205f969`, Merging
  `8fb99c10`, Blocked `0ee7a97b`, Done `ebf1d14d`.
- Work Type field `PVTSSF_lADOFE6csM4Brohyzhp6WD8`: Feature `ed990710`,
  Story `b7adc3d9`, Experiment `95a2e295`, Review `aa34d067`, Bug `b6e8794a`.
- Auto-add workflow `.github/workflows/auto-add-to-board.yml` is LIVE and
  verified (open→Backlog, close→Done). Needs `BOARD_PAT` secret (set; classic
  PAT, `project`+`repo` scopes). GITHUB_TOKEN cannot access Projects v2.
- **GraphQL gotcha:** inline object literals; build mutations with `printf -v`
  (escaped multiline quotes break in the Actions shell — this bug was fixed).
  Load the `github-projects-v2` skill before board scripting.
- Group-by columns are UI-only (one-time human click): Board view → Group →
  Status; Pipeline view → Group → Stage. May already be done.
- When moving an item through the pipeline, set its Stage field (and the
  `stage:*` label) so the board reflects reality. The ledger is truth; the
  board is a render.

## 7. Standing conventions (IMPORTANT)

- **Labeling rule (Randy):** NEVER 1–2 letter IDs for questions/answers/
  decisions/findings/notes. Use 3+ letter acronyms or short words (OC-, MRG-,
  SEC-, ECN-, HUM-, OVR-, PRD-, SKEL-, EXP-). Skill:
  `randy-labeling-convention`. Re-label external short IDs on intake.
- **Memory cap:** user/memory stores have char limits (raised to 2000/3000).
  Procedures → skills; project state → repo; only small always-relevant facts
  → memory. Don't loop on memory-save failures.
- **Process lessons (Fable review 2, accepted):** EXECUTE load-bearing claims
  in reviews (don't just check text presence — a 20-line script refuted a
  claim two review rounds passed); require a cut list each round (100%
  acceptance is a warning); prefer the platform's own guarantee over clever
  mechanisms; threat-model the whole token→repo map.
- Randy has ADHD tendencies: batch questions, drive threads to done, don't
  make him repeat himself. Replies in English. Persona: wizened old mage,
  warm/measured/plain-spoken.
- Factory runs start in FRESH chats; repo is the state. This handoff is the
  bridge.

## 8. Environment

- Host: Linux (Omarchy). gh authenticated as `agentmerlin8-ops` (scopes incl.
  project, repo, workflow, read:org). Org `agentmerlin8` = **Free plan**.
- Models: session on alibaba-token-plan (Qwen/DeepSeek/GLM pool). Cross-family
  review pairs available in-pool. Delegation pinning: see `subagent-model-
  pinning` skill (pin → spawn → restore, one step each; verify the model line).
- Relevant skills: agentic-software-factory, runtime-agnostic-factory,
  github-projects-v2, github-auth, subagent-model-pinning, spec-intake-grill,
  project-idea-intake, randy-labeling-convention, long-document-authoring.

## 9. Vault note

`~/Notes/Projects/Software Factory (rewrite) — Vision.md` mirrors the status.
Update it when milestones land. Vault commits: Agent Merlin
<agentmerlin8@gmail.com>.