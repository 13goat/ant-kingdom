# Society re-run R5 (pre-registered, ADR 0018)

antkingdom 1.2.1 · commit 8a40dfb · base `configs/default.toml` · seeds 1-10 · 10,000 ticks · predators {'enabled': True, 'first_spawn': 500, 'spawn_interval': 300, 'max_predators': 2, 'give_up_ticks': 50, 'flee_avoid': True, 'sprint_interval': 16, 'satiety_kills': 10, 'handling_ticks': 2, 'soldier_hold': True, 'chase_radius': 6, 'predator_health': 30.0, 'soldier_damage': 5.0, 'alarm_cooldown': 30, 'avoid_radius': 8}

Decision rule: paired t-test by seed, two-sided, alpha 0.05, df = pairs - 1 (9 when no seed is dropped). *supported* = significant in the expected direction; *contradicted* = significant the other way; *inconclusive* = not significant (not the same as 'no effect').

## Conditions — mean ± sd

| condition | predation_rate | deaths_predation | ticks_to_half_food | food_collected | population_end | ticks survived | predators killed / left / full | collapsed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E1_soldier0.0 | 4.53 ± 1.41 | 74.5 ± 19.0 | 720 ± 148 | 2,000 ± 0 | 126 ± 19 | 10,000 ± 0 | 0.0 ± 0.0 / 31.7 ± 0.5 / 4.4 ± 1.6 | 0/10 |
| E1_soldier0.1 | 3.59 ± 1.53 | 61.4 ± 23.4 | 766 ± 146 | 2,000 ± 0 | 140 ± 23 | 10,000 ± 0 | 4.6 ± 1.0 / 27.3 ± 1.1 / 2.5 ± 2.3 | 0/10 |
| E1_soldier0.2 | 2.58 ± 0.74 | 45.9 ± 12.4 | 825 ± 163 | 2,000 ± 0 | 155 ± 12 | 10,000 ± 0 | 5.8 ± 2.7 / 26.2 ± 2.7 / 0.2 ± 0.4 | 0/10 |
| E2_queen_off | 2.69 ± 0.87 | 47.8 ± 13.8 | 772 ± 186 | 2,000 ± 0 | 153 ± 14 | 10,000 ± 0 | 4.0 ± 1.8 / 28.0 ± 1.8 / 0.7 ± 1.1 | 0/10 |
| E2_queen_on | 2.32 ± 0.68 | 42.0 ± 11.0 | 873 ± 190 | 2,000 ± 0 | 159 ± 11 | 10,000 ± 0 | 6.6 ± 2.9 / 25.4 ± 2.9 / 0.2 ± 0.4 | 0/10 |

## Hypotheses

Missing ticks_to_half_food: verdict A drops the seed; verdict B sets it to the run length. Both are pre-registered and both are shown.

| hypothesis | comparison | metric | expected | mean change | sd | t | seeds | n (dropped) | verdict A | verdict B |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| H5-R5 soldiers reduce predation | E1_soldier0.1 vs E1_soldier0.0 | predation_rate | lower | -0.93 | 1.81 | -1.63 | 7/10 lower | 10 (0) | **inconclusive** | same (nothing missing) |
| H6-R5 soldiers slow foraging | E1_soldier0.2 vs E1_soldier0.0 | ticks_to_half_food | higher | +105.00 | 48.59 | +6.83 | 10/10 higher | 10 (0) | **supported** | same (nothing missing) |
| H7-R5 the queen reduces predation | E2_queen_on vs E2_queen_off | predation_rate | lower | -0.37 | 0.90 | -1.31 | 6/10 lower | 10 (0) | **inconclusive** | same (nothing missing) |
| H8-R5 the queen changes foraging speed | E2_queen_on vs E2_queen_off | ticks_to_half_food | any | +101.00 | 37.84 | +8.44 | 0 lower, 10 higher | 10 (0) | **supported** | same (nothing missing) |

## Who died, and when (secondary, not judged)

| condition | predation deaths | of which soldiers | non-soldiers | on sprint ticks |
|---|---:|---:|---:|---:|
| E1_soldier0.0 | 74.5 ± 19.0 | 0.0 ± 0.0 | 74.5 ± 19.0 | 73.6 ± 18.9 |
| E1_soldier0.1 | 61.4 ± 23.4 | 15.3 ± 5.3 | 46.1 ± 19.2 | 46.5 ± 19.1 |
| E1_soldier0.2 | 45.9 ± 12.4 | 13.2 ± 5.8 | 32.7 ± 10.4 | 34.7 ± 10.6 |
| E2_queen_off | 47.8 ± 13.8 | 13.6 ± 5.3 | 34.2 ± 9.3 | 34.6 ± 10.1 |
| E2_queen_on | 42.0 ± 11.0 | 15.3 ± 7.5 | 26.7 ± 7.2 | 28.2 ± 7.9 |

## Queen (E2, queen on) — share of ticks per priority

GATHER 22.0% · EXPLORE 39.1% · DEFEND 37.7% · CONSERVE 1.1%
