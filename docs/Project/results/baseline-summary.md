# Phase 1 baseline — A* vs greedy

antkingdom 1.0.0 · commit 62d88af · config `configs/default.toml` · seeds 1-5 · 10,000 ticks per run

| metric | astar | greedy |
|---|---:|---:|
| food_collected | 2,000.0 ± 0.0 | 1,900.4 ± 222.7 |
| avg_trip_ticks | 122.8 ± 19.6 | 214.3 ± 73.5 |
| exploration_coverage | 1.0 ± 0.0 | 1.0 ± 0.0 |
| deaths_total | 0.0 ± 0.0 | 108.2 ± 74.9 |
| avg_energy | 70.4 ± 3.9 | 56.5 ± 4.8 |
| tps | 413.6 ± 17.0 | 679.0 ± 257.6 |
| ticks_to_half_food | 960.0 ± 253.5 | 1,810.0 ± 1,057.9 |
| ticks_to_all_food | 2,320.0 ± 417.7 | 4,100.0 ± 1,948.1 (4/5 runs) |
