# 0027 — Training in the full world: the M4.3 pilot and what it found

- **Status:** pilot complete (2026-11-27). The design of the experiment awaits the owner's decision (section 6).
- **Size:** big. The pilot found that the owner's chosen reward (per ant) produces a tragedy of the commons.

## 1. Setting

- **World:** E1 at full size (`configs/evolved.toml`, 200 ants, 1,200-tick episodes).
- **Reward and algorithm:** per-ant reward, PPO with γ = 0.995 (ADR 0026).
- **Seeds:** training maps 211–300, cycled. Validation uses maps 311–320 with the sampling brain at
  `eval_sample_seed`. Test maps 431–500 stay locked.
- **One update:** 10 rollouts, about 11 s on 10 worker processes, giving 2.4 M transitions. The PPO update takes about
  27 s on 4 PyTorch threads, so one update is about 40 s, or about 45 updates in 30 minutes.
- **Reproducibility:** PyTorch is reproducible for a fixed thread count (checked at 1, 4 and 8). Different thread
  counts give different weights, so the count is recorded with every run.

## 2. Problems found before training

1. **The imitation brain could not be trained.** Cloned to near-certainty (median score gap between the best and
   second-best option: 58.5), it gave PPO no gradient and never sampled anything else: entropy 0.000, KL 0, the score
   frozen. It now starts **softened by a temperature**: its scores are divided by T, which keeps the ranking of options
   and lowers its certainty. T was fixed by a rule, not tuned: match the entropy PPO reached on its own in step 1
   (about 0.3). That gives T = 8 (entropy 0.26). The softened brain starts at 96.3% of the rules, which is the cost of
   exploring. (T = 1: 100.2%, T = 4: 100.4%, T = 16: 83.1%.)
2. **The scratch brain gets almost no reward.** In 10 episodes (2.4 M decisions) a random brain completed 8 trips,
   because in a 100 × 100 world a whole trip by chance is rare.

## 3. Pilot runs

All runs use the training maps only and are judged on validation maps 311–320. The rules score 1,561.3 there.

| Run | Arm | Settings | Validation over training (% of rules) | End |
|---|---|---|---|---|
| P1 | imitation (T 8) | lr 3e-4, entropy 0.01 | 96.3 → 91.6 → 99.8 → **100.4** (u15) → 98.6 → 92.2 → 82.6 → 52.2 → 26.5 | **9.5%** at update 44 |
| P2 | scratch | lr 3e-4, entropy 0.01 | 0 → 0 → 0 → 0. Training food reached 40 at update 5, then 0; entropy fell 0.60 → 0.23 | stopped at update 15 (no reward left to learn from) |
| P3 | imitation (T 8) | lr 1e-4, **entropy 0**, critic warm-up 5 | 96.3 → 96.3 (warm-up) → 100.3 → 101.8 → 101.3 → 102.0 → **102.5** (u30) → 101.9 → 97.1 → 67.8 | **56.7%** at update 46 |

- **P3 held longer but still collapsed.** It reached about 100–102.5% for 25 updates, then broke down.
- **The collapse came from PPO's own updates.** Entropy rose in P3 too, from 0.07 to 0.22, with no entropy bonus at all.

## 4. Diagnosis: a tragedy of the commons

**What the collapsing brain does.** In P1, comparing checkpoints with the rules on the same states:

1. "go to remembered food" increasingly became "follow the trail" (6.7% of states at update 15, 10% at update 30);
2. then "go home" without food, where the rules explore;
3. by update 35 no ant ever carried food. Ants wander near the nest and never get far enough to find any.

**A mixed colony tests why** (`scripts/rl_mixed_colony.py`, validation maps 311–320,
`results/rl-pilot/mixed-colony.txt`):

| P3 brain | Network ants | Colony food | Food per network ant | Food per rule ant |
|---|---:|---:|---:|---:|
| — (rules alone) | 0% | 1,561.3 | — | 7.81 |
| update 30 | 10% | 1,554.2 | **8.34** | 7.71 |
| update 45 | 10% | 1,541.7 | **8.43** | 7.63 |
| update 30 | 100% | **1,600.2 (+2.5%)** | 8.00 | — |
| update 45 | 100% | **1,058.0 (−32%)** | 5.29 | — |

- **Individually it pays.** Among rule ants, the update-45 brain delivers 10% more food per ant than its neighbours.
- **Collectively it collapses.** When every ant uses it, the colony collects 32% less.

