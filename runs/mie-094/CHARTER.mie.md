# Repository Charter — Media Ingestion Engine (.NET Backend Surface)

Human-owned governance policy for `agentmerlin8/media-ingestion-engine` (`BKO-3` / `OC-14`).
Agents must never modify this file without explicit human approval (`allow_policy_edit=True`).

- **Tier (`client-production`):** Deterministic gates and fresh-context cross-family reviews run before PR; Copilot code review required on PR; human owns every merge.
- **Load-bearing paths:** Database migrations, frozen frontend DTO contracts, Compose topology, and CI workflows elevate touching stories to `large` risk (`deep` gates + human diff review) and forbid unattended existing-test edits.
- **Stop conditions:** Cap product+visual review surface at `400` lines (`<=150` target) and pause when `>3` PRs await human review.

```yaml
CHARTER_STATUS: ready
TIER: client-production
TESTS_ARE_LOAD_BEARING: true
LOAD_BEARING: ["CHARTER.md", "workspace.json", ".github/workflows/**", "docker-compose*.yml", "src/Mie.Infrastructure/Persistence/Migrations/**", "dashboard/src/contract/types.ts"]
GATES:
  build_cmd: ["/home/merlin/.dotnet/dotnet", "build", "MediaIngestionEngine.sln", "-c", "Release", "--nologo"]
  test_cmd: ["/home/merlin/.dotnet/dotnet", "test", "--project", "tests/Mie.Worker.Tests/Mie.Worker.Tests.csproj", "-c", "Release", "--no-build"]
  lint_cmd: ["/home/merlin/.dotnet/dotnet", "format", "MediaIngestionEngine.sln", "--verify-no-changes", "--no-restore"]
STOP_IF:
  max_changed_lines: 400
  max_pending_reviews: 3
```
