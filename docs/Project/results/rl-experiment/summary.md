# Phase 4 experiment — summary (ADR 0028)

Test stage started 2026-11-28 19:03:00 at commit `cba0426`.

## Selected brains (validation maps 331-350; optimistic: the best of 8 checkpoints)

| Training seed | Chosen update | Food on selection maps | % of rules |
|---|---:|---:|---:|
| 1 | 35 | 1512.1 | 98.9% |
| 2 | 40 | 1535.7 | 100.5% |
| 3 | 45 | 1516.7 | 99.2% |
| 4 | 15 | 1475.0 | 96.5% |
| 5 | 45 | 1512.2 | 98.9% |

## Test maps 431-460 (mean food per 1,200-tick episode)

| Brain | Food | % of evolved rules | Min alive |
|---|---:|---:|---:|
| evolved | 1588.0 | 100.0% | 200 |
| hand | 1473.1 | 92.8% | 200 |
| imitation | 1590.6 | 100.2% | 200 |
| rl_1 | 1587.8 | 100.0% | 200 |
| rl_2 | 1599.7 | 100.7% | 200 |
| rl_3 | 1601.3 | 100.8% | 200 |
| rl_4 | 1544.1 | 97.2% | 200 |
| rl_5 | 1591.6 | 100.2% | 200 |

## Verdicts

| ID | By training seed (n = 5) | By map (n = 30) | Verdict |
|---|---|---|---|
| H13 RL vs evolved rules (two-sided) | -3.1, t = -0.30 (2 lower / 3 higher) | -3.1, t = -0.31 (17 lower / 13 higher) | **no detectable difference** |
| H14 RL beats hand-set rules | +111.8, t = 10.64 (0 lower / 5 higher) | +111.8, t = 9.06 (2 lower / 28 higher) | **supported** |
| H15 lead larger on training maps | — | Welch: -17.2, t = -1.21, df 58.0 | **inconclusive** |

Equivalence (secondary; both TOSTs must pass): margin ±47.6 (3% of the evolved rules). By map: 90% CI [-20.5, +14.2] (inside). By training seed: 90% CI [-25.5, +19.3] (inside) -> **equivalent within ±3%**

Imitation brain vs evolved rules (secondary): +2.6, t = 0.67 (17 lower / 12 higher)

## Long look (10,000 ticks)

| Brain | Maps | Mean food | Min alive | Mean tick of half the food |
|---|---|---:|---:|---:|
| evolved | 10 | 2000.0 | 200 | 705 |
| rl_2 | 10 | 2000.0 | 200 | 708 |
