# 0023 — Pre-registration of the evolution experiment (v1.4.0)

- **Status:** decided — design D1 chosen by the owner on 2026-11-26; committed **before any search with seeds 11–15
  and before any run on a test seed (401+)**.
- **Size:** big (experiment design). The owner chose D1 (five independent searches per method, the settings of the
  development run unchanged) over D2 (also 20 training maps) and D3 (test the single development search).
  The decision rule and the number of test maps below are my choices inside D1, revised after the gate review.

## Question

Given the same world, does a hand-written evolution strategy find colony behaviour settings that collect more food
than (a) the settings I chose by hand and (b) blind random search with the same budget — on maps none of them saw?

## What is already known, and what is not

- Pilot (ADR 0021 rev 1, training seeds): the hand-set genome beat 40 of 40 random genomes.
- One development search (ADR 0022, search seed 1; training and validation seeds only): evolution led the hand-set
  genome by +113 food on the training maps and by +26 on validation maps (t = +0.65); random search +19.
  So the plausible outcome is "inconclusive" for H10 and H11. This experiment is run to find out, not to confirm.
- Audit of the mechanism (2026-11-26, validation seeds 301–310, 10,000 ticks): the development run's evolved and
  random-search genomes, selected on 1,200-tick episodes, both collected all 2,000 food with 200 of 200 workers
  alive on every map, reaching half the food at ticks 765 and 778 against 762 for the hand-set genome.
  No sign of a genome that scores at 1,200 ticks by starving later.
- **No test seed (401+) has ever been run**, with any genome. Search seeds 11–15 have never been used.
  The development search (seed 1) is not part of this experiment.

## Design (locked; `scripts/experiment_evolution.py` holds the same constants)

| | |
|---|---|
| World | `configs/default.toml` (no predators, no queen); only seed and genome fields change |
| Genome | `E1_GENES`, 5 genes, ranges of ADR 0020 |
| Fitness | mean `food_collected` at the end of a 1,200-tick episode (ADR 0021) |
| Algorithm | ADR 0022 unchanged: population 20, parents 5, 12 generations, σ 0.15 × 0.9, start from random genomes |
| Training maps | seeds 201–210, the same for every genome and every search |
| Searches | **5 evolution + 5 random search**, search seeds 11, 12, 13, 14, 15. Random search `i` starts from the same 20 genomes as evolution search `i` and spends exactly the number of runs it spent |
| A search's result | its best genome on the training maps after the last step ("final genome"). No picking by validation |
| Test maps | seeds **401–430** (30 maps), each run once per genome: 5 + 5 final genomes and the hand-set genome |
| Validation maps | 301–310: reported; used only to choose the genome for the long look below |

## Hypotheses and decision rule

Two things vary: which **search** produced a genome (5 search seeds) and which **maps** it is scored on
(10 training, 30 test). A claim about the method has to hold across both, so H10 and H11 each need two tests to
agree. Definitions, per genome: "test score" = mean food over the 30 test maps; per map: "lead" = the mean food of
the five evolved genomes on that map minus the hand-set genome's food on that map.

| ID | Hypothesis | Test by search (n = 5 pairs, df 4, \|t\| > 2.776) | Test by map | Expected |
|---|---|---|---|---|
| H10 | Evolved genomes beat the hand-set genome on test maps | test score of evolved `i` vs the hand-set test score | paired, n = 30 test maps: mean of the five evolved genomes on the map vs the hand-set genome on the map | higher |
| H11 | Evolution beats random search at equal budget on test maps | test score of evolved `i` vs random-search `i` | paired, n = 30 test maps: mean of the five evolved vs mean of the five random-search genomes | higher |
| H12 | Overfitting: evolved genomes lead the hand-set genome by more on training maps than on test maps | — | **Welch two-sample t-test** of the per-map lead: 10 training maps vs 30 test maps | higher |

