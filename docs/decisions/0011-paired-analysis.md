# 0011 — Judge hypotheses with a paired t-test (a change made after seeing data)

- **Status:** decided (M2.4), after the independent review of v1.1.0
- **Size:** big in principle — it changes a pre-registered success criterion. Claude decided under the
  owner's delegation for this release; recorded here so the owner can overrule it.

## What was pre-registered

PHASE2.md §4.4, written before any data: H1 holds when the mean `ticks_to_half_food` of pheromone or
signal is below "none" **and the ±1 sd ranges do not overlap**.

## What happened

- The first analysis script did not implement that rule. It declared H1 supported if *any* condition
  (including "both") was faster on *every* paired map. The independent reviewer caught the mismatch.
- Applying the pre-registered rule to the data: **H1 is not supported** for any condition at any
  radius — every range overlaps (e.g. pheromone r2: 784 ± 174 vs none 1,090 ± 289).
- Yet pheromone was faster on 5 of 5 maps at both radii, by 306 and 164 ticks.

## Why the pre-registered rule was the wrong instrument

The ±sd of each condition measures how much *maps differ from each other*. Phase 1 already showed
that spread is large. The question is whether pheromone helps *on a given map*, so the right
comparison pairs each map with itself. The pre-registered rule asks the wrong question and is
almost guaranteed to say "no" whenever maps vary more than the effect — regardless of the effect.

## Decision

1. The primary test is a **paired t-test** on per-map differences (condition − none), two-sided,
   α = 0.05, critical t from Student's table (df = maps − 1; 2.776 for 5 maps).
2. **Both** verdicts are printed in `summary.md` and reported side by side in REPORT.md:
   "pre-registered: not supported · paired t-test: supported (t = −5.07)".
3. H2 compares the **same** condition across radii and requires a positive gain at radius 2
   (the first script compared the best condition at each radius, and could call two losses a win).
4. H3 and H4 use the same paired test.
5. Every comparison reports how many maps were dropped for missing values (none were).

## Consequences

- Conclusions are stated with the test that produced them; neither verdict is hidden.
- For Phase 2 v1.2.0 and later, the paired test is pre-registered **before** the experiment runs.
- Five maps give little power: t-critical is 2.776. Several effects (H3 at radius 5; the
  signal-vs-pheromone gap at radius 5) are "not significant" rather than "absent". Future
  experiments should use more seeds where a null result would matter.
