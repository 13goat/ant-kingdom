# v1.3.0 acceptance (calibrated predators, society re-run R5)

antkingdom 1.3.0 · commit a8343f1 · 2026-11-26 10:46 · **9/9 passed**

| # | criterion | result | evidence |
|---|---|---|---|
| 1 | pytest passes (incl. pinned Phase 1, v1.1.0, v1.2.1 and R2 hashes) and ruff is clean | ✅ PASS | pytest: `292 passed in 44.05s` · ruff: `All checks passed!` |
| 2 | published runs reproduce bit for bit (v1.2.0, R2: new switches off; R5: on) | ✅ PASS | v1.2.0 E2_queen_on seed 4: same hash; R2 E1_soldier0.1 seed 6: same hash; R5 E1_soldier0.2 seed 3: same hash; R5 E2_queen_on seed 7: same hash |
| 3 | configs/society.toml predator settings equal the pre-registered R5 settings (ADR 0018) | ✅ PASS | all 15 danger fields equal |
| 4 | everything on: same seed, identical hash every tick (2,000 ticks) | ✅ PASS | final hash `fc71e1f2b1d1f963` |
| 5 | everything on: save/load equals a straight run (cut while a predator is eating) | ✅ PASS | cut at tick 817 with 1 predator(s) eating, compared 1,000 ticks later; resumed `fd8db0efed99ca6a` vs straight `fd8db0efed99ca6a` |
| 6 | the audit tool refuses the experiment's seeds 1-10 | ✅ PASS | exit 1: `seeds 1-10 belong to the experiment: audit on 101+ only` |
| 7 | R5 complete: 50 runs, H5-R5..H8-R5 judged, pre-registration commit 8a40dfb cited | ✅ PASS | 50 runs; hypotheses present: True |
| 8 | everything on: 10,000 ticks under 60 s | ✅ PASS | 34.0 s for 10,000 ticks (294 TPS) |
| 9 | ADR 0015-0018 recorded; R2-R4 unsealed and reported after R5 (REPORT Part IV, section 30) | ✅ PASS | ADRs present: ['0015', '0016', '0017', '0018']; unsealing recorded: True |
