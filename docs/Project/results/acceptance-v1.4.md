# v1.4.0 acceptance (colony-level evolution, Phase 3)

antkingdom 1.4.0 · commit 4957252 · 2026-11-27 00:20 · **9/9 passed**

| # | criterion | result | evidence |
|---|---|---|---|
| 1 | pytest passes (incl. every pinned hash since v1.0.0) and ruff is clean | ✅ PASS | pytest: `357 passed in 61.58s (0:01:01)` · ruff: `All checks passed!` |
| 2 | engine unchanged: a published R5 run reproduces, and the hand-set genome gives the pinned v1.1.0 hash | ✅ PASS | R5 E1_soldier0.2 seed 3: same hash · hand-set genome, seed 42, 1,000 ticks: `00993c1fd16394a0` |
| 3 | a genome cannot touch the world's physics (ADR 0020) | ✅ PASS | genes refused: ['colony.energy_per_move', 'colony.perception_radius', 'danger.max_predators'] |
| 4 | the evaluator refuses test seeds unless unlocked, and seeds outside the three sets | ✅ PASS | seed 401: PermissionError · seed 5: ValueError · seed 150: ValueError · simulations run: 0 |
| 5 | evolution is reproducible (same search seed, same generations) and random search spends the same budget | ✅ PASS | two searches identical: True · budget 24 vs 24 runs |
| 6 | the experiment ran as pre-registered (ADR 0023, commit 4957252): 10 searches, equal budgets, 570 runs, H10-H12 judged | ✅ PASS | 10 searches · equal budgets: True · commits cited: ['4957252'] · 570 runs · hypotheses present: True |
| 7 | published experiment runs reproduce bit for bit (a 1,200-tick and a 10,000-tick run) | ✅ PASS | evolution_12 test seed 417: same hash; hand test_long seed 405: same hash |
| 8 | configs/default.toml: 10,000 ticks under 60 s | ✅ PASS | 26.2 s for 10,000 ticks (382 TPS) |
| 9 | ADR 0019-0023 recorded; REPORT Part V and lesson 06 written | ✅ PASS | ADRs present: ['0019', '0020', '0021', '0022', '0023'] · Part V: True · lesson 06: True |
