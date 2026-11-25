# 0018 — Pre-registration of the society re-run R5 (first run after an audit gate)

- **Status:** decided — approved by the owner on 2026-11-25 and committed **before any run on seeds 1–10**.
- **Size:** big (experiment design). Mechanism and process changes were approved by the owner on 2026-11-25
  (ADR 0013 rev 6–7).

## Why R5, and what is different this time

| Attempt | Outcome |
|---|---|
| v1.2.0 | reported; verdicts stand (REPORT Part III) |
| R2 (ADR 0015) | sealed unread: entrance massacre |
| R3 (ADR 0016) | sealed unread: sprint overshoot, single-file deaths |
| R4 (ADR 0017) | sealed unread: frozen warned ants (a bug introduced by a fix), chain kills |
| **R5** | this record |

The difference is the order of work. R2–R4 were reviewed **after** they ran. R5's model passed an **audit gate before
pre-registration** (ADR 0013 rev 6–7):

- My audit (`scripts/audit_predation.py`, seeds 101–110, `docs/Project/results/audit-R5-candidate.md`) passed.
- An independent reviewer audited with their own classifier on seeds 111–130. The first pass was **FAIL**: soldiers
  closing the last gap died before striking (fixed in rev 7). The re-audit was a **PASS**.
- The threshold for both: no implementation artifact carries ≥ 5% of predation deaths in any condition, or shifts
  ≥ 5 percentage points between compared conditions.

Seeds 1–10 have never been run with rev 6–7.

## Design

R4's design (ADR 0017, inheriting ADR 0016) is unchanged: same conditions, seeds, measures, decision rule and
secondary measures. Two predator values are added:

| Predators (locked) | `first_spawn 500` · `spawn_interval 300` · `max_predators 2` · `give_up_ticks 50` · `flee_avoid true` · `sprint_interval 16` · `satiety_kills 10` · **`handling_ticks 2`** · **`soldier_hold true`** · `chase_radius 6` · `predator_health 30` · `soldier_damage 5` · `alarm_cooldown 30` · `avoid_radius 8` |
|---|---|

Script: `scripts/experiment_society_r5.py`. Its `PREDATORS` dictionary is identical to the audited `CONFIGS["R5"]`
(checked by comparing the two).

**Hypotheses H5-R5 … H8-R5:** the same comparisons and directions as v1.2.0's H5–H8. E3 is not re-run.

**Calibration** (pilot round 8 and the audits; seeds 101–130, not data):
- Without soldiers, about 70 of 200 ants die (74 ± 9 in the pilot).
- Every colony is alive at 10,000 ticks.

## Disclosed before the run — properties of the model, not bugs

1. **Predation is "a chase lasting through a sprint tick."** About 99% of non-soldier deaths fall on sprint ticks.
   A chase that spans no sprint tick almost never ends in a death (2 of 3,510 in the gate audit).
2. **The flee goal is always home.** When the predator is on the homeward side, chases are about 6× as often fatal.
3. **66–73% of deaths come after about tick 4,000**, once the food is gone and ants explore an empty map.
4. **Soldiers striking an eating predator** can be caught on its first active tick: 4–6% of deaths in soldier
   conditions.
5. **A soldier caught on a sprint tick can still die before striking:** 1.5–2.4% of deaths.
6. **Map edges:** 8–11% of deaths are within one cell of the edge, because predators spawn on edges. Five of about
   7,000 edge spawn cells are sealed.
7. **Soldiers die fighting:** they are 26–33% of the dead in soldier conditions. This is shown beside H5 and H7.

## Procedure

1. Commit this ADR, PHASE2 §5.8 and the script **before** running.
2. Run once.
3. The model is gated, so the post-run review checks only the run and the analysis: that the script did what is
   pre-registered and that the numbers are computed correctly. Results are read after that review.
4. If a mechanism bug is found after all: stop, decide on a fix before reading any result, rerun once, and disclose.
5. Report R5 beside v1.2.0. Then unseal R2, R3 and R4 and report them as disclosed side notes.
6. Never touch the pinned hashes: Phase 1 parity, v1.2.1, and R2 with `flee_avoid` off.
