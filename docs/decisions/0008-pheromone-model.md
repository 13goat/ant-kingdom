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
  on every later step home they lay `deposit × (1 − steps / trail_length)`. A cell keeps the
  **strongest recent deposit** — deposits refresh, they never add up (revision 1, below).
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

- Default parameters: deposit 1.0, trail_length 40, evaporation 0.02 (half-life ≈ 34 ticks),
  threshold 0.05, cooldown 20. They are experiment parameters in config, not tuned for a result.
- Metrics: `trail_total`, `trail_deposited`, `trail_follow_steps`, `pheromone_efficiency`
  (food collected per unit of trail laid).

## Revision 1 — refresh, don't accumulate (M2.4)

**Evidence.** The first implementation added deposits and capped at `max_level = 10`. Reading ant 7's
decision log (`antkingdom explain --ant 7`) showed `trail here 9.8  uphill None` in the *middle* of a
path: dozens of returning ants had pushed every cell of a busy path to the cap, the gradient became
flat, and followers concluded they had reached a stale peak and gave up half-way.

**Change.** `World.refresh_trail` raises a cell to `max(current, deposit)`. The `max_level`
parameter was removed: with refresh semantics no cell can exceed `deposit`.

**Trade-off.** Classic ant-colony optimisation lets busy paths grow stronger (reinforcement). Here
busy paths are *fresher* (refreshed more often, so slower to evaporate) but not stronger. Since our
followers climb the gradient deterministically rather than choosing paths by strength, preserving
the gradient is what matters.