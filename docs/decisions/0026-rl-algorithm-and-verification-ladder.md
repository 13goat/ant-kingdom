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
- **Evaluation:** always greedy (`NetworkPolicy`). *Superseded by the owner's decision after step 1:*
  the brain samples (ADR 0025 rev 2). See "Owner's decision" below.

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
- **Pass** *(as first written; replaced from run 4 on, see "Owner's decision" below)*: greedy on the 20 validation maps, the learned ant collects **at least 90%** of the rules' mean food, and no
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

### Step 1, run 1 (2026-11-27): FAIL

| γ | Greedy, validation | % of rules (55.6) | Deaths | Sampled, validation |
|---|---:|---:|---:|---:|
| 0.99 | 37.6 | 67.7% | 2 | 52.9 (95%) |
| 0.995 | 36.0 | 64.8% | 0 | — |

Uniform random choice: 16.2. The budget was 2 M transitions, about 1 minute of training per run.

**Diagnosis.** Sampling during training, the ant collected as much as the rules, so PPO learned to forage. The failure
was in greedy execution. On 3 of 8 maps the greedy ant chose REST at full energy on its first tick. That is a no-op,
so its observation never changed and it rested for all 1,200 ticks, collecting 0 food. This is a hole in the option
set, not in PPO. REST at full energy is now illegal (ADR 0025 revision 1); the rules never do it, so parity holds.
Run 2 also logs the sampled score, so that greedy and sampled behaviour can be told apart.

### Step 1, runs 2 and 3 (2026-11-27): FAIL, narrowly. Decision taken to the owner

Run 2 has REST masked at full energy. Run 3 additionally anneals the learning rate and the entropy bonus linearly
to 0. Validation uses 20 maps; the rules' mean is 55.6. "Sampled" is the mean over 5 sampling seeds × 20 maps.

| Run | γ | Greedy | Greedy deaths | Sampled | Sampled deaths (of 100) |
|---|---|---:|---:|---:|---:|
| 2 | 0.99 | 50.0 (89.9%) | 2 | 52.8 (94.9%) | 14 |
| 2 | 0.995 | 47.3 (85.1%) | 0 | 53.2 (95.6%) | 0 |
| 3 | 0.99 | 46.2 (83.1%) | 0 | 52.2 (93.9%) | 11 |
| 3 | 0.995 | 46.4 (83.4%) | 0 | 53.1 (95.5%) | 7 |

**What fails, and why.** Every greedy failure is a *deterministic loop*, not a learning failure:

1. **Most maps stop at exactly 40 food, one cluster.** The cluster runs out, but the memory still points at it. Only
   EXPLORE forgets a memory (as rule 8 does). On the empty remembered cell the greedy ant picks GO_HOME instead. It
   rests, then picks TO_MEMORY again, and commutes between home and the empty spot for the rest of the episode.
2. **Two maps at γ 0.995 collect 0 food.** The ant takes one step, goes home and rests at 99.9% energy (now legal),
   then repeats: a three-step loop around the nest.

A sampled ant leaves such loops by chance, which is why the sampled scores are about 95%. PPO optimises the
*stochastic* policy, and greedy execution is a different policy that training never saw. Annealing (run 3) did not
make the policy deterministic: entropy stayed near 0.3, because the learning rate decayed with it.

**Conclusion so far.** PPO and its wiring work: it learns to forage at about 95% of the rules in about 1 minute.
Whether the learned brain should act greedily or by sampling is a methodological choice that changes what "the
learned brain" means. After three runs it has been taken to the owner rather than tuned further.

### Owner's decision (2026-11-27) and the step-1 criterion from run 4 on

The owner chose that the learned brain samples its options (ADR 0025 revision 2). The step-1 criterion is restated
for that brain, and made stricter, because one training run is an anecdote:

- **Settings:** run 2's (REST masked at full energy, no annealing). γ ∈ {0.99, 0.995}, training seeds {0, 1, 2}, so
  six training runs. Brains already trained in runs 1–3 are not re-scored. *Correction after the M4.2 review: this
  is not quite "six fresh runs". See the note under run 4.*
- **Score:** the final brain, sampling with `eval_sample_seed(map)` on the 20 validation maps.
- **A γ passes** if all three of its training runs reach ≥ 90% of the rules' mean food with 0 deaths.
- **Step 1 passes** if at least one γ passes. The γ carried forward is the passing one; if both pass, the one with
  the higher mean over its three runs.
