# 0002 — Food is placed only on cells reachable from the nest

- **Status:** decided (M1.2)
- **Size:** small-to-medium (Claude decided; documented because it affects experiment validity)

## Context

Obstacles are scattered at random. At higher densities some floor is sealed off
by walls. If food lands there, no ant can ever collect it, and "food collected"
starts measuring map luck instead of colony behaviour.

## Options

- **(a)** Place food anywhere; accept unreachable food.
- **(b)** Carve paths through walls until everything connects.
- **(c)** Place food only on cells a flood fill from the nest can reach.

## Decision

**(c).**

## Rationale

- (a) corrupts the main metric.
- (b) changes the obstacle density away from what the config asked for, so the
  config would no longer describe the world it produced.
- (c) keeps obstacle density exact and guarantees every unit of food is
  collectable. Sealed-off floor still exists; it is simply empty.

## Consequences

- Every generated world has all its food reachable. On its own that is not enough:
  past the percolation threshold the reachable area collapses and food piles up
  near the nest — see ADR 0003, which caps density at 0.35 for that reason.
- Tests check reachability against an independent flood fill over 20 seeds.
- If food regrowth is added later, it must respect the same rule.
- Food clusters prefer cells at least `max(5, min(width, height) // 5)` away from
  the nest, relaxed on maps too small or crowded to satisfy it.
