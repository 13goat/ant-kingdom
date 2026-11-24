# 0008 — Pheromone model: a fading food trail that points at food

- **Status:** decided (M2.1–M2.2)
- **Size:** medium (Claude)

## Context

Phase 1 ants share nothing: each finds food alone. Pheromone (stigmergy) lets ants share
information through the environment. The design must be simple, deterministic, measurable, and
must not disturb Phase 1 when switched off.

## Decision

- **One layer**, `World.trail` (float32, `[y, x]`).
- **Who lays:** only ants carrying food. On a successful pickup they lay `deposit` on the food cell;
  on every later step home they lay `deposit × (1 − steps / trail_length)`. Values add and are capped
  at `max_level`.
- **Why fade with distance from food:** the trail becomes a gradient that rises *towards food*.
  Ants already know the way home (A\*), so a "to nest" gradient would carry no information.
- **Evaporation:** every tick each cell is multiplied by `1 − evaporation`; values below
  `follow_threshold × 0.1` are set to zero so decayed residue does not linger invisibly.
- **Who follows:** an ant with no food in sight, no memory and no message, not on cooldown.
  It steps to the strongest neighbour that is ≥ `follow_threshold` and stronger than its own cell
  (ties: E, W, S, N). Deterministic — no random draw.
- **Dead ends:** standing on a peak (≥ threshold, nothing uphill) with no food means the source is
  gone; the ant ignores trail for `cooldown` ticks and explores.
- **Priority in the policy:** visible food > own memory > message > trail > explore.

## Alternatives rejected

| Alternative | Why not |
|---|---|
| Two layers (to-food and to-nest), classic ACO | The to-nest layer duplicates what A\* already provides |
| Probabilistic following (weighted by trail) | Would consume random numbers and make the effect harder to attribute |
| Diffusion each tick | More parameters, slower, not needed to test the research question |

## Consequences

- Default parameters: deposit 1.0, trail_length 40, max 10, evaporation 0.02 (half-life ≈ 34 ticks),
  threshold 0.05, cooldown 20. They are experiment parameters in config, not tuned for a result.
- Metrics: `trail_total`, `trail_deposited`, `trail_follow_steps`, `pheromone_efficiency`
  (food collected per unit of trail laid).