- Greedy scores are reported, not judged.

### Step 1, run 4 (2026-11-27): PASS with γ = 0.995

Sampling brain, final weights, 20 validation maps; the rules' mean is 55.6.

| γ | Training seed | Food | % of rules | Deaths | Greedy (reported) | Verdict |
|---|---:|---:|---:|---:|---:|---|
| 0.99 | 0 | 52.2 | 93.9% | 2 | 50.0 | fail (deaths) |
| 0.99 | 1 | 51.6 | 92.9% | 2 | 51.1 | fail (deaths) |
| 0.99 | 2 | 52.8 | 94.9% | 1 | 51.2 | fail (deaths) |
| **0.995** | 0 | 52.9 | 95.1% | 0 | 47.3 | pass |
| **0.995** | 1 | 51.6 | 92.9% | 0 | 46.0 | pass |
| **0.995** | 2 | 52.5 | 94.5% | 0 | 47.0 | pass |

**γ = 0.995 passes and is carried forward.** γ = 0.99 collects as much food but lets an ant starve in every run.
A plausible reading: a 0.99 discount (horizon about 100 ticks) values the far-off cost of starving too little. With
0.995 (about 200 ticks) the ant goes home in time. Each run took about 1.5 minutes.
**PPO and its wiring work.**

### Step 2 details, fixed before it runs (2026-11-27)

These details were left open in section 4 or follow from ADR 0025 revision 2.

- **Fit:** masked cross-entropy, 28-64-64-9, Adam with lr 10⁻³, minibatch 2,048, 10 epochs per stage, initial seed 0.
  Each DAgger stage continues from the previous weights on all the data gathered so far.
- **Stages:** cloning, then exactly 3 DAgger rounds. Every stage is measured, and the verdict is on the final one.
- **DAgger driver:** the sampling brain, with `eval_sample_seed(map)` on training maps 211–220.
- **Agreement:** on validation maps 311–330, along the sampling brain's own runs (every 4th tick), the share of
  states where the network's highest-scoring option equals the rules' option. It must be ≥ 98%.
- **Food:** the sampling brain, with `eval_sample_seed(map)`, on maps 311–330, against the rules on the same maps.
  It must reach ≥ 97%. The greedy brain and deaths are reported.

### Step 2 (2026-11-27): PASS

World E1 at full size, `evolved.toml`, 1,200 ticks. Cloning data: 600,000 states from training maps 211–220
(every 4th tick). The rules chose GO_HOME 34.2%, TO_MEMORY 28.0%, EXPLORE 25.8%, TO_FOOD 5.0%, REST 3.8%,
FOLLOW_TRAIL 1.6%, COLLECT 0.7%, DEPOSIT 0.7% and TO_TIP 0.1%. Validation maps 311–330; the rules' mean is 1,533.5
food with 0 deaths.

| Stage | States | Agreement | Food (sampling brain) | Deaths | Greedy |
|---|---:|---:|---:|---:|---:|
| cloning | 600,000 | 98.69% | 1,547.8 (100.9%) | 0 | 1,532.2 (99.9%) |
| DAgger 1 | 1,200,000 | 99.83% | 1,538.3 (100.3%) | 0 | 1,533.8 (100.0%) |
| DAgger 2 | 1,800,000 | 99.94% | 1,536.0 (100.2%) | 0 | 1,531.5 (99.9%) |
| **DAgger 3 (verdict)** | 2,400,000 | **99.99%** | **1,534.5 (100.1%)** | 0 | 1,527.3 (99.6%) |

- **The features can express the baseline.** A 28-64-64-9 network reproduces the evolved rules' choices in 99.99%
  of the states it reaches itself, and collects the same food. Cloning alone already gave 98.7% agreement and
  100.9% of the food.
- **Small differences above 100% are noise, not improvement.** A sampling brain differs from the rules in a handful
  of choices, and on 20 maps that moves the mean by a few units either way.
