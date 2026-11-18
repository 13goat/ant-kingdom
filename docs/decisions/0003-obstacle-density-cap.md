# 0003 — Obstacle density is capped at 0.35

- **Status:** decided (M1.2)
- **Size:** big (decided by the project owner)

## Context

While verifying the M1.2 lesson, reachable floor was measured against wall density
(100×100 world, 10 seeds per density):

| walls | reachable floor, mean (worst) |
|------:|------------------------------:|
| 0.30  | 97.7% (96.9%) |
| 0.35  | 93.0% (88.0%) |
| 0.38  | 82.6% (64.9%) |
| 0.40  | 52.6% (40.7%) |
| 0.42  | 30.9% (13.1%) |
| 0.45  | 13.7% (1.7%)  |

This is **percolation**: near ~0.41 (the theoretical threshold for a 4-connected
grid) the map stops being one landmass and breaks into islands. Because ADR 0002
places food only on reachable cells, a shattered map squeezes all food into a
pocket around the nest. Ants then collect faster — not because they are smarter,
but because the map broke. The previous cap of 0.6 allowed this silently.

## Options

- **A** Keep 0.6.
- **B** Lower the cap to 0.35.
- **C** Keep 0.6 but reject generated worlds with < 80% reachable floor.

## Decision

**B.**

## Rationale

- The bound lives in config, visible and validated at load time (fail fast).
- Every seed behaves the same way; C would make one experiment fail at random
  across seeds near the threshold.
- Phases 1–4 have no need for fragmented worlds.

## Consequences

- `WorldConfig.obstacle_density` has `le=0.35`; 0.36 is rejected (tested).
- World tests now exercise the cap value (0.35) rather than 0.4–0.6.
- To study fragmented worlds later, reopen the cap in a new ADR that supersedes this one.
