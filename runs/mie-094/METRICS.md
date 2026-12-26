# SKEL-1 comparison — factory vs control

| story | arm | tokens (coder/non) | overhead | wall_s | human_min | defects | cost_usd |
|---|---|---|---|---|---|---|---|
| MIE-094 | factory | 1183349/1392941 | 1.18 | 1865.83 | 2.00 | 0 | 0.00 |
| MIE-094 | control | not recorded | — | — | — | — | — |

## Headline: process-overhead-ratio (non-coder / coder tokens)
- factory: 1392941 / 1183349 = 1.177
- control: 0 / 0 = not recorded (no coder tokens)

## Kill criterion (OC-16)
Factory must win on human-minutes OR escaped defects at a
cost multiple the owner accepts — else STOP and reconsider.
