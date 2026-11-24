# Ant Kingdom AI Sandbox — Phase 1 Technical Report

**Release:** v1.0.0 · **Scope:** Phase 1 of 10 · **Status:** see [WIP.md](WIP.md)

> Written for: the project owner, and anyone continuing the work. It explains what was built,
> how and why, how it was verified, what the first experiment found, and what is known to be limited.

---

## Abstract

We built a deterministic, agent-based 2D simulation of an ant colony intended as a test bed for
AI/ML experiments. 200 rule-based worker ants forage on a 100×100 grid, navigate with A*, remember
food locations, spend and recover energy, and can starve. Every run is bit-for-bit reproducible
from its seed, can be paused, saved and resumed with an identical future, and explains individual
ants' decisions in plain language. A five-seed baseline comparing A* against a greedy navigation
baseline shows A* halves the time to collect half the food (960 vs 1,810 ticks) and eliminates
starvation (0 vs 108 deaths per run on average), with large map-to-map variance for greedy that a
single-seed test would have hidden.

---

## 1. Objectives

From the frozen [Phase 1 specification](../Learn/Spec/PHASE1.md):

1. A minimal but complete foraging colony: spawn, search, avoid walls, pick up, return, deposit,
   spend energy, rest, die.
2. Rule-based behaviour only — a measurable baseline for later learning methods.
3. Reproducibility (seed → identical run), save/load, headless and graphical modes.
4. Explainability: for chosen ants, record perception, remembered target, action and reason.
5. Performance: ≥ 200 ants on 100×100, 10,000 headless ticks in < 60 s.

## 2. Method — how the work was run

### 2.1 Process

Each milestone followed **Plan → Implement → Test → Fix → Record** ([PLAN.md](PLAN.md) §3):

| Step | Practice |
|------|----------|
| Plan | Design choices with real alternatives were written as ADRs ([docs/decisions/](../decisions/)) |
| Implement | Code and tests written together; tests define behaviour, not the reverse |
| Test | `uv run pytest` + `uv run ruff check .` before every commit |
| Fix | Failures diagnosed to root cause; notable ones logged in [WORKLOG.md](WORKLOG.md) |
| Record | WIP, WORKLOG and commit after each milestone |

After the last milestone: **independent review** by a separate agent with no prior context,
**acceptance** against the 11 specification criteria with recorded evidence, then **deployment**.

### 2.2 Tooling

| Purpose | Tool |
|---------|------|
| Python / environment / lockfile | Python 3.12, `uv` (`uv.lock` pins every dependency version) |
| Configuration | Pydantic v2 models, TOML files (strict: every field must be present) |
| Numerics | NumPy (grid layers, vectorised rendering) |
| Graphics | pygame-ce |
| Tests / lint | pytest, ruff |
| Packaging / install | `uv build` (wheel), `uv tool install` |

## 3. Architecture

### 3.1 Layers

```
            cli.py  ─────────────────────────────── wires everything
               │
   render/  persistence/  metrics/  eventlog/       adapters (outside world)
               │
             core/   engine · rng · protocols        the clock and the ports
               │
   behavior/  perception · policy · navigator        what ants see, decide, and how they move
               │
   entities/  Ant · Colony                           ant state; the only place it is mutated
   pathfinding/  A* · PathCache                      routes; knows the world, not ants
               │
             world/  grid (2 layers) · generator     terrain and food; knows nothing of ants
               │
            config/  Pydantic models · loader        knows nothing of the project
```

Arrows point one way. The rule is executable: `tests/test_architecture.py` parses every import and
fails if a layer imports one it is not allowed to (e.g. `world/` importing `entities/`), if pygame
appears outside `render/`, if randomness is used outside `core/rng.py`, or if simulation logic
reads the wall clock.

### 3.2 The tick

```
SENSE    every living worker builds an Observation from the unchanged world   (read-only)
DECIDE   the Policy maps Observation -> Decision                              (pure function)
ACT      decisions applied in ant-id order: move / collect / deposit / rest   (only mutation point)
WORLD    ageing, starvation, deaths; colony collapse ends the run
COLLECT  metrics sample every `sample_interval` ticks
tick += 1
```

Separating SENSE/DECIDE from ACT (double buffering) means no ant benefits from being processed
first when choosing. Remaining contention — two ants reaching for the last unit on a cell — is
resolved by id order in ACT ([ADR 0005](../decisions/0005-policy-purity-and-conflicts.md)).

### 3.3 The decision interface

The policy is a **pure function**: no randomness, no mutation, no I/O. It returns intent — an
action, the next task, an optional goal, and a memory operation — plus human-readable reasons when
asked. All randomness lives in `Navigator` (exploration steps) and all mutation in `Colony`.

This is the seam Phase 4 will use: a neural-network policy only has to implement
`decide(Observation) -> Decision`. Nothing else changes.

The rule-based worker policy evaluates ten rules in priority order (deposit, keep resting,
low-energy return, full-load return, collect, partial-load return, go to visible food, forget an
empty remembered spot, go to remembered food, explore). The "forget an empty remembered spot" rule
exists specifically to prevent the classic deadlock where an ant waits forever at depleted food.

### 3.4 Determinism

Reproducibility is treated as an architectural constraint, not a feature:

| Threat | Defence |
|--------|---------|
| Multiple / global RNGs | One `RandomSource` (PCG64) owned by the engine; a test bans `random` / `np.random` elsewhere |
| RNG draws that depend on data | `explore_step` always draws exactly two numbers, whichever branch runs |
| Iteration order | Ants processed in id order; A* breaks ties on (f, h, y, x) with a fixed neighbour order |
| Hidden state | `state_hash()` covers tick, seed, RNG state, both world layers, every ant field and the colony counters |
| Save/load drift | Snapshots carry the RNG state, every ant's path and index, and the visited mask; resume is tested to reproduce the uninterrupted run's hash |

### 3.5 World generation

Five ordered steps: random walls at the configured density; a cleared radius around the nest; a 3×3
nest; a flood fill from the nest; food clusters placed **only on reachable cells**
([ADR 0002](../decisions/0002-food-only-on-reachable-cells.md)). Wall density is capped at 0.35,
below the measured percolation threshold (~0.41), above which the map shatters and food collapses
onto the nest ([ADR 0003](../decisions/0003-obstacle-density-cap.md)).

### 3.6 Key decisions

| ADR | Decision |
|-----|----------|
| [0001](../decisions/0001-grid-indexing.md) | Arrays indexed `[y, x]`; public methods take `(x, y)` |
| [0002](../decisions/0002-food-only-on-reachable-cells.md) | Food only on cells reachable from the nest |
| [0003](../decisions/0003-obstacle-density-cap.md) | Wall density ≤ 0.35 (percolation threshold) — owner's decision |
| [0004](../decisions/0004-four-way-movement.md) | 4-way movement |
| [0005](../decisions/0005-policy-purity-and-conflicts.md) | Pure policy, engine-owned effects, id-order conflicts |
| [0006](../decisions/0006-baseline-food-supply.md) | 2,000 food units in the baseline config |
| (M1.1 lesson §6) | Config files must state every field — owner's decision |

## 4. Verification

<!-- filled in after review and acceptance -->

## 5. Experiment: does A* matter?

<!-- filled in from runs/baseline -->

## 6. Limitations

<!-- filled in at release -->

## 7. Reproducing this report

<!-- filled in at release -->
