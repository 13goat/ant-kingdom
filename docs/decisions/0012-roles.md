# 0012 — Roles: scouts and soldiers, dealt by id

- **Status:** decided (M2.5)
- **Size:** medium (Claude)

## Decision

| Role | Does | Never |
|---|---|---|
| worker | Phase 1 + Phase 2 foraging, flees predators | — |
| scout | explores; sees further (`scout_perception_radius`); announces newly seen food sites with a long-range FOOD_FOUND (`scout_signal_radius`) and keeps exploring | carries food, follows trail |
| soldier | patrols within `patrol_radius` of the nest; chases visible predators; attacks when adjacent and calls NEED_HELP; answers DANGER / NEED_HELP / PROTECT_QUEEN | forages |

- **Dealing:** counts are `round(n × ratio)`. Scouts take the centres of evenly spaced slices of the
  id range (`even_picks`); soldiers are then spread the same way over the remaining workers.
  No random numbers are drawn, so the random stream is identical for any ratio.
  (The spec's draft said "Bresenham"; the implemented even-slice rule has the same intent — spread
  roles across ids so no role is concentrated where id-order tie-breaks favour it, ADR 0005.)
- **Changing roles:** only the queen does it, only for ants standing on the nest with nothing in hand.
  Surplus scouts/soldiers revert to workers first (highest id first), then deficits are filled from
  eligible workers (lowest id first).
- **Scout "new site":** a seen food cell counts as new when the scout remembers nothing, or it lies
  more than `scout_perception_radius` (Manhattan) from what it last announced.
- New `Task` values: `GUARDING`, `FIGHTING` (appended, so existing values are unchanged).

## Consequences

- With both ratios 0 and the queen off, no ant changes role and the v1.1.0 hash is reproduced
  (`tests/test_phase1_parity.py`).
- Messages can now carry their own radius (scouts, the queen); default-radius messages hash exactly
  as in v1.1.0.
