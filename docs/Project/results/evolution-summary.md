# The evolution experiment (pre-registered, ADR 0023)

antkingdom 1.3.0 · test stage run at commit 4957252 · base `configs/default.toml` · episode 1,200 ticks · search seeds [11, 12, 13, 14, 15] · training seeds 201-210 · validation 301-310 · test 401-430 · population 20, parents 5, generations 12, sigma 0.15 x0.9

Fitness = mean food collected at the end of an episode (world supply 2,000). All tests two-sided, alpha 0.05. *supported* = significant in the expected direction; *contradicted* = significant the other way; *inconclusive* = anything else (not the same as 'no effect'). H10 and H11 need BOTH of their tests to agree. Every verdict is conditional on the one training set (seeds 201-210).

## Genomes

| genome | return_energy_ratio | explore_persistence | follow_threshold | cooldown | scout_ratio | runs spent | train | validation | test (mean ± sd) | workers alive, test (mean / min) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| hand | 0.3 | 0.85 | 0.05 | 20 | 0.0 | — | 1,493 | 1,433 | 1,414 ± 213 | 200.0 / 200 |
| evolution_11 | 0.189888 | 1.0 | 0.043243 | 35 | 0.0 | 2,600 | 1,638 | 1,523 | 1,521 ± 194 | 200.0 / 200 |
| evolution_12 | 0.209598 | 0.947042 | 0.097906 | 183 | 0.0 | 2,600 | 1,615 | 1,505 | 1,487 ± 197 | 200.0 / 200 |
| evolution_13 | 0.165095 | 1.0 | 0.037452 | 200 | 0.0 | 2,600 | 1,621 | 1,481 | 1,495 ± 177 | 200.0 / 200 |
| evolution_14 | 0.142072 | 1.0 | 0.048246 | 16 | 0.0 | 2,600 | 1,631 | 1,523 | 1,525 ± 186 | 200.0 / 200 |
| evolution_15 | 0.395069 | 1.0 | 0.020838 | 68 | 0.0 | 2,600 | 1,606 | 1,456 | 1,479 ± 195 | 200.0 / 200 |
| random_11 | 0.159715 | 0.937457 | 0.029232 | 66 | 0.16832 | 2,600 | 1,471 | 1,392 | 1,403 ± 182 | 200.0 / 200 |
| random_12 | 0.035186 | 0.933731 | 0.001869 | 39 | 0.055959 | 2,600 | 1,509 | 1,460 | 1,473 ± 183 | 200.0 / 200 |
| random_13 | 0.130411 | 0.983129 | 0.268119 | 183 | 0.110676 | 2,600 | 1,510 | 1,428 | 1,431 ± 184 | 200.0 / 200 |
| random_14 | 0.062949 | 0.823067 | 0.032866 | 56 | 0.010047 | 2,600 | 1,536 | 1,476 | 1,449 ± 220 | 200.0 / 200 |
| random_15 | 0.185071 | 0.943065 | 0.0153 | 121 | 0.082688 | 2,600 | 1,533 | 1,460 | 1,467 ± 175 | 200.0 / 200 |

Spread of each gene across a method's final genomes (min to max):

| method | return_energy_ratio | explore_persistence | follow_threshold | cooldown | scout_ratio |
|---|---:|---:|---:|---:|---:|
| evolution | 0.142072 to 0.395069 | 0.947042 to 1 | 0.020838 to 0.097906 | 16 to 200 | 0 to 0 |
| random | 0.035186 to 0.185071 | 0.823067 to 0.983129 | 0.001869 to 0.268119 | 39 to 183 | 0.010047 to 0.16832 |

## Pre-registered hypotheses

`*` = significant at 5%. By search: pairs are the search seeds. By map: pairs are the test maps, each value the mean of a method's genomes on that map.

| hypothesis | by search | by map | verdict |
|---|---|---|---|
| H10 evolved genomes beat the hand-set genome on test maps | +87.9 (t = +9.60, df 4, 5/5 higher) * | +87.9 (t = +5.58, df 29, 26/30 higher) * | **supported** |
| H11 evolution beats random search at equal budget on test maps | +56.9 (t = +2.83, df 4, 5/5 higher) * | +56.9 (t = +3.93, df 29, 22/30 higher) * | **supported** |

| hypothesis | lead on training maps | lead on test maps | difference (Welch) | verdict |
|---|---:|---:|---|---|
| H12 overfitting: evolved genomes lead the hand-set genome by more on training maps than on test maps | +129.6 (n = 10 maps) | +87.9 (n = 30 maps) | +41.6 (t = +1.57, df 19.7) | **inconclusive** |

## Secondary (declared in advance, no verdicts)

- Random search vs hand-set by map: +31.0 (t = +3.16, df 29, 21/30 higher) *.
- Random search's own train-minus-test lead: +19.2 on training maps, +31.0 on test maps (Welch t = -0.55).
- Leads over the hand-set genome, per search: train +145, +123, +128, +138, +114 · validation +90, +72, +48, +90, +23 · test +108, +73, +82, +111, +66. Random search, test: -11, +60, +18, +35, +54.

## The 10,000-tick look (test seeds 401-410)

Does a genome selected on 1,200 ticks still behave over a full run? The evolved genome is the one with the best validation score.

| genome | food collected | workers alive | min alive | ticks to half the food | colonies ended early |
|---|---:|---:|---:|---:|---:|
| hand | 2,000 | 200 | 200 | 773 (10/10 reached) | 0 |
| evolution_14 | 2,000 | 200 | 200 | 748 (10/10 reached) | 0 |
