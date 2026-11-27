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

## 6. Decision needed (owner)

How M4.4 should train, now that per-ant reward is known to collapse. See WORKLOG and the owner's answer.

## Results files

`docs/Project/results/rl-pilot/`:

- progress logs, curves and summaries of P1–P3;
- the P3 brains at updates 30 and 45 (digests `c4ae4f4f08e773f3`, `b79bc1746b120040`);
- `mixed-colony.txt`.
