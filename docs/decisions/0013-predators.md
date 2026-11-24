# 0013 — Predators: a PREDATORS phase, a safe nest, two draws per move

- **Status:** decided (M2.6)
- **Size:** medium (Claude); "mobile predators" itself was the owner's decision (ADR 0007)

## Decision

1. **New tick phase** between ACT and WORLD: spawn → move → kill. Ants decide from where predators
   stood at SENSE; predators react to where ants ended ACT.
2. **Spawn:** every `spawn_interval` ticks from `first_spawn`, if fewer than `max_predators` live, at a
   random walkable edge cell (one draw from the shared RNG).
3. **Move:** chase the nearest ant within `chase_radius` (Chebyshev; ties by Manhattan distance then
   id) with a greedy step; otherwise a correlated random walk. **Exactly two random numbers per move,
   chasing or not**, so the stream's position never depends on where ants happen to be.
4. **The nest is safe:** predators never step onto nest tiles; ants on the nest cannot be caught.
   Consequently the queen is never attacked directly; PROTECT_QUEEN means "a predator is near the nest".
5. **Kill:** after moving, a predator catches the lowest-id ant on its cell — one per predator per tick.
   Cause `predation`; carried food drops on the cell (conservation holds).
6. **Combat:** a soldier's ATTACK hits a predator on or adjacent to its cell for `soldier_damage`;
   at zero health the predator dies (`PREDATOR_KILLED`).
7. **Fleeing:** an ant (not on the nest) that sees a predator runs home and raises DANGER at the
   predator's cell, at most once per `alarm_cooldown` ticks. Ants hearing DANGER within `avoid_radius`
   of that cell also go home. Soldiers go *towards* it.

## Rationale

- A safe nest keeps runs from ending on a single unlucky predator walk into the queen, which would make
  outcomes dominated by chance rather than colony behaviour.
- Greedy chase (not A\*) keeps predators simple and lets walls offer real cover.

## Consequences

- Predators, alarm cooldowns and counters are in the snapshot, and in the hash when danger is on.
- Metrics: `deaths_predation`, `predators_alive`, `predators_killed`, `alarms_sent`.
