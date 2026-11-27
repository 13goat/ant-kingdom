# 0024 — Phase 4 scope: a learned worker brain, PyTorch with our own algorithm

- **Status:** decided — chosen by the owner on 2026-11-27 (two questions, first option of three in each).
- **Size:** big (direction of the project, first heavy dependency).

## Context

v1.4.0 gave the project its first learned result: evolution tuned five numbers inside the hand-written rules.
The rules themselves — a fixed priority list of 13 cases in `RuleBasedPolicy._worker` — are still mine.
ADR 0019 set Phase 4 as reinforcement learning. Two things had to be chosen before any design work.

Measured before asking: one 1,200-tick episode of 200 ants takes 2.7 s on one core (about 89,000 ant
decisions per second), so thousands of training episodes per hour are affordable on 10 cores.

## Question 1 — what does RL learn?

| | What | Trade-off |
|---|---|---|
| **A (chosen)** | The worker's brain. One policy network shared by all 200 ants picks a high-level action (explore, go to food, follow trail, go home, rest). Movement still uses A\*. | Compared directly with `configs/evolved.toml` on the Phase 3 metric. Hard: 200 agents share one reward, and the baseline is strong. A tie or a loss is a possible, reportable result |
| B | One ant in a small world learns to step up/down/left/right to food and back | Certain to learn and easiest to explain. Cannot be compared with the colony, so it cannot answer "is RL better than rules?" |
| C | A colony-level controller (the queen) changes behaviour settings every N ticks | Closest to evolution (fixed vs state-dependent settings), single agent. In a world without predators the situation hardly changes, so there may be nothing to learn |

## Question 2 — which tools?

| | What | Trade-off |
|---|---|---|
| **A (chosen)** | PyTorch (CPU) plus our own algorithm in one readable file | The field's real tool; autograd removes hand-derived gradient bugs; a 200-ants-one-policy training loop is written directly. Reproducibility must be controlled (seeds, one thread) |
| B | NumPy only, gradients by hand | No dependency, bit-exact by construction. Small policies only, and no practice with real tools |
| C | Gymnasium + Stable-Baselines3 | Fastest to a working agent. The algorithm is a black box, hard to debug, and a poor fit for many ants sharing one policy |

## Decision

Question 1: A. Question 2: A. Option B of question 1 is kept as a development step (M4.2), not as the result:
an algorithm that cannot solve the one-ant task is broken, and it is cheaper to learn that there.

## Consequences

- The engine's contract stays: a policy maps `Observation → Decision` and is pure. A trained network acts
  greedily (highest-scoring action) when evaluated, so it is deterministic. Sampling happens only in
  training, from the trainer's own random stream.
- PyTorch is an optional dependency (`antkingdom[rl]`), imported only inside a new package. The simulation,
  the viewer and every earlier result run without it. An architecture test enforces this.
- The baseline to beat is `configs/evolved.toml`; the hand-set `default.toml` is the second reference.
- The metric is Phase 3's: food collected in a 1,200-tick episode in world E1 (ADR 0021). The *training
  reward* is a separate design choice (ADR 0026).
- New seeds: training 211–300, validation 311–400, test 431–500 (touched once, after pre-registration).
  Seeds 201–210, 301–310 and 401–430 were used by Phase 3 and are not reused for a verdict.
- Spec: `docs/Learn/Spec/PHASE4.md`. Release: v1.5.0.
