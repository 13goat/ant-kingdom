# 0001 — Grid indexing convention

- **Status:** decided (M1.2)
- **Size:** small (Claude decided)

## Context

NumPy arrays are indexed row-first: `array[row, column]`. People say coordinates
column-first: "x = 30, y = 20". Mixing the two mirrors the map, and ants appear
to walk through walls. This is one of the most common bugs in grid simulations.

## Decision

- Arrays are always indexed **`[y, x]`** (row, column).
- Every public method takes **`(x, y)`**, the human order.
- The conversion happens **only inside `world/grid.py`**. No other file indexes
  `terrain` or `food` directly with a coordinate pair it received from elsewhere.

## Consequences

- `world.terrain.shape == (height, width)` — rows first. Tests assert this.
- Reading code: any `[something, something]` on a world array means `[y, x]`.
- If another module ever needs raw array access, it must go through `World`
  methods or follow this ADR explicitly.
