# Society re-run R2 (pre-registered, ADR 0015)

antkingdom 1.2.1 · commit 8e55497 · base `configs/default.toml` · seeds 1-10 · 10,000 ticks · predators {'enabled': True, 'first_spawn': 500, 'spawn_interval': 600, 'max_predators': 1, 'give_up_ticks': 100, 'chase_radius': 4, 'predator_health': 30.0, 'soldier_damage': 5.0, 'alarm_cooldown': 30, 'avoid_radius': 8}

Decision rule: paired t-test by seed, two-sided, alpha 0.05. *supported* = significant in the expected direction; *contradicted* = significant the other way; *inconclusive* = not significant (not the same as 'no effect').

## Conditions — mean ± sd

| condition | predation_rate | deaths_predation | ticks_to_half_food | food_collected | population_end | predators killed / left | collapsed |
|---|---:|---:|---:|---:|---:|---:|---:|
| E1_soldier0.0 | 22.63 ± 5.70 | 175.4 ± 11.9 | 717 ± 142 | 2,000 ± 0 | 26 ± 12 | 0.0 ± 0.0 / 14.9 ± 0.3 | 0/10 |
| E1_soldier0.1 | 11.73 ± 3.51 | 146.3 ± 24.9 | 766 ± 146 | 2,000 ± 0 | 55 ± 25 | 2.4 ± 0.7 / 13.1 ± 0.6 | 0/10 |
| E1_soldier0.2 | 5.09 ± 3.68 | 83.2 ± 52.9 | 820 ± 155 | 2,000 ± 0 | 118 ± 53 | 7.0 ± 1.1 / 8.7 ± 1.2 | 0/10 |
| E2_queen_off | 13.98 ± 4.89 | 156.0 ± 23.0 | 771 ± 190 | 2,000 ± 0 | 45 ± 23 | 2.4 ± 0.8 / 12.9 ± 0.7 | 0/10 |
| E2_queen_on | 3.68 ± 0.99 | 63.6 ± 14.6 | 878 ± 179 | 2,000 ± 0 | 137 ± 15 | 8.6 ± 2.1 / 7.4 ± 2.1 | 0/10 |

## Hypotheses

Missing ticks_to_half_food: verdict A drops the seed; verdict B sets it to the run length. Both are pre-registered and both are shown.

| hypothesis | comparison | metric | expected | mean change | sd | t | seeds | n (dropped) | verdict A | verdict B |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| H5r soldiers reduce predation | E1_soldier0.1 vs E1_soldier0.0 | predation_rate | lower | -10.89 | 7.21 | -4.78 | 10/10 lower | 10 (0) | **supported** | same (nothing missing) |
| H6r soldiers slow foraging | E1_soldier0.2 vs E1_soldier0.0 | ticks_to_half_food | higher | +103.00 | 47.15 | +6.91 | 10/10 higher | 10 (0) | **supported** | same (nothing missing) |
| H7r the queen reduces predation | E2_queen_on vs E2_queen_off | predation_rate | lower | -10.30 | 4.95 | -6.58 | 10/10 lower | 10 (0) | **supported** | same (nothing missing) |
| H8r the queen changes foraging speed | E2_queen_on vs E2_queen_off | ticks_to_half_food | any | +107.00 | 54.38 | +6.22 | 0 lower, 10 higher | 10 (0) | **supported** | same (nothing missing) |

## Queen (E2, queen on) — share of ticks per priority

GATHER 20.4% · EXPLORE 53.0% · DEFEND 24.2% · CONSERVE 2.4%
