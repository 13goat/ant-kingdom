# Society re-run R3 (pre-registered, ADR 0016)

antkingdom 1.2.1 · commit 718ea4a · base `configs/default.toml` · seeds 1-10 · 10,000 ticks · predators {'enabled': True, 'first_spawn': 500, 'spawn_interval': 300, 'max_predators': 2, 'give_up_ticks': 50, 'flee_avoid': True, 'sprint_interval': 16, 'satiety_kills': 10, 'chase_radius': 6, 'predator_health': 30.0, 'soldier_damage': 5.0, 'alarm_cooldown': 30, 'avoid_radius': 8}

Decision rule: paired t-test by seed, two-sided, alpha 0.05, df = pairs - 1 (9 when no seed is dropped). *supported* = significant in the expected direction; *contradicted* = significant the other way; *inconclusive* = not significant (not the same as 'no effect').

## Conditions — mean ± sd

| condition | predation_rate | deaths_predation | ticks_to_half_food | food_collected | population_end | ticks survived | predators killed / left / full | collapsed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E1_soldier0.0 | 5.77 ± 1.51 | 89.9 ± 18.8 | 720 ± 148 | 2,000 ± 0 | 111 ± 19 | 10,000 ± 0 | 0.0 ± 0.0 / 31.9 ± 0.3 / 5.6 ± 2.2 | 0/10 |
| E1_soldier0.1 | 4.88 ± 1.12 | 79.9 ± 15.2 | 766 ± 146 | 2,000 ± 0 | 121 ± 15 | 10,000 ± 0 | 1.8 ± 1.2 / 30.2 ± 1.2 / 4.1 ± 1.0 | 0/10 |
| E1_soldier0.2 | 4.08 ± 1.38 | 68.5 ± 19.1 | 825 ± 163 | 2,000 ± 0 | 132 ± 19 | 10,000 ± 0 | 4.0 ± 1.8 / 28.0 ± 1.8 / 2.5 ± 2.0 | 0/10 |
| E2_queen_off | 4.42 ± 1.08 | 73.6 ± 16.4 | 773 ± 192 | 2,000 ± 0 | 127 ± 16 | 10,000 ± 0 | 1.4 ± 1.1 / 30.6 ± 1.1 / 4.3 ± 1.6 | 0/10 |
| E2_queen_on | 3.83 ± 0.71 | 65.5 ± 10.9 | 870 ± 172 | 2,000 ± 0 | 136 ± 11 | 10,000 ± 0 | 4.8 ± 1.3 / 27.2 ± 1.3 / 1.9 ± 1.1 | 0/10 |

## Hypotheses

Missing ticks_to_half_food: verdict A drops the seed; verdict B sets it to the run length. Both are pre-registered and both are shown.

| hypothesis | comparison | metric | expected | mean change | sd | t | seeds | n (dropped) | verdict A | verdict B |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| H5-R3 soldiers reduce predation | E1_soldier0.1 vs E1_soldier0.0 | predation_rate | lower | -0.89 | 1.76 | -1.60 | 7/10 lower | 10 (0) | **inconclusive** | same (nothing missing) |
| H6-R3 soldiers slow foraging | E1_soldier0.2 vs E1_soldier0.0 | ticks_to_half_food | higher | +105.00 | 48.59 | +6.83 | 10/10 higher | 10 (0) | **supported** | same (nothing missing) |
| H7-R3 the queen reduces predation | E2_queen_on vs E2_queen_off | predation_rate | lower | -0.59 | 1.42 | -1.31 | 8/10 lower | 10 (0) | **inconclusive** | same (nothing missing) |
| H8-R3 the queen changes foraging speed | E2_queen_on vs E2_queen_off | ticks_to_half_food | any | +97.00 | 58.51 | +5.24 | 1 lower, 9 higher | 10 (0) | **supported** | same (nothing missing) |

## Queen (E2, queen on) — share of ticks per priority

GATHER 21.8% · EXPLORE 38.8% · DEFEND 37.8% · CONSERVE 1.6%
