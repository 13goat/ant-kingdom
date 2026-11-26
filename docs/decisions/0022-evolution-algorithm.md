# 0022 — The evolution algorithm, its control, and how the budget is spent

- **Status:** decided (M3.3, 2026-11-26).
- **Size:** medium (Claude) — inside the scope the owner approved (ADR 0019: "selection + mutation", written by hand,
  no ML library; ADR 0021: 30 minutes per search on 10 workers).

## Decision

### Algorithm: a (μ + λ) evolution strategy — `src/antkingdom/evolution/evolve.py`

```
generation 0   draw 20 random genomes, score them on the training seeds
repeat 12×     keep the best 5 of everything alive                          (selection)
               make 20 children: copy a random survivor, add Gaussian noise
               to every gene in unit scale, clamp into the range            (mutation)
               score the children; survivors and children compete
```

| Setting | Value | Why |
|---|---|---|
| population (λ) | 20 | 20 children + 5 survivors is enough to see a trend, small enough for 13 generations |
| parents (μ) | 5 | keeps a quarter: strong selection, but not a single lineage |
| generations | 12 (+ generation 0) | what the budget allows |
| mutation step σ | 0.15 of each gene's range, × 0.9 per generation (0.047 by the last) | wide steps first, fine steps later |
| training seeds per score | 10 (201–210), **the same ten for every genome** | the pilot: a ~50-food gain near the hand-set genome needs about 10 maps |
| episode | 1,200 ticks | ADR 0021 rev 1 |

All of these live in `EvolutionSettings`; nothing about the search is hardcoded in the loop.

- **"+" (survivors compete with their children)** means the best training score can never go down, and a survivor's
  score comes from the cache, so it costs nothing to keep.
- **The same ten maps for every genome** makes scores exactly comparable (and cacheable). The price is that the
  search can fit those ten maps in particular. That is overfitting, and it is measured rather than avoided:
  every generation's best genome is also scored on validation seeds 301–310, which are never used for selection.
- **Mutation only, no crossover.** With 5 genes there is little for crossover to recombine, and the owner's brief
  was the smallest algorithm that can be read in one sitting.
- **Ties** go to the genome created first; with the search's own `RandomSource`, a seed fixes every generation.

### Budget: counted in simulation runs

13 generations × 20 genomes × 10 seeds = **2,600 runs** (about 30 minutes on 10 workers). A child identical to a
genome already scored costs nothing, so the true spend can be slightly lower; `Evaluator.runs` is the count used.

### The control: random search with the same number of runs

`random_search` draws genomes blindly until it has spent exactly what evolution spent, keeping the best.
It uses the same random stream seed, so **both searches start from the same 20 random genomes** and differ only in
what they do next.

### The search starts from random genomes only — the hand-set genome is not in generation 0

PHASE3 §3 sketched "N random genomes (+ the hand-set one)". Changed, for two reasons:

1. With the hand-set genome inside, "evolved ≥ hand-set on the training maps" is true by construction, and
   "evolution beats random search" is decided by a gift rather than by the algorithm.
2. The pilot showed the hand-set genome beats 40 of 40 random genomes. Whether a blind search can *find* that
   region is the more honest test of "did it learn anything".

The hand-set genome is scored beside the searches as a reference line, never fed in. (Starting from it — "can
evolution improve on my values?" — is a different question, noted for later.)

## Checked by tests

Same seed → identical generations; best score monotone; children of a tiny σ sit next to a survivor; every genome
inside its ranges; random search spends exactly the budget; a search given a test seed is refused before any run.

## Not decided here

How many independent searches the pre-registered experiment needs, and the hypotheses' exact comparisons, belong
to ADR 0023 (M3.4). One search gives one genome; a claim about "evolution" in general needs several.

## The first development run (search seed 1, 2026-11-26)

`uv run python scripts/evolve.py --seed 1` — 55 minutes; 2,600 runs for each search. Files:
`docs/Project/results/evolution-dev-seed1-*` (summary, per-step CSV, every genome scored, chart).
This is a development run on training and validation seeds. It decides nothing about H10–H12.

| genome | return_energy_ratio | explore_persistence | follow_threshold | cooldown | scout_ratio | train (201–210) | validation (301–310) | validation vs hand-set, paired |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| hand-set | 0.30 | 0.85 | 0.05 | 20 | 0.0 | 1,493 | 1,433 | — |
| evolution | 0.468 | 1.0 | 0.048 | 170 | 0.0 | 1,606 | 1,459 | +26 (t = +0.65, 6/10 higher) |
| random search | 0.210 | 0.992 | 0.151 | 174 | 0.049 | 1,544 | 1,452 | +19 (t = +0.72, 5/10 higher) |

What it shows:

- **The loop learns on the training maps.** Best score 1,507 → 1,606 over 12 generations; the mean of a generation
  784 → 1,544 (random search's batches stay near 900). M3.3's acceptance line is met.
- **Most of that gain did not carry over.** On the training maps evolution is +113 above the hand-set genome; on
  validation maps +26, not distinguishable from zero. That gap is overfitting to ten maps, visible exactly where
  it was designed to be visible. Random search ends in the same place on validation (+19).
- **On unseen maps, in this one run, all three are level.** The hand-set genome was already good (as the pilot
  suggested). Nothing here supports "evolution beats hand-set" yet.
- **What the search moved:** `scout_ratio` → 0 (scouts cost more than they find, in this world);
  `explore_persistence` → 1.0, the edge of its range (keep walking straight until blocked);
  `cooldown` 20 → ~170. `return_energy_ratio` and `follow_threshold` wandered: the score is flat there.
  Both searches agree on high persistence and long cooldown, which is worth a look in M3.4.
- No genome lost an ant.

Consequences for M3.4 (to be decided in ADR 0023, with the owner where it is a big decision):

- More training maps per score would reduce overfitting but cost proportionally more runs.
- One search per method cannot separate "evolution" from "this seed's luck"; the experiment needs several
  independent searches.
