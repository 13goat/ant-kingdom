# v1.1.0 acceptance (Phase 2 — communication)

antkingdom 1.1.0 · commit f76bccf · 2026-11-24 23:44 · **9/9 passed**

| # | criterion | result | evidence |
|---|---|---|---|
| 1 | pytest passes and ruff is clean | ✅ PASS | pytest: `214 passed in 19.00s` · ruff: `All checks passed!` |
| 2 | all Phase 2 features off: seeds 1-5 equal the v1.0.0 baseline exactly | ✅ PASS | food_collected, avg_trip_ticks, deaths and final state hash identical for all 5 seeds |
| 3 | all features on: same seed, identical hash every tick (1,000 ticks) | ✅ PASS | final hash `00993c1fd16394a0` |
| 4 | all features on: save/load equals a straight run, messages in flight | ✅ PASS | cut at tick 401 with 1 messages queued; resumed `850b98e40e3173de` vs straight `850b98e40e3173de` |
| 5 | every signal logged with sender, receivers and outcome | ✅ PASS | 188 messages sent, 214 acted on; every action traced to a logged message that listed its receiver: True |
| 6 | communication experiment complete: 40 runs, H1-H4 reported | ✅ PASS | 40 runs in comm-runs.csv; H1-H4 present; pre-registered and paired verdicts both shown (ADR 0011) |
| 7 | all features on: 10,000 ticks under 60 s | ✅ PASS | 23.0 s = 434 TPS (200 ants, 100x100, pheromone + signals) |
| 8 | viewer: overlay toggle and panel (automated part) | ✅ PASS | tests/test_viewer.py: `8 passed in 2.40s` · visual check by the owner: TEST_REPORT.md |
| 9 | ADR 0007-0011 recorded | ✅ PASS | present: ['0007', '0008', '0009', '0010', '0011'] |
