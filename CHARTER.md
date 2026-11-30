# Repository Charter

Human-owned governance policy for `agentmerlin8/software-factory` (`OC-14`, `ADDY-2`).
Agents must never modify this file without explicit human approval (`allow_policy_edit=True`).

- **Tier (`oss`):** Deterministic gates and fresh-context reviews run automatically; human owns every merge.
- **Load-bearing paths:** Elevate touching stories to `large` risk (`deep` gates + human diff review) and forbid unattended existing-test edits.
- **Stop conditions:** Cap product+visual review surface at `400` lines and pause when `>3` PRs await human review.

```yaml
CHARTER_STATUS: ready
TIER: oss
TESTS_ARE_LOAD_BEARING: true
LOAD_BEARING: ["CHARTER.md", "controller-policy.json", "workspace.json", "factory/controller.py", ".github/workflows/**"]
GATES:
  build_cmd: null
  test_cmd: [".venv/bin/pytest", "-q"]
  lint_cmd: null
STOP_IF:
  max_changed_lines: 400
  max_pending_reviews: 3
```
