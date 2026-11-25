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

## Revision 1 — calls persist until done (independent review, v1.2.0)

**Problem.** Messages live one tick, and nothing remembered a heeded DANGER / NEED_HELP /
PROTECT_QUEEN / RETURN_HOME. A soldier "answering" a call took one step towards it; a warned or
recalled worker took one step home, then went back to what it was doing. The reviewer measured
182 of 208 call responses lasting a single tick. That did not match the pre-registered design
("soldiers go to the spot", "ants go home") and would have weakened what H5 and H7 test.

**Change.** A heeded call becomes the ant's errand (`Ant.call_kind`, `Ant.call_target`), passed to the
policy in the Observation until it is done: workers and scouts are done on reaching the nest
(RETURN_HOME: once resting or at full energy), soldiers on reaching the spot (within one cell).
A tired soldier abandons its errand. Errands are in the snapshot, and in the hash when danger or the
queen is on.

**Effect on the experiment.** The first full E1–E3 run was in progress when the review arrived. It was
stopped **before any result was written or read** (the script writes only at the end), so the fix
was decided without knowledge of the outcome. The pre-registered design, parameters and decision rule
are unchanged; this change makes the implementation match them.
