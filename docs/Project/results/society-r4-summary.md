# Society re-run R4 (pre-registered, ADR 0017)

antkingdom 1.2.1 · commit 6e03c79 · base `configs/default.toml` · seeds 1-10 · 10,000 ticks · predators {'enabled': True, 'first_spawn': 500, 'spawn_interval': 300, 'max_predators': 2, 'give_up_ticks': 50, 'flee_avoid': True, 'sprint_interval': 16, 'satiety_kills': 10, 'chase_radius': 6, 'predator_health': 30.0, 'soldier_damage': 5.0, 'alarm_cooldown': 30, 'avoid_radius': 8}

Decision rule: paired t-test by seed, two-sided, alpha 0.05, df = pairs - 1 (9 when no seed is dropped). *supported* = significant in the expected direction; *contradicted* = significant the other way; *inconclusive* = not significant (not the same as 'no effect').

## Conditions — mean ± sd

| condition | predation_rate | deaths_predation | ticks_to_half_food | food_collected | population_end | ticks survived | predators killed / left / full | collapsed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E1_soldier0.0 | 4.84 ± 1.16 | 79.3 ± 15.8 | 720 ± 148 | 2,000 ± 0 | 122 ± 16 | 10,000 ± 0 | 0.0 ± 0.0 / 31.7 ± 0.5 / 4.9 ± 1.4 | 0/10 |
| E1_soldier0.1 | 4.58 ± 0.89 | 75.6 ± 11.9 | 766 ± 146 | 2,000 ± 0 | 124 ± 13 | 10,000 ± 0 | 0.8 ± 0.6 / 31.1 ± 0.7 / 4.7 ± 1.1 | 0/10 |
| E1_soldier0.2 | 3.96 ± 1.15 | 66.7 ± 16.1 | 825 ± 163 | 2,000 ± 0 | 134 ± 16 | 10,000 ± 0 | 2.8 ± 1.9 / 29.1 ± 1.9 / 2.9 ± 1.9 | 0/10 |
| E2_queen_off | 5.84 ± 1.44 | 91.5 ± 17.8 | 770 ± 184 | 2,000 ± 0 | 109 ± 18 | 10,000 ± 0 | 0.4 ± 0.5 / 31.3 ± 0.7 / 5.9 ± 1.7 | 0/10 |
| E2_queen_on | 4.22 ± 1.35 | 69.5 ± 17.8 | 870 ± 172 | 2,000 ± 1 | 132 ± 18 | 10,000 ± 0 | 3.6 ± 2.0 / 28.4 ± 2.0 / 2.8 ± 1.5 | 0/10 |

## Hypotheses

Missing ticks_to_half_food: verdict A drops the seed; verdict B sets it to the run length. Both are pre-registered and both are shown.

| hypothesis | comparison | metric | expected | mean change | sd | t | seeds | n (dropped) | verdict A | verdict B |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| H5-R4 soldiers reduce predation | E1_soldier0.1 vs E1_soldier0.0 | predation_rate | lower | -0.27 | 1.33 | -0.63 | 6/10 lower | 10 (0) | **inconclusive** | same (nothing missing) |
| H6-R4 soldiers slow foraging | E1_soldier0.2 vs E1_soldier0.0 | ticks_to_half_food | higher | +105.00 | 48.59 | +6.83 | 10/10 higher | 10 (0) | **supported** | same (nothing missing) |
| H7-R4 the queen reduces predation | E2_queen_on vs E2_queen_off | predation_rate | lower | -1.62 | 1.72 | -2.98 | 8/10 lower | 10 (0) | **supported** | same (nothing missing) |
| H8-R4 the queen changes foraging speed | E2_queen_on vs E2_queen_off | ticks_to_half_food | any | +100.00 | 52.92 | +5.98 | 0 lower, 10 higher | 10 (0) | **supported** | same (nothing missing) |

## Who died, and when (secondary, not judged)

| condition | predation deaths | of which soldiers | non-soldiers | on sprint ticks |
|---|---:|---:|---:|---:|
| E1_soldier0.0 | 79.3 ± 15.8 | 0.0 ± 0.0 | 79.3 ± 15.8 | 62.2 ± 13.9 |
| E1_soldier0.1 | 75.6 ± 11.9 | 20.0 ± 0.0 | 55.6 ± 11.9 | 45.7 ± 9.4 |
| E1_soldier0.2 | 66.7 ± 16.1 | 27.2 ± 9.9 | 39.5 ± 9.0 | 33.9 ± 7.6 |
| E2_queen_off | 91.5 ± 17.8 | 19.9 ± 0.3 | 71.6 ± 17.8 | 59.4 ± 15.0 |
| E2_queen_on | 69.5 ± 17.8 | 31.7 ± 11.8 | 37.8 ± 11.5 | 35.4 ± 8.7 |

## Queen (E2, queen on) — share of ticks per priority

GATHER 25.6% · EXPLORE 34.2% · DEFEND 38.9% · CONSERVE 1.2%
