# 0028 — Pre-registration of the Phase 4 experiment (v1.5.0)

- **Status:** draft for the gate review (2026-11-28). It becomes binding when committed **before any training with
  seeds 1–5, before any run on maps 331–350, and before any run on a test map (431+)**.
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
| Long look | 10,000 ticks on test maps 431–440: the RL brain with the best selection score, and the evolved rules |

Why 45 updates: in the pilot, the colony-reward run's best checkpoints appeared between updates 30 and 40, and its
decline began after update 50. Selecting checkpoints on validation maps is the safeguard against a run that
collapses earlier.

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
- **Equivalence (secondary, pre-registered):** paired TOST by map. The brains are "equivalent to the evolved rules
  within ±3%" if the 90% confidence interval of the mean lead lies entirely inside ±3% of the evolved rules' mean on
  the test maps (`antkingdom.stats.equivalence`). The margin is the per-map noise seen in M4.2 and M4.3.
- **Secondary, no verdict:** the imitation brain against the evolved rules (expected: no difference); deaths; the
  long look; the chosen checkpoints.
- "No detectable difference" is not "the same". Only the equivalence test can support that reading.

## What runs, once

1. `uv run python scripts/experiment_rl.py` from a clean working tree at the pre-registration commit. It trains
   (resumable per seed), selects, then writes `test_stage_started.json` **before** unlocking the test maps. A second
   attempt at the test stage is refused.
2. **Deviations** (a crash, sleep, anything unplanned) are recorded, not retried silently. The PC is kept awake from
   the start.
3. Results: `runs/rl_experiment/` (`training/seed*/`, `selection.json`, `runs.csv`, `summary.md`), copied to
   `docs/Project/results/rl-experiment/` for the report.
4. Post-run independent review before the results are written up.

Expected cost: 5 × 45 updates × about 38 s ≈ 2.4 h of training; selection about 8 min; test stage about 5 min.

## Gate review

(to be filled in: an independent review of this design and of the script before the pre-registration commit)
