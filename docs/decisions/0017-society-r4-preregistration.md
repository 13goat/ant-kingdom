# 0017 — Pre-registration of the society re-run R4

- **Status:** decided — approved by the owner on 2026-11-25 and committed **before any run on seeds 1–10**.
- **Size:** big (experiment design). Fixes approved by the owner on 2026-11-25 (ADR 0013 rev 5).

## Why R4

R3 (ADR 0016) was sealed unread after the independent review found two high-severity mechanism bugs
(ADR 0013 rev 5): a sprint overshoot, and single-file deaths of stacked ants. R4 is **R3 unchanged** —
same conditions, seeds, settings, measures, hypotheses and decision rule — on the corrected model.

| Attempt | Status |
|---|---|
| v1.2.0 | reported; verdicts stand (REPORT Part III) |
| R2 (ADR 0015) | sealed unread: entrance massacre (rev 3) |
| R3 (ADR 0016) | sealed unread: sprint overshoot, single-file deaths (rev 5) |
| **R4** | this record |

## Pilot (exploratory; seeds 101–105 only)

Round 7 (`docs/Project/results/pilot7-summary.md`) re-checked the R3 setting `sp16g50` and its neighbours with
the fixes. Results for `sp16g50`:

- Without soldiers, 84 ± 14 of 200 ants die (no floor, no ceiling).
- Every colony is alive at 10,000 ticks.
- Predators leave full on 10–17% of their visits.
- 0–3% of deaths happen within one cell of the nest.

The setting is kept. Seeds 1–10 have not been run with rev 5.

**Disclosed before the run** (pilot, not data):

- 46–77% of predation deaths fall on sprint ticks. On an ordinary tick a fleeing ant escapes, so the predators'
  slight speed advantage is what makes them dangerous.
- Soldiers make up 0–49% of the dead, and are about half of them when the queen is on.
- In the pilot the differences between conditions are small next to the spread between seeds.

## Design, measures, hypotheses, decision rule

Exactly as ADR 0016, with every predator value locked as listed there. The hypotheses are renamed H5-R4 … H8-R4,
with the same comparisons and directions. E3 is not re-run.

**Added secondary measures** (reported, not judged; asked for by the R3 review):
predation deaths that were soldiers, the non-soldier remainder, and deaths on sprint ticks.
H5-R4 and H7-R4 are judged on `predation_rate` as pre-registered. The soldier / non-soldier split is shown beside
them so a reader can tell "fewer ants eaten" apart from "fewer soldiers lost in fights".

Script: `scripts/experiment_society_r4.py`.

## Procedure

1. Commit this ADR, PHASE2 §5.7 and the script **before** running it.
2. Run once. An independent review of the run and the analysis comes **before** the results are read.
3. If a mechanism bug is found: stop, decide on a fix before reading any result, rerun once, and disclose.
4. Report R4 beside v1.2.0. Then unseal R2 and R3 and report them as disclosed side notes.
5. Never touch the pinned hashes: Phase 1 parity, v1.2.1, and R2 with `flee_avoid` off.

## Outcome — R4 sealed unread (2026-11-25)

R4 ran once at `6e03c79`. The independent review (in parallel, results unread) found two high-severity problems:
(1) **a bug introduced by rev 5(c)** — a warned ant keeps clear of a stale danger spot that lies on its way home
and stands still, sometimes for thousands of ticks (confirmed: 400 ticks frozen at full energy with no predator on
the map); (2) **rev 5(b) is incomplete** — stacked survivors scatter, but every neighbour is still in reach, so the
predator eats them on the following ticks (19–36% of kills, varying by condition). Also: kills on a predator's spawn
tick (3–4%). Files moved unread to `runs/society_r4_UNREAD/`; SHA-256 at the decision:

| file | SHA-256 |
|---|---|
| runs.csv | `45d1a69ad2b2ca67fe32f5aacecf67d6145d77e93c3ad91f441075bf49485d00` |
| summary.md | `ca507f11e07724d2c0869dd730b1f76cec5e6374a029a74d6fbd28b713a51a3f` |
| stdout.txt | `c3f7bdc46538e4c7ad0410654b851e70fb75b5ab1e73f000c5edd75d23321504` |

**Unsealed 2026-11-26**, after the R5 report was committed (`c5796ba`), as ADR 0018 step 5 required. All three
SHA-256 above matched before opening. Reported as a disclosed side note, not as evidence: REPORT section 30.
