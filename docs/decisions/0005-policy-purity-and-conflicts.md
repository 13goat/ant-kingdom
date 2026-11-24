# 0005 — Pure policy, engine-owned effects, id-order conflict resolution

- **Status:** decided (M1.3–M1.5)
- **Size:** medium (Claude)

## Context

The tick splits SENSE/DECIDE from ACT (double buffering). Two questions remain:
where does randomness live, and what happens when two ants want the same thing
(e.g. the last unit of food on a cell) in the same tick?

## Decision

1. **The policy is a pure function** `Observation -> Decision`. No RNG, no mutation, no I/O.
   It returns *intent*: an `Action`, a next `Task`, an optional goal, and a memory operation.
2. **All randomness and mutation happen in ACT**, inside the engine, via `Navigator`
   (route/explore steps) and `Colony` (state changes).
3. **Conflicts resolve in ant-id order.** Ants are applied lowest id first. If a later ant's
   `COLLECT` finds the cell empty, it gets nothing and switches back to exploring.
4. **Ants may share cells.** Real ants crowd; blocking would add a second contention rule
   with no experimental value in Phase 1.

## Rationale

- A pure policy is trivially testable (no world, no engine) and is exactly the interface a
  neural network will implement in Phase 4.
- Id order is the simplest deterministic rule and its bias is measurable.

## Consequences

- Low-id ants win contested food slightly more often. **Watch this in Phase 3**: if
  survival correlates with id, switch to a random order drawn from the shared RNG.
- `explore_step` always draws exactly two random numbers regardless of branch, so the
  RNG stream position never depends on terrain — required for save/load equivalence.
