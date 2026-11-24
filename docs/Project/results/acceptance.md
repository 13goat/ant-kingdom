# Phase 1 acceptance

antkingdom 1.0.0 · commit 62d88af · 2026-11-24 22:11 · **11/11 passed**

| # | criterion | result | evidence |
|---|---|---|---|
| 1 | pytest passes and ruff is clean | ✅ PASS | pytest: `............................                                             [100%]` · ruff: `All checks passed!` |
| 2 | seed 42, 1,000 ticks twice: identical hash every tick | ✅ PASS | 1,000/1,000 ticks matched, final hash `44cb21e9a6b96e12` |
| 3 | pygame appears only inside render/ | ✅ PASS | no leaks (also enforced by tests/test_architecture.py) |
| 4 | headless: 200 ants, 100x100, 10,000 ticks in under 60 s, TPS reported | ✅ PASS | 23.5 s = 425 TPS (200 ants, 100x100) |
| 5 | food_collected > 0 at tick 5,000 and the cumulative curve never falls | ✅ PASS | food_collected at tick 5,000 = 2000; non-decreasing over 201 samples: True |
| 6 | baseline metrics recorded (collected, trip, coverage, deaths, TPS) | ✅ PASS | runs\baseline\summary.md (found) |
| 7 | viewer opens, draws, panel + 6 key bindings (automated part) | ✅ PASS | tests/test_viewer.py: `.......                                                                  [100%]` · visual check by a person: see TEST_REPORT.md |
| 8 | explain ant 5: a decision record with reasons every tick | ✅ PASS | 20/20 ticks logged, every record has perception, action and reasons: True (command: `antkingdom explain --ant 5`) |
| 9 | save at 500 -> load -> run to 1,000 equals running straight to 1,000 | ✅ PASS | resumed `44cb21e9a6b96e12` vs straight `44cb21e9a6b96e12` |
| 10 | queen dies -> simulation ends, with an event | ✅ PASS | finished_reason=queen_dead, ticks after death=1, events=[{'reason': 'queen_dead'}] |
| 11 | at least 3 ADRs in docs/decisions/ | ✅ PASS | 6: ['0001-grid-indexing.md', '0002-food-only-on-reachable-cells.md', '0003-obstacle-density-cap.md', '0004-four-way-movement.md', '0005-policy-purity-and-conflicts.md', '0006-baseline-food-supply.md'] |
