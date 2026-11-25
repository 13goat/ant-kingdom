# Predation audit — config R5, seeds 101-110, 10,000 ticks

Settings: {'enabled': True, 'first_spawn': 500, 'spawn_interval': 300, 'max_predators': 2, 'give_up_ticks': 50, 'flee_avoid': True, 'sprint_interval': 16, 'satiety_kills': 10, 'handling_ticks': 2, 'chase_radius': 6, 'predator_health': 30.0, 'soldier_damage': 5.0, 'alarm_cooldown': 30, 'avoid_radius': 8}

Share of predation deaths with each flag (summed over seeds); frozen = longest run of
ticks an awake, off-nest, non-soldier ant stood still (max over seeds).

| condition | deaths | near_nest | stacked | chain | spawn_tick | sprint_tick | unseen | soldier | frozen (max) | frozen ants >=300 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E1_soldier0.0 | 691 | 2% | 0% | 0% | 0% | 99% | 0% | 0% | 5 | 0 |
| E1_soldier0.1 | 697 | 1% | 2% | 0% | 0% | 73% | 0% | 28% | 5 | 0 |
| E1_soldier0.2 | 453 | 0% | 2% | 0% | 0% | 69% | 0% | 31% | 10 | 0 |
| E2_queen_off | 577 | 1% | 3% | 0% | 0% | 71% | 0% | 30% | 9 | 0 |
| E2_queen_on | 480 | 0% | 2% | 0% | 0% | 62% | 0% | 38% | 3 | 0 |
