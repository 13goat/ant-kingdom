# v1.2.0 experiments (pre-registered)

antkingdom 1.1.0 · commit 838fe2c · pre-registered at `c887962` · base `configs/default.toml` · seeds 1-10 · 10,000 ticks

Decision rule (spec 5.4): paired t-test by seed, two-sided, alpha 0.05. *supported* = significant in the expected direction; *contradicted* = significant the other way; *inconclusive* = not significant (not the same as 'no effect').

## Conditions — mean ± sd

| condition | deaths_predation | ticks_to_half_food | food_collected | population_end | predators_killed | mean_compliance | collapsed |
|---|---:|---:|---:|---:|---:|---:|---:|
| E1_soldier0.0 | 162.1 ± 42.1 | 641 ± 71 (7/10) | 1,194 ± 293 | 39 ± 42 | 0.0 ± 0.0 | 0.000 ± 0.000 | 5/10 |
| E1_soldier0.1 | 171.7 ± 36.9 | 804 ± 201 | 1,580 ± 243 | 29 ± 37 | 2.4 ± 0.8 | 0.000 ± 0.000 | 6/10 |
| E1_soldier0.2 | 185.3 ± 25.0 | 839 ± 189 | 1,910 ± 103 | 16 ± 25 | 6.0 ± 1.2 | 0.000 ± 0.000 | 7/10 |
| E2_queen_off | 172.6 ± 35.7 | 791 ± 220 | 1,660 ± 310 | 28 ± 36 | 2.9 ± 0.6 | 0.000 ± 0.000 | 6/10 |
| E2_queen_on | 195.9 ± 6.4 | 903 ± 208 | 2,000 ± 0 | 5 ± 6 | 26.9 ± 3.0 | 0.371 ± 0.025 | 1/10 |
| E3_scout0.0 | 0.0 ± 0.0 | 717 ± 142 | 2,000 ± 0 | 201 ± 0 | 0.0 ± 0.0 | 0.000 ± 0.000 | 0/10 |
| E3_scout0.1 | 0.0 ± 0.0 | 729 ± 163 | 2,000 ± 0 | 201 ± 0 | 0.0 ± 0.0 | 0.000 ± 0.000 | 0/10 |

## Hypotheses

| hypothesis | comparison | metric | expected | mean change | sd | t | seeds | n (dropped) | verdict |
|---|---|---|---|---:|---:|---:|---:|---:|---|
| H5 soldiers reduce predation | E1_soldier0.1 vs E1_soldier0.0 | deaths_predation | lower | +9.6 | 68.2 | +0.45 | 4/10 lower | 10 (0) | **inconclusive** |
| H6 soldiers slow foraging | E1_soldier0.2 vs E1_soldier0.0 | ticks_to_half_food | higher | +102.9 | 49.9 | +5.45 | 7/7 higher | 7 (3) | **supported** |
| H7 the queen reduces predation | E2_queen_on vs E2_queen_off | deaths_predation | lower | +23.3 | 32.4 | +2.27 | 5/10 lower | 10 (0) | **contradicted** |
| H8 the queen changes foraging speed | E2_queen_on vs E2_queen_off | ticks_to_half_food | any | +112.0 | 50.5 | +7.01 | 0 lower, 10 higher | 10 (0) | **supported** |
| H9 scouts speed up foraging | E3_scout0.1 vs E3_scout0.0 | ticks_to_half_food | lower | +12.0 | 42.1 | +0.90 | 3/10 lower | 10 (0) | **inconclusive** |

## Queen (E2, queen on) — share of ticks per priority

GATHER 16.0% · EXPLORE 21.3% · DEFEND 61.3% · CONSERVE 1.5%
