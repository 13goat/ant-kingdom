# 0028 — Pre-registration of the Phase 4 experiment (v1.5.0)

- **Status:** decided — committed after the gate review (PASS WITH NOTES, all required changes made, section "Gate
  review") and **before any training with seeds 1–5, before any run on maps 331–350, and before any run on a test map
  (431+)**.
- **Size:** big (experiment design). The owner chose option A after the M4.3 pilot (ADR 0027): a small pre-registered
  experiment, so that "RL is no better than the rules" — or the opposite — rests on test maps and several training
  seeds rather than on a pilot. The details below are my choices within A.

## Question

In world E1, does a worker brain trained with PPO collect a different amount of food from the evolved rules
(`configs/evolved.toml`) on maps that nobody has used before — and does it beat the hand-set rules?

## What is already known, and what is not

- **M4.2:** the interface can express the rules exactly. The imitation brain collects 100.1% of the rules' food.
- **M4.3 pilot** (training maps 211–300; validation maps 311–330):
  - Per-ant reward collapses the colony through free-riding (P1, P3). Colony reward is stable for longer, then
    collapses too (P4, P5).
  - The best checkpoint of any run, re-measured on 20 validation maps, is within ±1.2% of the imitation brain.
- **So the plausible outcome is "no detectable difference".** This experiment is run to find out, and the
  equivalence test below is there to say something positive if that happens.
- **Never used:** training seeds 1–5 (the pilot used seed 0), validation maps 331–350, test maps 431–500. No Phase 4
  run has touched them.

## Design (locked; `scripts/experiment_rl.py` holds the same constants)

| | |
|---|---|
| World | `configs/evolved.toml` (E1: 200 workers, no predators, no queen), 1,200-tick episodes |
| Start | the imitation brain (`results/rl-step2/imitation-brain.npz`, digest `173567289de2f544`) softened to T = 8 (ADR 0027) |
| Training | PPO (ADR 0026) with colony reward, lr 1e-4, γ 0.995, entropy 0, critic warm-up 5 updates, 10 episodes per update, **45 updates**, 4 PyTorch threads |
| Training maps | 211–300, cycled exactly as in the pilot |
| Training seeds | **1, 2, 3, 4, 5** — five independent runs |
| Checkpoints | updates 10, 15, …, 45 (8 per run; up to update 5 only the critic learns) |
| Selection | per run, the checkpoint with the highest mean food on **validation maps 331–350** (20 maps; ties → the earlier update). No test map is used |
| Test maps | **431–460** (30 maps), each run once per brain |
| Brains on the test maps | the 5 selected RL brains; the evolved rules; the hand-set rules (`configs/default.toml`); the imitation brain (T = 1, secondary) |
| Evaluation | every brain samples with `eval_sample_seed(map)` (ADR 0025 rev 2); the rules are deterministic apart from the engine's random walk |
| Training maps for H15 | 211–240: the 5 RL brains and the evolved rules |
| Long look | 10,000 ticks on test maps 431–440: the RL brain with the best selection score (ties → the lowest training seed), and the evolved rules |

Why 45 updates: in the pilot, the colony-reward run's best checkpoints appeared between updates 30 and 40, and its
decline began after update 50. Selecting checkpoints on validation maps is the safeguard against a run that
collapses earlier.

**Disclosed: these settings were tuned in the pilot.** Colony reward, lr 1e-4, entropy 0, warm-up 5, T = 8 and the
45-update horizon were all chosen after pilot runs P1–P5 (training seed 0; maps 211–330). None of those seeds or
validation maps is used here, so nothing leaks into the test. But the conclusion is about *this* tuned setup, not
about PPO in general.

## Hypotheses and decision rule

A claim about the method must hold both across **training seeds** (5) and across **maps** (30), as in ADR 0023.
"Test score" of a brain = its mean food over the 30 test maps. "Lead on a map" = the mean food of the 5 RL brains on
that map minus the comparison's food on that map.

| ID | Hypothesis | Test by training seed (n = 5, df 4, \|t\| > 2.776) | Test by map (n = 30, df 29 → 25, \|t\| > 2.060) |
|---|---|---|---|
| H13 | RL brains collect a **different** amount of food from the evolved rules (two-sided) | each RL brain's test score vs the evolved rules' test score | mean of the 5 RL brains on the map vs the evolved rules on the map |
| H14 | RL brains collect **more** food than the hand-set rules | each RL brain's test score vs the hand-set test score | as above, against the hand-set rules |
| H15 | Overfitting: the RL lead over the evolved rules is larger on training maps (211–240) than on test maps | — | Welch two-sample t-test of the per-map lead, 30 training maps vs 30 test maps |

Rules (`antkingdom.stats`, the project's t table, which rounds df down and so is stricter):

- **H13:** "RL higher" or "RL lower" only if **both** tests are significant at 5% (two-sided) **in the same
  direction**; otherwise "no detectable difference".
- **H14:** *supported* only if both tests are significant in the expected direction (higher); *contradicted* only if
  both are significant the other way; otherwise *inconclusive*.
- **H15:** *supported* / *contradicted* / *inconclusive* by the Welch test alone (expected: higher on training maps).
- **Equivalence (secondary, pre-registered):** two paired TOSTs (`antkingdom.stats.equivalence`), and **both** must
  pass, as for H13:
  - by map (n = 30): the 90% confidence interval of the mean lead (the mean of the 5 brains on the map, minus the
    rules);
  - by training seed (n = 5): the 90% confidence interval of the 5 test scores minus the rules' test score.

  The margin is ±3% of the evolved rules' mean on the test maps. It is the smallest difference that would matter,
  chosen before running. (It is not the noise: one brain's per-map lead varies by about 5%.) The gate review showed
  that the by-map test alone ignores the variation between training seeds and would call "equivalent" too often.
- **Secondary, no verdict:** the imitation brain against the evolved rules (expected: no difference); deaths; the
  long look; the chosen checkpoints.
- "No detectable difference" is not "the same". Only the equivalence test can support that reading.

### Error rates of these rules (gate review simulation, 40,000 draws per cell)

Model: on map *m*, brain *s* minus the rules = δ + a_s + c_m + e_sm.
- c_m is the map effect shared by all brains (SD ≈ 60 food) and e_sm the episode noise (SD ≈ 53). Both are estimated
  from the pilot's best checkpoints on maps 311–330.
- a_s is the training-seed effect. Its SD (σ_a) is unknown, because the pilot had one seed. The pilot's
  checkpoint-to-checkpoint scatter suggests 10–20; a seed that collapses early would make it larger.

| Rule | False "different" when δ = 0 | Power for a true ±3% |
|---|---|---|
| H13 (both tests, same direction) | 4.0–7.7% at every σ_a | 95–99.6% (σ_a ≤ 10) · 82–87% (20) · ~65% (30) · ~35% (50) |
| H14 (both tests, higher) | 1.9–4.0% | as above, one direction |
| *by-seed test alone (not used)* | 37–76% | — |
| *by-map test alone (not used)* | 11–52% once σ_a ≥ 20 | — |

| Equivalence rule | False "equivalent" when the truth is ±3% | "Equivalent" when δ = 0 |
|---|---|---|
| by map only (the draft; not used) | 5% (σ_a = 0) up to 18–26% (σ_a = 50) | high |
| **by map + by seed (used)** | **≤ 7.3%** | lower; falls as σ_a grows |

So "no detectable difference" may come from scatter between training seeds as well as from a true null. The
equivalence rule guards against reading it as "the same".

## What runs, once

1. `uv run python scripts/experiment_rl.py` from a clean working tree at the pre-registration commit. It trains
   (resumable per seed), selects, then writes `test_stage_started.json` **before** unlocking the test maps.
   - A second attempt at the test stage is refused.
   - Every test batch is appended to `runs.partial.csv` as it finishes, so a crash still leaves data to report.
   - Training (`done.json`) and selection (`selection.json`) record their commit and full PPO settings. The test stage
     refuses to run if they differ from its own commit.
2. **Deviations** (a crash, sleep, anything unplanned) are recorded, not retried silently. The PC is kept awake from
   the start.
3. Results: `runs/rl_experiment/` (`training/seed*/`, `selection.json`, `runs.csv`, `summary.md`), copied to
   `docs/Project/results/rl-experiment/` for the report.
4. Post-run independent review before the results are written up.

Expected cost: 5 × 45 updates × about 38 s ≈ 2.4 h of training; selection about 8 min; test stage about 5 min.

## Gate review (2026-11-28): PASS WITH NOTES

An independent reviewer (fresh context; no run on seeds 1–5, maps 331–350 or 431+) simulated the rules and checked
the script.

- **High — fixed.** The draft's equivalence test (by map only) ignored training-seed variance. With the truth at ±3%,
  it would have called the brains "equivalent" up to 26% of the time. Now both a by-map and a by-seed TOST must pass
  (≤ 7.3%).
- **Medium — fixed, and stated.**
  - The H13/H14 rule's error rates and power are now stated above (they are sound: 4.0–7.7% false positives).
  - Test rows are now saved as they finish.
  - The commit and full PPO settings are recorded at every stage, and a test stage at another commit is refused.
- **Low — fixed.**
  - The long-look tie-break is stated.
  - The margin's rationale is corrected.
  - The pilot-tuned settings are disclosed.
  - The selection scores are labelled as optimistic (best of 8).
- **Verified:**
  - constants equal this ADR;
  - selection ties go to the earlier update;
  - `default.toml` differs from `evolved.toml` only in the four genes;
  - the experiment's training loop reproduces the pilot's (8 updates replayed with the pilot's seed 0: training food,
    entropy and KL equal P4's log exactly);
  - no path touches a test map before the sentinel;
  - resuming verifies stamps and digests;
  - the analysis pairs the right numbers;
  - smoke mode, re-analysis and the run-once refusal all work.

## Outcome (2026-11-28)

Run once, 16:14–19:13, at `cba0426`, with no deviation (no sleep, no crash; training, selection and test at the
same commit). Post-run independent review: PASS WITH NOTES. Every number was recomputed from `runs.csv`, and
7 episodes and one seed's selection scores were reproduced exactly.

| | By training seed | By map | Verdict |
|---|---|---|---|
| H13 RL vs evolved rules | −3.1, t = −0.30 | −3.1, t = −0.31 | **no detectable difference** |
| Equivalence (±47.6) | 90% CI [−25.5, +19.3] | 90% CI [−20.5, +14.2] | **equivalent within ±3%** |
| H14 RL beats hand-set rules | +111.8, t = 10.64 | +111.8, t = 9.06 | **supported** |
| H15 overfitting | — | Welch t = −1.21 | **inconclusive** |

**Notes the report carries:**

- Equivalence holds for these five runs of this pilot-tuned setup only.
- H14 is inherited from the imitation start: RL vs the imitation brain is −5.75, not significant.
- Seed 4 declined after update 15 and is, on its own, detectably below the rules (exploratory).
- The long look is at the food ceiling, so it shows nothing.
- H15 inconclusive is not "no overfitting".

Full account: REPORT Part VI (§41–50); data in `docs/Project/results/rl-experiment/`.
