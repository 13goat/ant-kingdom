# 0025 — The learned brain's interface: options, features, network, engine hook

- **Status:** decided (M4.1, 2026-11-27). Design detail within the scope the owner set in ADR 0024.
- **Size:** medium: it fixes what the network can see and do, and so what the Phase 4 comparison means.

## Context

ADR 0024: one policy network, shared by all 200 workers, replaces the 13 hand-written worker rules in world E1,
and is compared with `configs/evolved.toml`. Before anything is trained, four things must be fixed: what the network
chooses between, what it reads, how it runs inside the engine, and what stops it from winning through a hole in the world.

## Decision

### 1. Nine high-level options, each compiled exactly as the rules would build it

| Option | Legal when | Becomes |
|---|---|---|
| `EXPLORE` | always | one wandering step (forgets an empty remembered spot; on a trail peak starts the cool-down, as rules 8 and 12) |
| `TO_FOOD` | food in sight, not underfoot | walk to it, remember it, announce it if nothing was known (rule 7) |
| `TO_MEMORY` | remembers food elsewhere | walk there (rule 9) |
| `TO_TIP` | heard a FOOD_FOUND the rules would heed | walk there, adopt it as memory (rule 10) |
| `FOLLOW_TRAIL` | a neighbour's trail is stronger | step uphill (rule 11) |
| `COLLECT` | food underfoot, room to carry | pick it up, remember, announce (rule 5) |
| `GO_HOME` | off the nest | walk to the nest (rules 3, 4, 6) |
| `DEPOSIT` | carrying, on the nest | store the food (rule 1) |
| `REST` | on the nest, energy below 100% (rev 1) | recover energy (rules 2, 3) |

The network decides *what to do*. *How to walk* stays with A\* and the correlated random walk, because the baseline
uses them too. Walking is then not part of the comparison, which measures the quality of decisions only.

**Parity (tested).** Every rule decision in world E1 maps to one legal option, and compiling that option rebuilds the
same decision. The one exception is the task after `DEPOSIT`: the rules plan RESTING there when energy is low,
whereas the option set leaves that choice to the next tick. Routing the rules through the options
(`RulesThroughOptions`) gives **the same decisions, the same physical state at every tick and the same food**.
Positions, energy, health, loads, memories, trail, food on the map and the random stream are all checked after
each of 1,200 ticks at full size: `evolved.toml`, `default.toml` with greedy path-finding, and carrying capacity 3.
The only difference is the task *label* of an ant on the one tick after it deposits with low energy (RESTING under
the rules, EXPLORING through the options). It heals on the next tick, because the rules then choose REST anyway (rule
3), and the final state hashes are identical. The independent review found this one-tick label difference after the
first version of this ADR had claimed "bit for bit" at every tick. Only the per-tick metric `task_resting` shows it.
The vocabulary can therefore express the baseline's behaviour exactly, and a learned policy that loses has lost on
its choices, not on its options.

**Labelling uses the task**, not only the goal. A MOVE_TO towards home is GO_HOME only when its task is RETURNING;
towards the memory, it is TO_MEMORY only when its task is GOING_TO_FOOD. Otherwise a memory on the home cell would be
mislabelled (review; never seen in about 1.6 million labelled decisions, but now tested).

### 2. Masks, and the engine refuses what the world does not allow

An option is legal only where the rules could do the same thing. While writing the masks I found two holes in the
engine that the rules had never touched: `colony.rest()` and `colony.deposit()` do not check that the ant is on the
nest. A learned policy would find them quickly, by resting in the field or depositing far from home. The masks forbid
both. The engine now also raises `ValueError` for REST or DEPOSIT off the nest, so no future brain can use them either.
The rules never ask for either action off the nest, and every earlier pinned hash still matches.

`FOLLOW_TRAIL` cannot teleport: `colony.move` already rejects any step that is not to an adjacent walkable cell.
Collecting beyond capacity is impossible (`colony.collect`).

**Allowed, though the rules never do it** (review; none adds food or breaks physics, but each is worth watching in
a trained brain): exploring or following trail while carrying, which lays pheromone on paths that do not lead home
and can mislead other ants; resting on the nest while carrying; and standing still at no energy cost. The last one
happens when a MOVE_TO goal is unreachable and the navigator returns no step. The rules can get stuck in the same way.

### 3. Features: 28 numbers, from the Observation only, egocentric, bounded, versioned

