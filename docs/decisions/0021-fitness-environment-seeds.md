# 0021 — Fitness, training environment, the three seed sets, and the compute budget

- **Status:** decided — fitness and environment chosen by the owner on 2026-11-26 (F1 + E1);
  episode length **T = 1,200 ticks** fixed by the M3.2 pilot (Revision 1 below).
  Population size, generations and seeds per evaluation belong to ADR 0022.
- **Size:** big (what the first ML experiment optimises).

## Options put to the owner

**Fitness**

| | Score | Trade-off |
|---|---|---|
| **F1 (chosen)** | food collected at the end of a short episode | simple, readable, measures foraging speed directly. Blind to how many ants die |
| F2 | food + weighted survivors | more balanced, but the weight is one more hand-set number the result would depend on |
| F3 | survivors only | trivially gamed: never leave the nest |

**Environment**

| | World | Trade-off |
|---|---|---|
| **E1 (chosen)** | no predators, no queen (`configs/default.toml`) | 5 genes, fast, clear signal. Almost nobody dies, so F1 ≈ F2 here |
| E2 | predators + queen (`configs/society.toml`, the R5 model) | ~15 genes, more interesting, slower and noisier |

The owner chose **F1 + E1** for v1.4.0. E2 is a candidate second experiment once the tooling has proved itself.

## Decision

- **Fitness of a genome** = mean, over the training seeds, of `food_collected` at the end of an episode of fixed
  length `T` ticks. Higher is better. A colony that ends early (all ants dead) keeps what it had collected.
- **Reported beside it, never used for selection:** ants alive at the end, `ticks_to_half_food`.
  Reading these on the winner is part of the "look before you believe the score" check (PHASE3 §6.4).
- **Base config:** `configs/default.toml` with only the seed, `engine.max_ticks` and the genome's fields replaced.
- **Genome:** `E1_GENES`, 5 genes (ADR 0020).
- **Seeds — three disjoint sets, none overlapping 1–10 (experiments) or 101–131 (pilots, audits, probes):**

  | Set | Seeds | Used for | Touched |
  |---|---|---|---|
  | train | 201+ | scoring genomes inside the evolution loop | every generation |
  | validation | 301+ | watching for overfitting while developing; picking between runs | during development |
  | test | 401+ | the pre-registered experiment (H10–H12) | **once**, after ADR 0023 |

  The evaluator will refuse a test seed unless explicitly unlocked, as the audit tool refuses seeds 1–10.
- **Baselines:** the hand-set genome (v1.3.0), and random search with the same number of simulation runs.
- **Decision rule for the experiment:** unchanged — paired t-test by seed, two-sided, α = 0.05 (ADR 0011).

## Constraints on the episode length `T` (for the M3.2 pilot)

1. **No ceiling.** The world holds 2,000 food, and the hand-set colony collected all of it within 2,000 ticks on the
   one seed probed. Past the ceiling every decent genome scores 2,000 and selection sees nothing.
   `T` must be short enough that the hand-set genome is well below 2,000 on the training seeds.
2. **Longer than one energy lifetime.** An ant that never rests walks ~667 steps, then starves for 100 ticks
   (ADR 0020, probe). With `T` below ~770, "never go home to rest" is free and would be the optimum: a hole in the
   score, not a skill. `T` must leave room for that strategy to pay its price.
3. If 1 and 2 cannot both hold, that is reported to the owner as a decision (it would mean changing the measure or
   the world's food supply); it is not to be patched silently.

The pilot runs on seeds from the train range only and also reports the noise: the spread of one genome's score
across seeds, which sets how many seeds a fitness evaluation needs.

## Compute budget (target, to be confirmed by the pilot)

One evolution run should finish in about 30 minutes on 10 workers. Population size, generations and seeds per
evaluation are chosen to fit, and recorded here and in ADR 0022.

## Known weakness, accepted

F1 does not see deaths. In E1 almost nobody dies unless a genome makes them starve, and constraint 2 is there so
that starving costs food inside the episode. If the winning genome still turns out to burn ants, that is a finding
to report, and the argument for F2 in the next experiment.

## Revision 1 — the pilot: T = 1,200 ticks (M3.2, 2026-11-26)

`scripts/pilot_evolution.py`: the hand-set genome, the never-rest genome and 40 random genomes on training seeds
201–210, 3,000 ticks, food recorded every 100 ticks (420 runs; nothing selected). Full table:
`docs/Project/results/pilot-evolution-summary.md`.

| T | hand-set food (mean ± sd) | hand-set runs at the ceiling | never-rest minus hand-set |
|---:|---:|---:|---:|
| 800 | 1,179 ± 95 | 0% | +44 |
| 900 | 1,297 ± 131 | 0% | −74 |
| **1,200** | **1,493 ± 146** | **0%** | **−270** |
| 1,500 | 1,738 ± 125 | 0% | −515 |
| 1,600 | 1,803 ± 125 | 10% | −580 |
| 2,400 | 2,000 ± 0 | 100% | −777 |

- **The two constraints do not conflict.** Never resting stops paying from T = 900 (every never-rest colony is dead
  by tick 800, having collected 1,223); the hand-set genome first touches the ceiling at T = 1,600.
  The usable window is 900–1,500.
- **T = 1,200**, the middle of the window: never resting costs 270 food (18%), and the hand-set colony has collected
  75% of the supply (highest single map: 1,697), which leaves room for a genome that forages faster.
- **Noise.** At T = 1,200 random genomes differ far more from each other (sd of their means 424) than maps differ
  (sd across maps ~94), and scores on seeds 201–205 rank them the same as on 206–210 (Spearman 0.99).
  Coarse ranking is easy. The hard part is near the top: the per-map difference from the hand-set genome has
  sd 40–110, so a gain of ~50 food needs about 10 seeds to stand out.
- **The hand-set genome beat all 40 random genomes at every T from 300 up.** The best random one (−74 at T = 1,200)
  is close to the hand-set values. So the baseline is strong, and "evolution does not beat hand-set" is a live
  possible result for H10. No random genome lost a single ant.
- **Cost.** 16.9 s per 3,000-tick run with 10 workers busy, so ~6.8 s per 1,200-tick episode: a 30-minute run on
  10 workers buys ~2,600 episodes (e.g. 260 genome evaluations on 10 seeds). ADR 0022 decides how to spend it,
  or whether to ask for a longer run.
- **Still open to gaming, and how it will be seen:** a genome that would starve *after* tick 1,200 is not punished.
  `alive` is reported for every episode, and the winner will also be run for the full 10,000 ticks before its score
  is believed (M3.4).
