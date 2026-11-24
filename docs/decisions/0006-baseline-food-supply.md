# 0006 — Baseline food supply raised to 2,000 units

- **Status:** decided (M1.5)
- **Size:** medium (Claude) — changes a number in the frozen Spec's example config

## Context

The Phase 1 spec's example config had 5 clusters × 40 = 200 food units for 200 ants.
In the first end-to-end run, 200 ants collected over 1,500 units within 2,000 ticks.
With only 200 units, food would be gone in a few hundred ticks and the remaining
~9,500 ticks of a 10,000-tick benchmark would measure nothing but idle wandering.

## Decision

`food_per_cluster = 400` (2,000 units total) in `configs/default.toml`.
Cluster count, world size and population are unchanged.

## Rationale

The benchmark must keep the colony foraging for a meaningful fraction of the run,
otherwise `food_collected` and `avg_trip_ticks` are dominated by an empty map.

## Consequences

- Food still runs out within 10,000 ticks; the run then shows exploration of an empty map.
  That end-phase is visible in the metrics time series and is noted in the report.
- Phase 6 (food consumption, regrowth) will revisit supply as a dynamic quantity.
