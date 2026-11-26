# 0020 — Genome: allowed genes, ranges, and the behaviour/physics line

- **Status:** decided (M3.1, 2026-11-26).
- **Size:** medium (Claude) — implements the principle the owner approved in ADR 0019 and PHASE3 §5.
  The gene set follows from the owner's choice of environment E1 (ADR 0021).

## Decision

A **genome** is an ordered tuple of numbers, one per **gene**. A gene names one config field and a closed range.
Scoring a genome = writing its values into a base config (`GenomeSpec.apply`) and running the ordinary simulation.
The engine is not changed and does not know evolution exists. Code: `src/antkingdom/evolution/genome.py`.

### The line: decisions may evolve, laws of the world may not

A gene can be built only for a field in `BEHAVIOUR_FIELDS` — 16 fields, each a choice made by the ants or the queen:

| Section | Fields |
|---|---|
| colony | `return_energy_ratio`, `explore_persistence` |
| pheromone | `follow_threshold`, `cooldown` |
| roles | `scout_ratio`, `soldier_ratio`, `patrol_radius` |
| danger | `alarm_cooldown`, `avoid_radius` |
| queen | `decision_interval`, `defend_window`, `conserve_deaths`, `conserve_energy_ratio`, `conserve_return_ratio`, `explore_scout_ratio`, `defend_soldier_ratio` |

Everything else is physics: energy costs and gains, perception and signal radii, carrying capacity, population,
pheromone deposit / trail length / evaporation, every predator setting, the map, the engine, the seed.
Without the line, evolution would "win" by making the world easier (walk for free, see further).

Enforced three ways: `Gene(...)` raises for any other field; `tests/test_genome.py` repeats the allowlist, so
widening it means editing two places on purpose; and a test checks `apply` changes the genes' fields and nothing else.
`apply` re-runs the config validators, so a genome cannot produce a config a person could not have written.

### The genes of the first experiment (`E1_GENES`, 5 genes)

Environment E1 has no predators and no queen, so soldier, danger and queen fields can have no effect and are left out
(a gene with no effect only adds noise to the search).

| Gene | Hand-set (v1.3.0) | Range | Scale | Why this range |
|---|---|---|---|---|
| `colony.return_energy_ratio` | 0.30 | 0 – 1 | linear | the config validator's own range |
| `colony.explore_persistence` | 0.85 | 0 – 1 | linear | validator's range |
| `pheromone.follow_threshold` | 0.05 | 0.001 – 1 | **log** | validator only says > 0. A fresh trail is 1.0 at the food (`deposit`), so 1 = "never follow"; at 2%/tick evaporation 0.001 = "follow a trail ~340 ticks old" |
| `pheromone.cooldown` | 20 | 0 – 200 | linear, integer | validator only says ≥ 0. 200 ticks ≈ one trip across the map and back |
| `roles.scout_ratio` | 0.0 | 0 – 1 | linear | validator's range. Scouts see further but never carry food, so this is a real trade-off |

Ranges are deliberately **not** narrowed around the hand-set values: narrowing would hand the search my own guess.
The corners are bad colonies (see below) and it is the search's job to leave them.

### Representation

- Values are stored as real config values, so the hand-set genome is read from the config exactly, and
  `apply(read(cfg), cfg) == cfg`.
- Each gene also maps to and from the unit interval [0, 1] (`to_unit` / `from_unit`). Mutation (M3.3) will step in
  unit space, so one step size means the same for every gene. `follow_threshold` is log-scaled: it matters by order
  of magnitude.
- Floats are rounded to 6 decimals, so a genome prints, saves (JSON) and compares exactly. `Genome` is frozen and
  hashable, ready to be a cache key (M3.2).
- Random genomes are drawn from a `Generator` passed in by the caller. Evolution will own its own `RandomSource`;
  a test checks drawing genomes does not move a simulation's stream.

## Checked

- Hand-set genome → config equal to `configs/default.toml`; 1,000 ticks at seed 42 give `00993c1fd16394a0`,
  the hash pinned since v1.1.0.
- Every corner of the range and random genomes run with `check_invariants` on.
- Probe (full default world, seed 131, 2,000 ticks; a look, not an experiment): hand-set 2,000 food; all genes at
  their minimum 893 food and every ant dead by tick 782; `scout_ratio = 1` or `return_energy_ratio = 1` → 0 food.
  So the space contains clearly worse colonies in every direction — there is something to learn.

## Consequences and notes

- `follow_threshold` is also used by the engine as the floor below which a trail cell is zeroed
  (`0.1 × follow_threshold`). A trail that weak is already ignored by every ant, and deposits keep the maximum
  rather than adding up, so this cannot change behaviour.
- Found by the probe and passed on to ADR 0021: `return_energy_ratio = 0` (never go home to rest) collected 1,244 food
  before the colony starved at tick ~786. If an episode is shorter than one energy lifetime
  (100 / 0.15 ≈ 667 moves, plus 100 ticks of starvation), "never rest" costs nothing inside the episode and
  evolution will learn it. The episode length chosen in M3.2 must be longer than that.
- The predators + queen environment (E2, later) will use a larger `GenomeSpec` from the same allowlist; no code change.
