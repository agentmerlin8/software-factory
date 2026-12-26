# GitHub Issue #94 — agentmerlin8/media-ingestion-engine

**Title:** bug: mie-worker ignores OTEL_EXPORTER=none — console metric export floods worker logs
**Labels:** bug, factory
**Base SHA:** 829aad8fd297102ac76108e15fd86618c1240af4

## Summary

Compose sets `OTEL_EXPORTER: "none"` for both `mie-api` and `mie-worker`, but the worker does not honor it: `src/Mie.Worker/Program.cs` (~L296–324) selects the exporter as `var exporter = builder.Configuration["OTEL_EXPORTER"] ?? "console";` then branches `if (otlp) -> AddOtlpExporter(); else -> AddConsoleExporter();` — so the value `none` falls into the else-branch and registers the **console exporter for both tracing and metrics**.

`src/Mie.Api/Program.cs` (~L93–120) guards the same block with `else if (!string.Equals(exporter, "none", StringComparison.OrdinalIgnoreCase))`, so `none` is suppressed there. The two hosts disagree; only the worker floods.

## Observed (2026-10-06, STORY-036 closeout live-proof capture)

Worker log since container start: 2,375 lines total — 3 structured Serilog lines (`OrphanSweepService` sweeps) and ~2,370 OpenTelemetry console METRICS dump lines (`Resource associated with Metrics: ... Metric Name: dns.lookup.duration ...`). Zero error impact; it drowns the structured log stream and inflates runtime log volume/retention.

## Evidence pointers

- `src/Mie.Worker/Program.cs` — tracing + metrics exporter selection, no `none` branch.
- `src/Mie.Api/Program.cs` — same block WITH the `none` guard (contrast).
- `docker-compose.yml` — `OTEL_EXPORTER: "none"` on both services (~L106 / L161).
- Related history: `tests/Mie.Integration.Tests/TestModuleInitializer.cs` sets `OTEL_EXPORTER=none` in test assemblies; the runtime worker path ignored it.

## Fix direction

Mirror the Api guard in the Worker's exporter selection (tracing + metrics; a shared helper or extracted Worker telemetry registration helper is fine), plus a pin/unit test in a NEW test file under `tests/Mie.Worker.Tests/` (remember `TESTS_ARE_LOAD_BEARING: true` — do NOT modify pre-existing test files!) so the worker exporter registration behavior (`otlp`, `none`, `console`/unset, case-insensitivity, whitespace/unknown fallback) is directly unit-tested and cannot drift again.
