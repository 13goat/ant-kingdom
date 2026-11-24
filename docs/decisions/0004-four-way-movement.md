# 0004 — Ants move in 4 directions

- **Status:** decided (M1.3)
- **Size:** big — recommended by Claude, project owner delegated the call ("plan and build to completion")

## Context

Movement directions shape path geometry, foraging speed, the A* heuristic, and
the RL action space in Phase 4.

## Options

- **A** 4 directions (N, S, E, W).
- **B** 8 directions, diagonal costs the same as straight.
- **C** 8 directions, diagonal costs √2.

## Decision

**A.**

## Rationale

- One tick = one cell = one `energy_per_move`. Time, distance and energy share a unit,
  so "average trip ticks" means the same thing as "average trip distance".
- Matches the 4-connected flood fill already used for reachability (ADR 0002).
- Manhattan distance is an admissible, exact-on-open-ground A* heuristic.
- A small discrete action space (4 moves) is the standard gridworld setup and trains fastest in RL.
- B is physically unfair (√2 distance for the price of 1). C breaks the tick=distance
  equivalence and needs corner-cutting rules.

## Consequences

- Paths look like staircases. That is cosmetic.
- Revisit (new ADR) only if a later phase needs continuous-looking motion.
