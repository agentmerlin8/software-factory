# Review findings — mined view

3 findings · 1 repo(s) · 1 PR(s)

## Recurring classes (what keeps coming back)

| class | count | meaning |
|---|---|---|
| `self-certifying-test` | 1 | Regression test passes on the defective code (proves nothing) |
| `test-gap` | 1 | Named test does not assert the acceptance criterion |
| `untrusted-boundary` | 1 | External data parsed without element validation |

## Rounds per PR (OC-17 target: fewer than 5)

| repo | PR | rounds | vs target |
|---|---|---|---|
| agentmerlin8/media-ingestion-engine | #0 | 1 | within target |

## Escape rate by round (are we improving?)

| round | findings | escaped gate | escaped review | fixed |
|---|---|---|---|---|
| 1 | 3 | 3 | 0 | 0 |

## Classes with NO deterministic check yet

- `self-certifying-test` — Regression test passes on the defective code (proves nothing)
- `test-gap` — Named test does not assert the acceptance criterion
- `untrusted-boundary` — External data parsed without element validation

_Each of these is a gate-extension candidate: the next occurrence is preventable, not just fixable._

## Who catches what (and how often they are wrong)

| source | real defects | refuted by execution | precision |
|---|---|---|---|
| gemini-3.8-flash | 3 | 0 | 100% |

_Precision here means 'survived execution', not 'was useful' — a refuted claim still costs a verification cycle._