**Why.** Per-ant reward makes each ant learn as if the others were fixed. The sum of the rewards equals the colony's
food, but the gradient each ant follows ignores what its choices do to the *other* ants. The learned behaviour looks
like free-riding: following trails other ants laid and turning back early, instead of exploring for new food. That
pays while others explore. When everyone does it, nobody finds new food, trails fade, and the colony starves of
discoveries.

**A correction to ADR 0026.** I told the owner the risk of selfish behaviour under per-ant reward was low, "because
announcing and laying trail are automatic". That was wrong: the selfishness took a form I had not foreseen,
free-riding on other ants' exploration.

## 5. What else the pilot shows

- **A small improvement exists.** P3 at update 30, as a whole colony, scored +2.5% on validation. But it was a
  transient on the way to collapse, from one training seed, on 10 maps.
- **The scratch arm did not learn at all** within 15 updates. The reward is too sparse, and the colony-level problem
  above would apply to it too.

## 6. Owner's decisions after P1–P3 (2026-11-27)

1. **Pilot the colony reward** next. Each tick's deposits are shared equally among the living ants, so free-riding no
   longer pays. A safeguard will apply in M4.4 whatever the reward: choose checkpoints on the validation maps (early
   stopping).
2. **Drop the scratch arm.** It is not part of M4.4. The pilot is its result: with this budget, a brain starting from
   random weights learns nothing in the full world, because the reward is too sparse.

## 7. P4: colony reward (2026-11-27)

The imitation arm (T 8), with lr 1e-4, entropy 0 and 5 warm-up updates — P3's settings with only the reward changed.

| Update | 0 | 5 | 10 | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 49 (final) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P4, colony reward (% of rules) | 96.3 | 96.3 | 96.5 | 98.5 | 98.2 | 98.1 | **101.7** | 98.8 | 100.2 | 98.5 | 96.5 |
| P3, per-ant reward (same settings) | 96.3 | 96.3 | 100.3 | 101.8 | 101.3 | 102.0 | **102.5** | 101.9 | 97.1 | 67.8 | 56.7 |
| P4 entropy | 0.26 | 0.26 | 0.22 | 0.19 | 0.15 | 0.12 | 0.11 | 0.09 | 0.10 | 0.10 | 0.09 |

- **Colony reward removed the collapse.** No slide, no deaths, and entropy falls steadily instead of rising.
- **It also shows no clear improvement.** Validation wanders between 96.5% and 101.7% and ends where it started.
- **The fair reference is about 100.4%, not 96.3%.** As entropy falls the brain becomes decisive again, and the
  imitation brain is worth about 100.4% at the same entropy (T = 4, entropy 0.078). The rise from 96% towards 100% in
  P3 and P4 is therefore mostly lost exploration being regained, not new learning.
- **Measured against that reference,** P3's best (102.5%) is +2.1% and P4's best (101.7%) is +1.3%. Both are single
  evaluations on 10 maps, within the ±3% per-map noise.

**Conclusion of the pilot.**

1. Per-ant reward learns selfish behaviour that collapses the colony.
2. Colony reward is stable but, in 30 minutes (117 M transitions), shows no learning beyond the rules.
3. A brain starting from scratch learns nothing.

Whether colony reward improves with a longer budget is still open.

## Results files

`docs/Project/results/rl-pilot/`:

- progress logs, curves and summaries of P1–P3;
- the P3 brains at updates 30 and 45 (digests `c4ae4f4f08e773f3`, `b79bc1746b120040`);
- `mixed-colony.txt`.

## 8. P5: a 3-hour colony-reward run (owner's go-ahead, 2026-11-27). Judgement fixed before it runs

- **Settings:** P4's (imitation arm at T 8, colony reward, lr 1e-4, entropy 0, warm-up 5), with 180 minutes of
  training and training seed 0. Training uses maps 211–300 only.
- **Brains judged:** the final brain, and the checkpoint with the best score on maps 311–320 during training.
- **Measurement:** both are re-measured on all 20 validation maps (311–330, sampling brain, `eval_sample_seed`).
- **References,** on the same 20 maps: the imitation brain at T = 4 (the same entropy as a sharpened brain), the
  imitation brain at T = 1, and the rules.
- **"Clear improvement":** at least **+3%** over the better of the two imitation references. Anything less is read as
  "no improvement beyond the rules". It is a development signal for designing M4.4, not a verdict. Test maps stay
  locked.

