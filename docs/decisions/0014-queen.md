# 0014 — The queen sets priorities, never individual moves

- **Status:** decided (M2.7)
- **Size:** medium (Claude) — follows the project brief: "the queen should not directly control every movement"

## Decision

Every `decision_interval` ticks (in the WORLD phase) the queen picks the first priority whose
condition holds:

| Condition | Priority | Effect |
|---|---|---|
| any ant saw a predator within `defend_window` ticks | DEFEND | soldier target → `defend_soldier_ratio`; PROTECT_QUEEN to everyone if a predator is within `guard_radius` of the nest |
| ≥ `conserve_deaths` deaths since the last decision, or mean energy < `conserve_energy_ratio` | CONSERVE | workers head home at `conserve_return_ratio` of max energy; RETURN_HOME to everyone on entering CONSERVE |
| no living ant remembers any food | EXPLORE | scout target → `explore_scout_ratio` |
| otherwise | GATHER | the configured ratios |

Her only levers: role targets (applied to ants on the nest), the energy threshold (passed to ants in
their Observation), and colony-wide messages (sent from the nest with a radius covering the map).

## `priority_compliance`

Share of living ants doing what the current priority asks:
GATHER — workers heading to food or carrying it · EXPLORE — scouts, plus workers exploring ·
DEFEND — soldiers fighting or within `guard_radius` of the nest · CONSERVE — ants resting or heading home.

## Consequences

- The queen's state (priority, threshold override, death counter, ticks per priority) is in the
  snapshot, and in the hash when the queen is on.
- `queen_priority` is logged as a code (1 GATHER, 2 EXPLORE, 3 DEFEND, 4 CONSERVE); 0 when off.
- Known simplification: DEFEND recruits soldiers only from ants that happen to be home.
