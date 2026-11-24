# Phase 2 communication experiment

antkingdom 1.0.0 · commit f76bccf · base `configs/phase1_baseline.toml` · 5 seeds · 10,000 ticks · metrics every 10 ticks

## Perception radius 2 — mean ± sd over 5 seeds

| metric | none | pheromone | signal | both |
|---|---:|---:|---:|---:|
| ticks_to_half_food | 1,090 ± 289 | 784 ± 174 | 1,022 ± 313 | 778 ± 162 |
| ticks_to_all_food | 2,500 ± 306 | 1,956 ± 457 | 2,554 ± 421 | 1,948 ± 439 |
| avg_trip_ticks | 122.3 ± 19.3 | 120.5 ± 22.5 | 122.2 ± 21.0 | 121.4 ± 21.9 |
| sources_found | 5.0 ± 0.0 | 5.0 ± 0.0 | 5.0 ± 0.0 | 5.0 ± 0.0 |
| mean_discovery_tick | 72 ± 17 | 91 ± 53 | 89 ± 55 | 70 ± 23 |
| coverage_at_1000 | 0.961 ± 0.006 | 0.891 ± 0.022 | 0.951 ± 0.015 | 0.896 ± 0.035 |
| deaths | 0.0 ± 0.0 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| signals_acted | 0 ± 0 | 0 ± 0 | 106 ± 22 | 171 ± 50 |
| trail_follow_steps | 0 ± 0 | 9,131 ± 1,053 | 0 ± 0 | 7,736 ± 903 |

**Paired change vs none on the same map — ticks_to_half_food, radius 2:**

| condition | mean change | sd | maps faster | paired t | p < 0.05 | maps dropped |
|---|---:|---:|---:|---:|:-:|---:|
| pheromone | -306 | 135 | 5/5 | -5.07 | yes | 0 |
| signal | -68 | 43 | 5/5 | -3.52 | yes | 0 |
| both | -312 | 142 | 5/5 | -4.90 | yes | 0 |

## Perception radius 5 — mean ± sd over 5 seeds

| metric | none | pheromone | signal | both |
|---|---:|---:|---:|---:|
| ticks_to_half_food | 946 ± 248 | 782 ± 178 | 932 ± 336 | 772 ± 166 |
| ticks_to_all_food | 2,298 ± 417 | 1,924 ± 449 | 2,148 ± 437 | 1,862 ± 322 |
| avg_trip_ticks | 122.8 ± 19.6 | 121.1 ± 21.5 | 120.1 ± 20.3 | 119.2 ± 22.4 |
| sources_found | 5.0 ± 0.0 | 5.0 ± 0.0 | 5.0 ± 0.0 | 5.0 ± 0.0 |
| mean_discovery_tick | 58 ± 15 | 76 ± 44 | 76 ± 47 | 111 ± 47 |
| coverage_at_1000 | 0.933 ± 0.020 | 0.881 ± 0.044 | 0.925 ± 0.028 | 0.896 ± 0.046 |
| deaths | 0.0 ± 0.0 | 0.0 ± 0.0 | 0.0 ± 0.0 | 0.0 ± 0.0 |
| signals_acted | 0 ± 0 | 0 ± 0 | 129 ± 66 | 168 ± 63 |
| trail_follow_steps | 0 ± 0 | 7,303 ± 817 | 0 ± 0 | 6,435 ± 1,252 |

**Paired change vs none on the same map — ticks_to_half_food, radius 5:**

| condition | mean change | sd | maps faster | paired t | p < 0.05 | maps dropped |
|---|---:|---:|---:|---:|:-:|---:|
| pheromone | -164 | 117 | 5/5 | -3.14 | yes | 0 |
| signal | -14 | 90 | 3/5 | -0.35 | no | 0 |
| both | -174 | 98 | 5/5 | -3.98 | yes | 0 |

## Hypotheses

Two rules are reported for H1. The **pre-registered** rule is the one written in
PHASE2.md §4.4 before any data existed. The **paired** rule was adopted after the
independent review; it is the statistically appropriate test for this design and the
reason for the change is recorded in ADR 0011. Both are shown so the change is visible.

| hypothesis | condition | radius | pre-registered rule | paired t-test |
|---|---|---:|---|---|
| H1 | pheromone | 2 | not supported (784±174 vs 1,090±289, ranges overlap) | supported (t = -5.07, 5/5 maps faster) |
| H1 | signal | 2 | not supported (1,022±313 vs 1,090±289, ranges overlap) | supported (t = -3.52, 5/5 maps faster) |
| H1 | pheromone | 5 | not supported (782±178 vs 946±248, ranges overlap) | supported (t = -3.14, 5/5 maps faster) |
| H1 | signal | 5 | not supported (932±336 vs 946±248, ranges overlap) | not supported (t = -0.35, 3/5 maps faster) |

| hypothesis | condition | gain at r2 | gain at r5 | verdict |
|---|---|---:|---:|---|
| H2 | pheromone | +306 | +164 | supported |
| H2 | signal | +68 | +14 | supported |
| H2 | both | +312 | +174 | supported |

| hypothesis | radius | coverage@1000 change (pheromone vs none) | paired t | verdict |
|---|---:|---:|---:|---|
| H3 | 2 | -0.069 | -6.05 | supported |
| H3 | 5 | -0.052 | -2.69 | not supported |

| hypothesis | radius | pheromone change | signal change | signal vs pheromone |
|---|---:|---:|---:|---:|
| H4 | 2 | -306 | -68 | t = +3.55: signal significantly slower |
| H4 | 5 | -164 | -14 | t = +1.74: no significant gap |
