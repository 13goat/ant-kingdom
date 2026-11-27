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
| `REST` | on the nest | recover energy (rules 2, 3) |

The network decides *what to do*. *How to walk* stays with A\* and the correlated random walk, because the baseline
uses them too. Walking is then not part of the comparison, which measures the quality of decisions only.

**Parity (tested).** Every rule decision in world E1 maps to one legal option, and compiling that option rebuilds the
same decision. The one exception is the task after `DEPOSIT`: the rules plan RESTING there when energy is low,
whereas the option set leaves that choice to the next tick. Routing the rules through the options
(`RulesThroughOptions`) reproduces the rule-based run **bit for bit**: 1,200 ticks at full size with both
`evolved.toml` and `default.toml`, and several small worlds. The vocabulary can therefore express the baseline exactly.
A learned policy that loses has lost on its choices, not on its options.

### 2. Masks, and the engine refuses what the world does not allow

An option is legal only where the rules could do the same thing. While writing the masks I found two holes in the
engine that the rules had never touched: `colony.rest()` and `colony.deposit()` do not check that the ant is on the
nest. A learned policy would find them quickly, by resting in the field or depositing far from home. The masks forbid
both. The engine now also raises `ValueError` for REST or DEPOSIT off the nest, so no future brain can use them either.
The rules never ask for either action off the nest, and every earlier pinned hash still matches.

`FOLLOW_TRAIL` cannot teleport: `colony.move` already rejects any step that is not to an adjacent walkable cell.

### 3. Features: 28 numbers, from the Observation only, egocentric, bounded, versioned

- **What they contain:** energy, health, load, on-nest, food underfoot, and the current task (one-hot). Food in sight,
  remembered food, home and the heeded tip are given as *relative* dx, dy and Manhattan distance. Trail strength here,
  whether the trail rises, and `energy_spare` (steps the energy allows minus steps home) complete the list.
- **Only Observation data:** every feature is a fixed function of the Observation and the config, so the network knows
  nothing the rules did not. `energy_spare` is derived from energy and home distance and is there to make learning
  easier. It adds no new information.
- **Egocentric:** shifting the ant and everything it knows by the same offset gives the same vector (tested).
  "Food three cells east" means the same thing anywhere on the map.
- **Bounded:** every value is in [-1, 1] (tested along runs). Each feature becomes non-zero at some point in a
  900-tick run.
- **No clock.** The rules do not know the tick. A policy that does could learn to stop resting near the end of an
  episode, which raises the 1,200-tick score without being better foraging.
- **Versioned:** a saved network records the feature version, the feature names and the option names. It refuses to
  load against a different list.

### 4. The network: NumPy to run, PyTorch to train

- A multilayer perceptron: 28 → 64 → 64 → 9, tanh, about 6,600 numbers. The last layer starts near zero, so every
  legal option begins with almost the same score.
- **Running a trained brain needs NumPy only** (`learning/network.py`, float64). The simulation, the viewer, the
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

- NumPy evaluation: same weights, same machine → same run, bit for bit (tested).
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
| Rules | 2.94 | 1,375 | 200 |
| Rules through options | 3.75 | 1,375 | 200 |
| Untrained network 28-64-64-9 | 3.04 | 0 | 200 |
| Untrained network 28-128-128-9 | 3.79 | 0 | **0** |

- **Cost:** a network episode costs about the same as a rule episode, roughly 10,000 episodes an hour on 10 cores.
- **Untrained, greedy:** the networks collect nothing. The wider one never chose to rest, and every ant starved by about
  tick 770. Training must therefore explore (sample options), and the starvation trap that Phase 3 found in short
  episodes is real for a learned brain too.

## Consequences

- M4.2 can train against a fixed interface: features (version 1), 9 options, NumPy weights.
- The ceiling check of M4.2 (imitating the rules) is meaningful: the option set is known to express the baseline exactly.
- Only workers in world E1 are covered. `OptionSet` refuses configs with predators, the queen, scouts or soldiers.
- Tests: 357 → 397 with PyTorch installed. Without it, the two PyTorch tests are skipped and the rest pass.