- **What they contain:** energy, health, load, on-nest, food underfoot (as a share of the carrying capacity), and the
  current task (one-hot). Food in sight,
  remembered food, home and the heeded tip are given as *relative* dx, dy and Manhattan distance. Trail strength here,
  whether the trail rises, and `energy_spare` (steps the energy allows minus steps home, divided by the steps of a full
  tank) complete the list. The first version divided by width + height, which saturated at +1 above about 30–45%
  energy (review).
- **Only Observation data:** every feature is a fixed function of the Observation and the config, so the network knows
  nothing the rules did not. `energy_spare` is derived from energy and home distance and is there to make learning
  easier. It adds no new information.
- **Egocentric:** shifting the ant and everything it knows by the same offset gives the same vector (tested).
  "Food three cells east" means the same thing anywhere on the map. One caution from the review: the nest is at
  (50, 50) on every map, so the home offset also amounts to the ant's absolute position. What changes between
  training and test maps is the food and the walls, not the nest. "Unseen maps" means exactly that.
- **Bounded:** every value is in [-1, 1] (tested along runs). Each feature becomes non-zero at some point in a
  900-tick run.
- **No clock.** The rules do not know the tick. A policy that does could learn to stop resting near the end of an
  episode, which raises the 1,200-tick score without being better foraging.
- **Versioned:** a saved network records the feature version, the feature names and the option names. It refuses to
  load against a different list.

### 4. The network: NumPy to run, PyTorch to train

- A multilayer perceptron: 28 → 64 → 64 → 9, tanh, about 6,600 numbers. The last layer starts near zero, so every
  legal option begins with almost the same score.
- **Running a trained brain needs NumPy only** (`learning/network.py`, float64). The products use `np.einsum`, not
  `@`. With `@`, BLAS chose different kernels for different numbers of rows, so an ant's scores changed in the last
  bits with the number of ants alive. On a near-tie, the logged decision of an explained ant (a one-row pass) could
  then differ from the applied one (review). `einsum` computes each row identically in any batch (tested), at a cost of
  about 0.4 s per episode.
- **Weights are frozen, finite float64 copies**: NaN or infinite weights are refused, and a file that is not a brain
  raises `ValueError`. The simulation, the viewer, the
  acceptance check and the deployed program need no PyTorch. A test runs a saved brain in a process where PyTorch
  cannot be imported.
- **PyTorch is for gradients only** (`learning/torch_net.py`). It mirrors the same function, and its forward pass
  agrees with NumPy to 1e-12. Weights convert both ways exactly (same digest). Architecture tests confine
  `import torch` to `learning/torch_*.py`, and nothing in `src/` imports those modules.
- **When evaluated, the policy is greedy:** it takes the best legal option, with the first option winning a tie. It is
  therefore pure and deterministic, as the engine's `Policy` contract requires. Training samples options from the
  trainer's own random stream (M4.2).
- **Weights are saved as `.npz`** without pickle, with a 16-character SHA-256 digest of the exact weights and layout.

### 5. Engine hook: one forward pass per tick

If a policy has `decide_batch`, the engine passes it every observation of the tick at once. Explained ants are
decided a second time with reasons, which leaves the run unchanged because the policy is pure (tested).
Rule-based runs take the old path, and the full suite and all pinned hashes still pass.

### 6. Reproducibility

- NumPy evaluation: same weights, same machine → same run, bit for bit (tested), and each ant's choice depends only on
  its own observation. Across different CPUs this is **not** promised: `tanh` and the SIMD paths of NumPy may differ
  in the last bit, which can flip a near-tie. Earlier results (Phases 1–3) used no such arithmetic in decisions, so
  this is new, and the report will say so.
- PyTorch training: `make_deterministic(seed)` seeds PyTorch, uses one thread and turns on deterministic kernels.
  Across machines or PyTorch versions, bit-exact training is **not** guaranteed. This is the first project result with
  that limitation, so the report will disclose it, and published brains come with their weights file and digest.

## Options considered and not taken

| | Why not |
|---|---|
| Step-by-step moves (up/down/left/right) | Mixes path-finding into the comparison. The baseline walks by A\*, so the network would have to relearn that before its decisions could even be compared |
| Raw engine `Action`s (MOVE_TO + goal, memory ops…) | The network would have to produce bookkeeping (memory, announce, cool-down) as well. More to learn and more ways to break the world, with nothing gained |
| A local grid image as input (a CNN) | It gives the network information the rules never had, which makes the comparison unfair. It also costs far more compute |
| Torch at evaluation time | Makes the viewer and deploy depend on a ~200 MB library, and the runs are harder to reproduce |

