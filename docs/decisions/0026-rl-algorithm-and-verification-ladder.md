# 0026 — RL algorithm, reward, and the verification ladder (M4.2)

- **Status:** algorithm and criteria fixed **before** steps 1 and 2 ran (2026-11-27). Results are appended below;
  the criteria above them are not edited afterwards.
- **Size:** medium. Two follow-up choices are the owner's (section 5).

## 1. Algorithm: PPO, written out (`learning/torch_ppo.py`)

Proximal Policy Optimisation with a separate critic, GAE advantages and a clipped objective. It is the common
default for discrete actions because it is stable without much tuning. Every ant is its own trajectory. All ants
share one actor and one critic (parameter sharing), and the critic sees the same 28 features as the actor.

| Setting | Value | Why |
|---|---|---|
| actor | 28 → 64 → 64 → 9, tanh (ADR 0025) | small. The rules are a 13-line decision list |
| critic | 28 → 64 → 64 → 1 | same size, separate weights |
| learning rate | 3 × 10⁻⁴ (Adam) | standard |
| γ (discount per tick) | 0.99, tried against 0.995 in step 1 | a foraging trip lasts tens to hundreds of ticks |
| λ (GAE) | 0.95 | standard |
| clip | 0.2 | standard |
| epochs × minibatch | 4 × 4,096 | standard |
| entropy bonus | 0.01 | keeps exploring early |

- **Sampling:** happens in `rollout.py` (NumPy), from the trainer's own seeded stream. Rollouts run in worker
  processes without PyTorch.
- **Evaluation:** always greedy (`NetworkPolicy`).

## 2. Reward for development: per ant

+1 for each unit of food the ant itself deposits. Nothing else counts: no reward for collecting, no penalty for
dying, no shaping. Shaping is a classic way to get gamed: an ant rewarded for collecting would learn to pick food up
and drop it. A dead ant simply earns nothing more. Per-ant reward is the only option for step 1 (one ant), and it is
the development default for step 2. The colony variant (each tick's deposits shared equally among the living ants) is
implemented and tested. Choosing between the two for the real training is the owner's decision (section 5).

## 3. Step 1: one ant in a small world (does PPO work at all?)

- **World:** `evolved.toml` with a 20 × 20 map, nest at (10, 10), 1 worker and 120 food (3 clusters of 40). Pheromone
  and signals are off, since one ant gains nothing from them. Episodes last 1,200 ticks. One full tank lasts about 667
  moves, so the ant must go home to rest once per episode: the starvation trap is present.
- **Pilot:** the rules collect 40–77 food on seeds 1001–1010 and never reach the ceiling of 120.
- **Seeds:** this is a different world from E1, so its maps are unrelated to the Phase 4 maps. Training uses seeds
  1001–1100, validation 2001–2020. Neither range overlaps any seed used before.
- **Budget:** at most 2 million transitions (≈ 1,700 episodes).
- **Pass:** greedy on the 20 validation maps, the learned ant collects **at least 90%** of the rules' mean food, and no
  ant dies. Both comparisons are reported: the rules (the evolved values on the same maps), and a uniformly random
  choice among the legal options (the floor).
- **Fail:** the algorithm or its wiring is broken. Fix it before step 2.

## 4. Step 2: imitate the evolved rules (is the interface enough to express the baseline?)

- **World:** E1 at full size (`evolved.toml`, 200 ants, 1,200 ticks).
- **Data:** the rules drive on training maps 211–220, and states from every 4th tick are kept. That is behavioural
  cloning.
- **DAgger:** then up to 3 rounds in which the network drives, the rules label the states it reaches, and those
  labels are added and the network refitted.
- **Measured on validation maps 311–330:**
  - **agreement:** the share of states, along the network's own runs, where it picks the rules' option;
  - **food:** the mean collected in 1,200 ticks, against the rules on the same maps.
- **Pass:** agreement **≥ 98%** and food **≥ 97%** of the rules'.
- **Fail:** the features or options cannot express the baseline's behaviour, and ADR 0025 must be revised before any
  RL in E1. The option set itself is known to suffice (exact parity, ADR 0025), so a failure would point at the
  features.

These are development checks, not hypothesis tests. They decide whether the tools work, not what is true about RL.
Seeds 431–500 stay locked throughout.

## 5. Questions for the owner after this step

1. **Start RL from scratch, or from the imitating network?** From scratch answers "can RL discover good foraging?".
   From imitation answers "can RL improve on what the rules already do?". It is also possible to run both arms.
2. **Per-ant or colony reward?** Per-ant reward learns more easily but may favour selfish behaviour, such as not
   announcing food. Colony reward matches the goal exactly, but its signal is spread across 200 ants.

## Results

(appended after the runs)
