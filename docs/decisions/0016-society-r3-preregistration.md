# 0016 — Pre-registration of the society re-run R3

- **Status:** decided — approved by the owner on 2026-11-25 and committed **before any run on seeds 1–10**.
- **Size:** big (experiment design). Mechanism changes approved by the owner on 2026-11-25 (ADR 0013 rev 2–4).

## Why R3

| Attempt | What went wrong | Record |
|---|---|---|
| v1.2.0 | predators uncalibrated (ceiling); nest siege | REPORT Part III; ADR 0013 rev 2 |
| R2 | entrance massacre: fleeing ants ran into a predator at the door | ADR 0015 (set aside **unread**); ADR 0013 rev 3 |
| pilot 4 | with fleeing fixed, equal-speed predators could not catch alert workers | ADR 0013 rev 4 |
| pilot 5 | faster predators with satiety always filled up: deaths fixed by the schedule | `results/pilot5-summary.md` |

R3 keeps R2's design (conditions, measures, hypotheses, decision rule). Only the predator model and its
settings change. The v1.2.0 verdicts stand as recorded. R2's unread files stay sealed until R3 is reported.

## Pilot (exploratory; seeds 101–105 only)

Rounds 4–6 in `scripts/pilot_society.py` and `docs/Project/results/pilot{4,5,6}-summary.md`. Round 6 chose
`sp16g50`. There, a colony without soldiers loses 87 ± 8 of 200 ants, which is neither floor nor ceiling.
Predators fill up on 8–21% of visits and give up on the rest, so the colony's behaviour decides how many
die. All 125 colonies were alive at 10,000 ticks. Seeds 1–10 have not been run with rev 3 or rev 4.

**Disclosed:** the pilot shows effect directions. For example, at sp16g50 the queen on had 69 deaths against
85 with her off, and soldiers 0.1 had 91 against 87 without. The hypotheses are v1.2.0's, unchanged in
direction. Pilot effects are small next to seed-to-seed spread, so no verdict is implied.

## Design

| | |
|---|---|
| Base | `configs/default.toml` (pheromone + signals on) |
| Seeds | 1–10 · 10,000 ticks · metrics sampled every 10 ticks |
| Predators (locked) | `first_spawn 500` · `spawn_interval 300` · `max_predators 2` · `give_up_ticks 50` · **`flee_avoid true`** · **`sprint_interval 16`** (speed 1.0625) · **`satiety_kills 10`** · `chase_radius 6` · `predator_health 30` · `soldier_damage 5` · `alarm_cooldown 30` · `avoid_radius 8` |
| Roles, queen | as v1.2.0 §5.4 |
| E1 soldiers | `soldier_ratio` ∈ {0, 0.1, 0.2} · queen off · scouts 0 |
| E2 queen | queen ∈ {off, on} · scouts 0.05 · soldiers 0.1 |
| E3 scouts | not re-run (predators off: identical to v1.2.0). H9 stands. |

50 runs · `scripts/experiment_society_r3.py`.

## Outcome measures (as R2)

- **`predation_rate`** (primary for predation) = predation deaths ÷ ant-ticks × 100,000. Ant-ticks is the sum,
  over metric samples taken before the run ended, of living ants (queen included) × 10 ticks. That is a left
  Riemann sum, within ~0.1% of the exact per-tick sum (independent review F5).
- **`ticks_to_half_food`** (primary for foraging): first sampled tick with collected food ≥ half the map's food.
- Secondary, reported but not judged: total predation deaths, food collected, ticks survived, ants alive at the end,
  and predators killed / left / left full.

## Hypotheses

| ID | Comparison | Measure | Expected |
|---|---|---|---|
| **H5-R3** soldiers reduce predation | E1: 0.1 vs 0 | `predation_rate` | lower |
| **H6-R3** soldiers slow foraging | E1: 0.2 vs 0 | `ticks_to_half_food` | higher |
| **H7-R3** the queen reduces predation | E2: on vs off | `predation_rate` | lower |
| **H8-R3** the queen changes foraging speed | E2: on vs off | `ticks_to_half_food` | either |

## Decision rule (ADR 0011)

Paired t-test by seed, two-sided, α = 0.05, df = pairs − 1, which is 9 (|t| > 2.262) when no seed is dropped.
Supported: significant in the expected direction (for H8-R3, either direction). Contradicted: significant in the
opposite direction. Otherwise inconclusive, which is not the same as "no effect".

**Missing values.** Verdict A drops the seed and reports the count. Verdict B sets the missing value to the
run length (10,000). Both are shown, and any disagreement between them is stated.

## Procedure

1. Commit this ADR, PHASE2 §5.6 and the script **before** running it.
2. Run once, then have an independent review of the run and the analysis **before** the results are read.
   R2 showed why that order matters.
3. If a mechanism bug is found: stop, decide on a fix before reading any result, rerun once, and disclose.
4. Report R3 beside v1.2.0. After that, unseal R2 and report it as a disclosed side note.
5. Never touch the pinned hashes: Phase 1 parity, v1.2.1, and R2 with `flee_avoid` off.

## Outcome — R3 sealed unread (2026-11-25)

R3 ran once at `718ea4a`. The independent review (run in parallel, results unread) found two high-severity
mechanism bugs — a sprint overshoot and single-file deaths of stacked ants — and one medium (ADR 0013 rev 5).
Following step 3, the owner decided **before anyone read any result** to fix them and pre-register again
(R4, ADR 0017). Files moved unread to `runs/society_r3_UNREAD/`; SHA-256 at the decision:

| file | SHA-256 |
|---|---|
| runs.csv | `e09c46cd9e0cd52f55cc313eccdd2234f4a93cdec74391f320c400e5185fa886` |
| summary.md | `4582b1c16b580c94ee13fa6127e8da20662e2ced65340279cf15f5f958a0b6c3` |
| stdout.txt | `7ccd9bc81c79c06b67bf26a5181dc21f177341761dfabda6635c9d8ada14e476` |

**Unsealed 2026-11-26**, after the R5 report was committed (`c5796ba`), as ADR 0018 step 5 required. All three
SHA-256 above matched before opening. Reported as a disclosed side note, not as evidence: REPORT section 30.
