# Predation audit — config R5, seeds 101-110, 10,000 ticks

Settings: {'enabled': True, 'first_spawn': 500, 'spawn_interval': 300, 'max_predators': 2, 'give_up_ticks': 50, 'flee_avoid': True, 'sprint_interval': 16, 'satiety_kills': 10, 'handling_ticks': 2, 'soldier_hold': True, 'chase_radius': 6, 'predator_health': 30.0, 'soldier_damage': 5.0, 'alarm_cooldown': 30, 'avoid_radius': 8}

Share of predation deaths with each flag (summed over seeds); frozen = longest run of
ticks an awake, off-nest, non-soldier ant stood still (max over seeds).

| condition | deaths | near_nest | stacked | chain | after_meal | closing_in | spawn_tick | sprint_tick | unseen | soldier | frozen (max) | frozen ants >=300 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E1_soldier0.0 | 691 | 2% | 0% | 0% | 0% | 0% | 0% | 99% | 0% | 0% | 5 | 0 |
| E1_soldier0.1 | 642 | 1% | 1% | 0% | 4% | 0% | 0% | 75% | 0% | 26% | 7 | 0 |
| E1_soldier0.2 | 497 | 0% | 2% | 0% | 6% | 0% | 0% | 71% | 0% | 31% | 8 | 0 |
| E2_queen_off | 571 | 0% | 3% | 0% | 6% | 0% | 0% | 71% | 0% | 29% | 6 | 0 |
| E2_queen_on | 449 | 0% | 2% | 0% | 6% | 0% | 0% | 68% | 0% | 33% | 8 | 0 |
