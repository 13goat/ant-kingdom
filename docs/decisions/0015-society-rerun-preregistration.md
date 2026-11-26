# 0015 — Pre-registration of the society re-run (R2)

- **Status:** decided — approved by the owner on 2026-11-25 and committed **before any run on seeds 1–10**.
- **Size:** big (experiment design). Approach approved by the owner on 2026-11-25 ("pilot, then pre-register again");
  mechanism change approved the same day (ADR 0013 rev 2).

## Why a re-run

The v1.2.0 experiment (PHASE2 §5.4, REPORT Part III) had two problems that make its predation verdicts hard to read:

1. **Lethality was never calibrated.** 160–196 of 200 ants died; "deaths by predation" hit a ceiling.
2. **The nest siege** (found by the pilot, ADR 0013 rev 2): a predator could pin the colony inside the nest for the rest
   of the run. In v1.2.0 seeds 1–2 without soldiers, foraging and predation stopped near tick 1,000 and nothing
   happened for ~9,000 ticks.

The v1.2.0 verdicts stand as recorded. R2 is a separate experiment, reported beside them.

## Pilot (exploratory; seeds 101–105 only)

Three rounds, all in `scripts/pilot_society.py` and `docs/Project/results/pilot*-summary.md`:
round 1 found the siege; round 2 (give-up on) was still at the ceiling (180–199 deaths); round 3 chose the setting below.
Seeds 1–10 were not run with the new mechanism before this pre-registration.

**Disclosed:** the pilot shows effect directions (e.g. queen on had fewer deaths). The hypotheses below are the
v1.2.0 hypotheses, unchanged in direction; only the predator settings and the outcome measures are new.

## Design

| | |
|---|---|
| Base | `configs/default.toml` (pheromone + signals on) |
| Seeds | 1–10 · 10,000 ticks · metrics sampled every 10 ticks |
| Predators (locked) | `first_spawn 500` · `spawn_interval 600` · `max_predators 1` · **`give_up_ticks 100`** · `chase_radius 4` · `predator_health 30` · `soldier_damage 5` · `alarm_cooldown 30` · `avoid_radius 8` |
| Roles, queen | as v1.2.0 §5.4 (`scout_perception_radius 8`, `scout_signal_radius 15`, `patrol_radius 8`, queen values unchanged) |
| E1 soldiers | `soldier_ratio` ∈ {0, 0.1, 0.2} · queen off · scouts 0 |
| E2 queen | queen ∈ {off, on} · scouts 0.05 · soldiers 0.1 |
| E3 scouts | **not re-run**: predators are off there, so R2 would reproduce v1.2.0 bit for bit. H9 stands. |

50 runs.

## Outcome measures

- **`predation_rate`** (primary for predation) = predation deaths ÷ ant-ticks × 100,000, where
  ant-ticks = Σ over metric samples of (living ants, queen included) × 10 ticks. A colony that lives longer or keeps
  more ants is exposed more; this rate removes that, so "survived longer" can no longer look like "was eaten more".
- **`ticks_to_half_food`** (primary for foraging) — first sampled tick with collected food ≥ half the map's food;
  unchanged from v1.2.0.
- Secondary, reported but not judged: total predation deaths, food collected, ticks survived, ants alive at the end,
  predators killed / left.

## Hypotheses

| ID | Comparison | Measure | Expected |
|---|---|---|---|
| **H5r** soldiers reduce predation | E1: 0.1 vs 0 | `predation_rate` | lower |
| **H6r** soldiers slow foraging | E1: 0.2 vs 0 | `ticks_to_half_food` | higher |
| **H7r** the queen reduces predation | E2: on vs off | `predation_rate` | lower |
| **H8r** the queen changes foraging speed | E2: on vs off | `ticks_to_half_food` | either |

## Decision rule (ADR 0011)

Paired t-test by seed, two-sided, α = 0.05, df = 9, **|t| > 2.262**.
Supported: significant in the expected direction (H8r: either). Contradicted: significant in the opposite direction.
Otherwise inconclusive (not "no effect"). Report mean ± sd, paired mean difference, t, and seeds in the expected direction.

**Missing values.** If a run never reaches half its food, that seed is dropped from the test and the count reported.
**And** a second verdict is reported with the missing value set to 10,000 (the run length), because in v1.2.0 the dropped
seeds were exactly the failures a treatment prevented (REPORT §16). Both verdicts are shown. If they disagree, say so.

## Procedure

1. Commit this ADR, PHASE2 §5.5 and `scripts/experiment_society_r2.py` **before** running it.
2. Run once. The script writes results only when every run has finished.
3. If a mechanism bug is found mid-run: stop before reading any result, fix, rerun once, disclose (as in ADR 0013 rev 1).
4. Report R2 beside v1.2.0 in REPORT (new part); do not delete or edit v1.2.0 results.
5. Phase 1 parity hashes (`tests/test_phase1_parity.py`) and the v1.2.1 hash are not touched.

## Outcome — R2 set aside unread (2026-11-25)

R2 ran once at `8e55497` (50 runs). While it ran, the independent review found the entrance massacre
(ADR 0013 rev 3), which made the pre-registered predation measure mostly a measure of a flaw in the flee
rule. Following step 3 above, the owner decided — **before anyone read any result** — to fix the mechanism and
pre-register again (R3, ADR 0016). The R2 output files were moved unread to `runs/society_r2_UNREAD/`
(gitignored) and are kept; their SHA-256 at the time of the decision:

| file | SHA-256 |
|---|---|
| runs.csv | `5ea4dbb87b8daf07b25d7c4af974ee9f4c7fdfc0651959d02aadfb67bdfac4c6` |
| summary.md | `952666d5e69cddb46c0db7b93f9117e4f1726ba3a5e582cdfe9f0c7ada1856ef` |
| stdout.txt | `19b6dc109b0ae55671fb380ec54a5b09f100cea77b2967d6028cc1d627aab46a` |

They may be read after R3's results are reported, as a disclosed side-by-side comparison — never to choose R3's design.

**Unsealed 2026-11-26**, after the R5 report was committed (`c5796ba`), as ADR 0018 step 5 required. All three
SHA-256 above matched before opening. Reported as a disclosed side note, not as evidence: REPORT section 30.
