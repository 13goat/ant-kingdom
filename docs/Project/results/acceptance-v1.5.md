# v1.5.0 acceptance (a learned worker brain, Phase 4)

antkingdom 1.5.0 · commit 7ccef89 · 2026-11-28 19:45 · **10/10 passed**

| # | criterion | result | evidence |
|---|---|---|---|
| 1 | pytest passes (incl. every pinned hash since v1.0.0) and ruff is clean | ✅ PASS | pytest: `438 passed in 230.16s (0:03:50)` · ruff: `All checks passed!` |
| 2 | the rules routed through the 9 options reproduce the evolved rules (1,200 ticks) | ✅ PASS | hash 1e5fde463174536b = 1e5fde463174536b · food 1375 |
| 3 | a published brain runs with PyTorch blocked (the viewer and deploy need no torch) | ✅ PASS | exit 0 · `c0bd240ca8bd8357 185` |
| 4 | published test episodes re-run bit for bit (evolved, hand-set, an RL brain, imitation) | ✅ PASS | evolved@437: = (1570) · hand@445: = (1373) · rl_3@452: = (1565) · imitation@440: = (1555) |
| 5 | the 5 published brains and the imitation brain match their recorded digests | ✅ PASS | selected brains 5/5 · imitation True |
| 6 | re-analysing runs.csv reproduces the published summary and verdicts | ✅ PASS | **no detectable difference** / **supported** / **inconclusive** · equivalent |
| 7 | ADR 0028 committed before the test stage, which ran at that commit | ✅ PASS | prereg cba0426 at 2026-11-28 16:14:01 · test stage 2026-11-28 19:03:00 at cba0426 |
| 8 | test maps 431-500 are refused unless the experiment unlocks them (even with checks off) | ✅ PASS | Pool(check=False).episodes(map 433) -> PermissionError |
| 9 | `antkingdom headless --brain` runs a published brain and records it | ✅ PASS | exit 0 · brain docs\Project\results\rl-experiment\brain-seed2-u040.npz · seed 1000042 |
| 10 | ADR 0024-0028 recorded; REPORT Part VI and lesson 07 written | ✅ PASS | ADRs present: ['0024', '0025', '0026', '0027', '0028'] · Part VI: True · lesson 07: True |