Rules, all two-sided at α = 0.05 (`antkingdom.stats.paired`, `antkingdom.stats.welch`; critical values from the
project's t table, which rounds df down, i.e. stricter):

- **H10, H11:** *supported* only if **both** tests are significant in the expected direction; *contradicted* only if
  both are significant the other way; otherwise *inconclusive*.
- **H12:** *supported* / *contradicted* / *inconclusive* by the Welch test alone.
- *Inconclusive* is not "no effect".

Why this shape (revision after the gate review, below): with pairs = searches only, all five pairs share the same
training maps, the same test maps and one hand-set score, so any luck of the map draw is common to all five and a
t-test reads it as an effect. The reviewer measured this on a null (unselected genomes, random map sets): the
by-search H10 and H12 statistics came out "significant" in ~29% of draws instead of 5%. The by-map tests carry the
map-sampling noise; H12 compares two independent sets of maps, hence a two-sample test.

**What the verdicts can and cannot claim.** They are conditional on one training set (seeds 201–210) and on these
five searches: "evolution, trained on these ten maps, …". With five similar final genomes the by-search test is
*not* weak: a small but consistent lead is significant there, which is one more reason the by-map test must agree.

## Secondary measures (declared now; described, no verdicts)

1. Random search against the hand-set genome by map (n = 30), and random search's own training-vs-test lead
   (Welch), for comparison with H10 and H12.
2. Per-search leads on training, validation and test maps; workers alive at the end of test episodes
   (mean and minimum per genome; every episode in `runs.csv`).
3. Which genes the five searches agree on (spread of each gene across the final genomes).
4. **The long look:** the evolved genome with the best validation score (ties: lowest search seed) and the hand-set
   genome, 10,000 ticks on test seeds 401–410: food, workers alive, tick of half the food, colonies ended early.
   A genome that wins at 1,200 ticks and loses ants later is reported as a hole in the fitness measure (ADR 0021).
   This is one genome on ten maps: a look, not a test.

## Rules of the run

1. The test stage runs **once**. A marker file is written before the first test seed is unlocked, and the script
   refuses to start the stage if the marker or `runs.csv` exists. Results are written only when every run has
   finished. A test stage that crashes is a deviation to record, not to retry silently.
2. The search stage touches training seeds only; `Evaluator` refuses test seeds unless unlocked, and only the test
   stage unlocks them. A stopped search stage resumes from saved searches (searches are deterministic); a saved
   search carries a stamp of every setting it depends on and is refused if the stamp differs, and each final
   genome's training score is recomputed and must equal the saved one. A resumed run must be at the same
   commit as the searches it reuses.
   The script refuses to start with uncommitted changes, so results cite the exact code.
3. Nothing in ADR 0020–0022 or in `src/antkingdom/` changes between this commit and the end of the run.
4. An independent review of this record and the script precedes the run; a second one follows the run and precedes
   reading the verdicts into the report.
5. Whatever the verdicts are, they are reported as they come out, including "evolution did not beat my hand-set
   values".

## Cost

10 searches × 2,600 runs ≈ 4.6 hours on 10 workers; the test stage ≈ 10 minutes
(11 genomes × 50 short episodes, plus 20 long ones).

## Gate review before the run (independent reviewer, 2026-11-26)

First verdict: **FAIL (design, not code)**.

- **FAIL — H10 and H12 ignored map-sampling noise** (pairs were searches only; H10's control was a constant).
  Null simulations by the reviewer: ~29% false positives at a nominal 5%. → Decision rule rewritten above:
  H10/H11 need the by-search and the by-map test to agree; H12 is a Welch test across maps. `stats.welch` added
  with tests.
- Notes, all fixed: gene spread across final genomes was not computed; workers alive only as a minimum;
  run-once guard was written only at the end (now a marker before unlocking); saved searches were loaded unverified
  (now stamped and re-scored); non-atomic writes; `--from-csv` cited the commit of the re-analysis (now the commit of
  the test stage); the script did not notice a dirty tree.
- PASS as written: no path from test seeds to selection, to final genomes or to the choice for the long look;
  equal budget and identical starting genomes; cache keyed by (genome, seed); parallel = serial; resume gives
  byte-identical output; t-table and sign conventions.

No search with seeds 11–15 and no test seed had been run when the rule was changed.

### Re-gate (same reviewer, after the fixes): PASS WITH NOTES

Null simulation, 4,000 map draws, unselected genomes (nominal rate 5%):

| Statistic | "Significant" under the null |
|---|---|
| H10 by search alone (old rule) | 29.3–30.6% |
| H10 by map alone | 3.5–4.0% |
| **H10 conjunction (new rule)** | **2.9–3.4%** |
| H12 paired by search (old rule) | 28.6–30.7% |
| **H12 Welch, two-sided (new rule)** | **5.0–5.9%** |

- The Welch test is valid under selection: the two sets of maps are independent draws and the hand-set genome was
  tuned on neither; the upward bias of the training lead is the effect H12 measures.
- **To be stated in the report:** any best-of-N pick has some positive train-minus-test gap, so "H12 supported" means
  the gap is detectable, not that it is large; random search's own gap (secondary 1) is the comparison.
  With 10 training maps the power of H12 is modest.
- Notes fixed before the run: a resumed run refuses searches saved at another commit or whose final genome does not
  match their last step; `runs.csv` is written atomically.

## Outcome (2026-11-27)

Run once, 19:13–00:07 (the PC slept about 50 minutes, 19:57–20:47; the process was suspended, not restarted). Post-run independent
review: PASS WITH NOTES — every number recomputed from `runs.csv`, 7 runs and one generation reproduced exactly.

| Hypothesis | By search | By map | Verdict |
|---|---|---|---|
| H10 | +87.9, t = 9.60 | +87.9, t = 5.58 | **supported** |
| H11 | +56.9, t = 2.83 (critical 2.776) | +56.9, t = 3.93 | **supported** |
| H12 | — | Welch t = 1.57 | **inconclusive** |

Notes the report carries: H11's by-search margin is narrow; the long-look genome was chosen by 0.1 food;
H12 inconclusive is not "no overfitting". Full account: REPORT Part V (§32–40); data in `docs/Project/results/evolution-*`.
