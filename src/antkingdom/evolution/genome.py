"""The genome: which numbers evolution may set, and how they become a config.

A genome is a short list of numbers, one per gene. A gene names one config field
("colony.return_energy_ratio") and the range it may take. Scoring a genome means
writing its numbers into a base config and running the ordinary simulation, so the
engine knows nothing about evolution.

The line that matters (ADR 0020): a gene may name a *decision* the colony makes,
never a *law of the world*. Otherwise evolution wins by making the world easier
(walking for free, seeing further), which is cheating, not learning. That line is
`BEHAVIOUR_FIELDS`; a gene outside it cannot be constructed.

Genes are also mapped to and from the unit interval [0, 1], so the evolution loop
(M3.3) can mutate every gene by the same kind of step whatever its real range is.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from numpy.random import Generator

from antkingdom.config.models import SimulationConfig

# Every config field a genome may ever touch (ADR 0020). All are choices made by the
# ants or the queen. Widening this set is a recorded decision, and
# tests/test_genome.py pins it so it cannot grow by accident.
BEHAVIOUR_FIELDS = frozenset(
    {
        "colony.return_energy_ratio",
        "colony.explore_persistence",
        "pheromone.follow_threshold",
        "pheromone.cooldown",
        "roles.scout_ratio",
        "roles.soldier_ratio",
        "roles.patrol_radius",
        "danger.alarm_cooldown",
        "danger.avoid_radius",
        "queen.decision_interval",
        "queen.defend_window",
        "queen.conserve_deaths",
        "queen.conserve_energy_ratio",
        "queen.conserve_return_ratio",
        "queen.explore_scout_ratio",
        "queen.defend_soldier_ratio",
    }
)

# Floats are kept to this many decimals: a genome then prints, saves and compares
# exactly, and the smallest range in use (follow_threshold from 0.001) keeps 3 digits.
_DECIMALS = 6


@dataclass(frozen=True)
class Gene:
    """One evolvable config field and the closed range [low, high] it may take.

    integer: the field is a whole number (values are rounded).
    log: steps are multiplicative, for a value that matters by its order of
         magnitude (0.001 -> 0.01 is as big a change as 0.01 -> 0.1).
    """

    path: str
    low: float
    high: float
    integer: bool = False
    log: bool = False

    def __post_init__(self) -> None:
        """Refuse a gene that names physics, or a range that makes no sense."""
        if self.path not in BEHAVIOUR_FIELDS:
            raise ValueError(
                f"'{self.path}' is not a behaviour field: a genome may not touch it (ADR 0020)"
            )
        if not self.low < self.high:
            raise ValueError(f"{self.path}: low ({self.low}) must be below high ({self.high})")
        if self.log and self.low <= 0:
            raise ValueError(f"{self.path}: a log-scale gene needs low > 0, got {self.low}")

    def clean(self, value: float) -> float | int:
        """Clamp a value into the range and give it the gene's type."""
        value = min(max(value, self.low), self.high)
        return round(value) if self.integer else round(float(value), _DECIMALS)

    def to_unit(self, value: float) -> float:
        """Where a value sits in the range: 0.0 at low, 1.0 at high."""
        if self.log:
            return math.log(value / self.low) / math.log(self.high / self.low)
        return (value - self.low) / (self.high - self.low)

    def from_unit(self, unit: float) -> float | int:
        """The value at a position in the range; positions outside [0, 1] are clamped."""
        unit = min(max(unit, 0.0), 1.0)
        if self.log:
            return self.clean(self.low * (self.high / self.low) ** unit)
        return self.clean(self.low + unit * (self.high - self.low))


@dataclass(frozen=True)
class Genome:
    """The values of one candidate colony, in the order of its GenomeSpec's genes.

    Plain immutable data: hashable, so it can be a cache key (M3.2).
    """

    values: tuple[float | int, ...]


@dataclass(frozen=True)
class GenomeSpec:
    """An ordered list of genes: the search space of one evolution experiment."""

    genes: tuple[Gene, ...]

    def __post_init__(self) -> None:
        """A field may appear once only."""
        paths = [g.path for g in self.genes]
        if len(set(paths)) != len(paths):
            raise ValueError(f"a gene is listed twice: {sorted(paths)}")
        if not paths:
            raise ValueError("a genome needs at least one gene")

    def _check(self, genome: Genome) -> None:
        if len(genome.values) != len(self.genes):
            raise ValueError(
                f"genome has {len(genome.values)} values, the spec has {len(self.genes)} genes"
            )
        for gene, value in zip(self.genes, genome.values, strict=True):
            if not gene.low <= value <= gene.high:
                raise ValueError(
                    f"{gene.path} = {value} is outside the gene's range [{gene.low}, {gene.high}]"
                )

    def read(self, cfg: SimulationConfig) -> Genome:
        """The genome a config already holds - e.g. the hand-set values, exactly as written."""
        values = []
        for gene in self.genes:
            section, name = gene.path.split(".")
            values.append(getattr(getattr(cfg, section), name))
        genome = Genome(tuple(values))
        self._check(genome)
        return genome

    def apply(self, genome: Genome, base: SimulationConfig) -> SimulationConfig:
        """`base` with the genome's values written in. Every other field is untouched.

        The result goes through the config validators again, so a genome can never
        produce a config a human could not have written.
        """
        self._check(genome)
        data = base.model_dump()
        for gene, value in zip(self.genes, genome.values, strict=True):
            section, name = gene.path.split(".")
            data[section][name] = value
        return SimulationConfig.model_validate(data)

    def random(self, gen: Generator) -> Genome:
        """A genome drawn uniformly over each gene's (unit-scaled) range."""
        return self.from_unit([float(u) for u in gen.random(len(self.genes))])

    def to_unit(self, genome: Genome) -> list[float]:
        """The genome as positions in [0, 1], one per gene."""
        self._check(genome)
        return [g.to_unit(v) for g, v in zip(self.genes, genome.values, strict=True)]

    def from_unit(self, units: list[float]) -> Genome:
        """A genome from positions in [0, 1] (clamped), one per gene."""
        if len(units) != len(self.genes):
            raise ValueError(f"{len(units)} positions for {len(self.genes)} genes")
        return Genome(tuple(g.from_unit(u) for g, u in zip(self.genes, units, strict=True)))

    def to_dict(self, genome: Genome) -> dict[str, Any]:
        """{field path: value} - for printing and saving as JSON."""
        self._check(genome)
        return {g.path: v for g, v in zip(self.genes, genome.values, strict=True)}

    def from_dict(self, data: dict[str, Any]) -> Genome:
        """The inverse of to_dict; the keys must be exactly this spec's genes."""
        if set(data) != {g.path for g in self.genes}:
            raise ValueError(
                f"expected genes {sorted(g.path for g in self.genes)}, got {sorted(data)}"
            )
        genome = Genome(tuple(data[g.path] for g in self.genes))
        self._check(genome)
        return genome


# The search space of the first experiment (ADR 0020, ADR 0021): a world without
# predators, so only the foraging decisions matter. Ranges are the config validators'
# own where those are bounded; the two unbounded ones are explained in ADR 0020.
E1_GENES = GenomeSpec(
    (
        Gene("colony.return_energy_ratio", 0.0, 1.0),
        Gene("colony.explore_persistence", 0.0, 1.0),
        Gene("pheromone.follow_threshold", 0.001, 1.0, log=True),
        Gene("pheromone.cooldown", 0, 200, integer=True),
        Gene("roles.scout_ratio", 0.0, 1.0),
    )
)
