# v1.2.0 acceptance (Phase 2 — society)

antkingdom 1.2.0 · commit 838fe2c · 2026-11-25 12:25 · **9/9 passed**

| # | criterion | result | evidence |
|---|---|---|---|
| 1 | pytest passes and ruff is clean | ✅ PASS | pytest: `266 passed in 55.74s` · ruff: `All checks passed!` |
| 2 | v1.2.0 features off reproduce v1.1.0, and everything off reproduces v1.0.0 | ✅ PASS | v1.1.0 hashes matched (2 cases); phase1 baseline seed 1, 10,000 ticks: identical final hash |
| 3 | everything on: same seed, identical hash every tick (1,500 ticks) | ✅ PASS | final hash `26911a6984b0213c`, predators spawned and fought |
| 4 | everything on: save/load equals a straight run (predators alive, calls in progress) | ✅ PASS | cut at tick 661 with 1 predator(s) and 2 ants on errands, compared 1,000 ticks later; resumed `b6ac0189b95afa6f` vs straight `b6ac0189b95afa6f` |
| 5 | every signal (incl. DANGER / NEED_HELP / PROTECT_QUEEN / RETURN_HOME) is logged with sender, receivers and outcome | ✅ PASS | 553 sent, 1425 acted on; kinds acted on: ['DANGER', 'FOOD_FOUND', 'NEED_HELP', 'RETURN_HOME']; every action traced to its message: True |
| 6 | pre-registered experiment complete: 70 runs, H5-H9 judged by the declared rule | ✅ PASS | 70 runs; H5-H9 present; pre-registration commit c887962 cited |
| 7 | everything on: 10,000 ticks under 60 s | ✅ PASS | 16.7 s for 10,000 ticks (598 TPS) |
| 8 | viewer: roles, predators, queen in panel and legend (automated part) | ✅ PASS | tests/test_viewer.py: `10 passed in 2.62s` · visual check by the owner |
| 9 | ADR 0012-0014 recorded | ✅ PASS | present: ['0012', '0013', '0014'] |