- **Cost:** 7 minutes. The brain is published as `docs/Project/results/rl-step2/imitation-brain.npz` (digest
  `173567289de2f544`); it is a candidate starting point for RL (owner's question 1).

### What M4.2 established

1. **PPO and its wiring work** (step 1). One ant learns to forage at 93–95% of the rules in about 1.5 minutes, with
   no deaths at γ = 0.995.
2. **The interface is sufficient** (step 2). Both the options (ADR 0025, exact parity) and the features (this step)
   can express the evolved baseline.
3. **Two pitfalls found and fixed on the way.** The greedy no-op trap (REST at full energy) led to ADR 0025 rev 1.
   Greedy loops in general led to the owner's decision that the brain samples (ADR 0025 rev 2).
4. **γ = 0.995 is carried forward.** At γ = 0.99 the ant collected as much food but let itself starve.

### Independent review of M4.2 (2026-11-27): PASS WITH NOTES

A fresh-context reviewer checked the machinery and found no correctness bug in PPO (GAE, bootstrapping, ratio,
masking, value target), sampling, the explain path or the seed sets. Reproducibility checks:

- Re-running step 1 (γ 0.995, seed 1) gave a **bit-identical** brain (digest `b96caed3ece607d9`), curve and numbers.
- Re-measuring the imitation brain on two validation maps matched the published values exactly.
- Behaviour log-probabilities match PyTorch's to 4 × 10⁻¹⁶, so PPO's ratio starts at exactly 1.
- Deposit rewards land on the right transition, and per-ant and colony rewards both sum to the food collected.

Findings and what was done about them:

- **Medium — run 4 was not "six fresh runs" (my wording, corrected).** Training is deterministic, and run 2 used
  training seed 0 with the same settings. Run 4's seed-0 runs are therefore *replays* of the run-2 brains: same
  weights, and the same greedy scores (47.3 and 50.0). They were re-scored under the new criterion. Also, the
  "0 deaths, sampled ≥ 90%" criterion was written after run 2's sampled column had already shown 14 of 100 deaths at
  γ 0.99 against 0 at γ 0.995. The choice of γ = 0.995 was informed by that. **The only fresh evidence is training
  seeds 1 and 2.** They agree with seed 0: 92.9–94.5% with 0 deaths at γ 0.995, and deaths in every run at γ 0.99.
  The step-1 conclusion stands, on that narrower basis.
- **Medium — the test-map lock could be bypassed.** `Pool(check=False)`, added for the toy world, skipped the lock on
  431–500 together with the Phase 4 range check, and `run_rollout` and `collect` never checked seeds. Fixed: the lock
  is now unconditional (`seeds.refuse_test_seeds`) in every Pool path and in `run_rollout` and `collect`. Tested,
  including with `check=False`.
- **Low — the agreement bar is not far above a trivial baseline.** A lookup table ("the rules' most common option
  for this pattern of legal options") already agrees 90.65% of the time. Cloning cleared the 98% bar by 0.7 points,
  and the final 99.99% is 18 disagreements in about 120,000 states. The conclusion that the features express the
  baseline stands, but 98% was a modest bar.
- **Low — "the same food" means within about ±3% per map.** A single different choice sends a run down another
  path. On map 315 the brain collected 1,889 against the rules' 1,845, despite 99.98% agreement.
- **Low — superseded criteria are now marked** where they first appear (sections 1 and 3).
- **Low — validation maps reused.** Step 1's validation maps 2001–2020 were used to diagnose runs 1–3 and then to
  judge run 4. This is acceptable for a development check, but it is not an independent test.
- **Low — tests strengthened:**
  - survivors are bootstrapped from their own next observation (checked against a replay);
  - colony reward is each tick's deposits shared among that tick's ants;
  - a sampling DAgger driver records its sampled choices, reproducibly;
  - the explained option is the one applied;
  - Phase 4 seed disjointness is checked against the Phase 3 seed sets themselves.

### Owner's decisions for M4.3 (2026-11-27)

1. **Both arms:** RL from scratch (random weights), and RL starting from the imitating brain
   (`results/rl-step2/imitation-brain.npz`, digest `173567289de2f544`). The two answer different questions: "can RL
   discover foraging?" and "can RL improve on the best rules we have?". If the M4.3 pilot shows the cost is too high,
   the owner will be asked which arm to drop.
2. **Per-ant reward:** +1 per unit an ant deposits. The rewards sum exactly to the colony's food. Announcing food and
   laying trail are automatic (ADR 0025), so an ant cannot choose to be selfish about them.