## Measurements (scripts/bench_brain.py, evolved.toml, seed 42, 1,200 ticks, one core)

| Brain | s / episode | Food | Alive |
|---|---:|---:|---:|
| Rules | 3.12 | 1,375 | 200 |
| Rules through options | 4.13 | 1,375 | 200 |
| Untrained network 28-64-64-9 | 3.42 | 0 | 200 |
| Untrained network 28-128-128-9 | 4.61 | 0 | **0** |

(After the review fixes, with `einsum`. Timings vary by about 10% between runs.)

- **Cost:** a network episode costs about 10% more than a rule episode, roughly 10,000 episodes an hour on 10 cores.
- **Untrained, greedy:** the networks collect nothing. The wider one never chose to rest, and every ant starved by about
  tick 770. Training must therefore explore (sample options), and the starvation trap that Phase 3 found in short
  episodes is real for a learned brain too.

## Consequences

- M4.2 can train against a fixed interface: features (version 1), 9 options, NumPy weights.
- The ceiling check of M4.2 (imitating the rules) is meaningful: the option set is known to express the baseline exactly.
- Only workers in world E1 are covered. `OptionSet` refuses configs with predators, the queen, scouts or soldiers.
- Tests: 357 → 406 with PyTorch installed. Without it, the two PyTorch tests are skipped and the rest pass.

## Independent review (2026-11-27): PASS WITH NOTES

A fresh-context reviewer probed every claim (about 1.6 million labelled decisions across 36 configurations, with
per-tick hashes). The findings were all fixed in the same milestone:

- **Medium:** the "bit for bit at every tick" wording (above) and BLAS batch dependence (above).
- **Low:** labelling a memory on the home cell; the engine captured `decide_batch` once instead of every tick;
  unvalidated weights; `energy_spare` saturation; `food_here` as 0/1; the explained `RulesThroughOptions` lost the
  rules' reasons.
- **Weak tests strengthened:** per-tick parity (greedy, capacity 3); the logged decision equals the applied one;
  batch invariance of scores; the TO_TIP mask; capacity in the COLLECT mask.

## Revision 1 (2026-11-27, M4.2 step 1): REST needs energy below 100%

Step 1 (ADR 0026) found that a greedy brain on the nest with a full tank and no food in sight can pick REST forever.
Resting then changes nothing, so the next observation is identical and so is the choice: 3 of 8 validation maps
collected 0 food, with REST chosen 1,200 times out of 1,200. The same network, sampling its options, collected 95%
of the rules' food. REST at full energy is a pure no-op that the rules never choose (rules 2 and 3 both require
energy below 100%), so it is no longer legal. Parity with the rules is unchanged, and the tests still pass.

## Revision 2 (2026-11-27, owner's decision after M4.2 step 1): the brain samples its options

Section 4 said a trained brain acts greedily, always taking the highest-scoring legal option, so that it is pure.
Step 1 (ADR 0026, runs 1–3) showed the cost of that. PPO trains a *stochastic* policy, and the greedy rendering of it
falls into deterministic loops that training only ever left by chance. Two examples: commuting between the nest and
an emptied food spot, and a three-step circuit around the nest. As a result the greedy brain scored 83–90% of the
rules, against about 95% for the same brain sampling its options.

The owner chose (option 1 of 3) that **the learned brain samples**:

- `NetworkPolicy(cfg, weights, sample_seed)` draws each ant's option in proportion to the network's probabilities,
  from a random stream the brain owns and seeds. It never touches the world's stream.
- There is a single sampling function (`network.sample_options`), used both by training (`SamplingPolicy`, which
  also records) and by the evaluated brain. The brain evaluated is therefore exactly the brain trained (tested: same
  weights, seed and map give the same run).
- The evaluation seed is fixed per map: `eval_sample_seed(map, repeat) = 1,000,000 × (1 + repeat) + map`. Every
  reported score can be re-run exactly.
- The `Policy` contract in `behavior/decision.py` now allows this one exception to purity: a learned brain may own a
  seeded stream.
- Explained ants are no longer decided twice. The engine asks the brain to *describe* the decision actually applied
  (`explain`), with the probability of each legal option, so watching an ant draws no random number and changes
  nothing (tested).
- Greedy mode remains available (`sample_seed=None`) and is reported alongside, never as the verdict.

What this means for the comparison: the rules are deterministic apart from the engine's random walk. The learned
brain also randomises *which option* it takes. Both are reproducible from their seeds.

