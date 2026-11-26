"""M3.1: a genome is a set of allowed behaviour settings (ADR 0020)."""

from __future__ import annotations

import dataclasses

import pytest
from pydantic import BaseModel

from antkingdom.config import SimulationConfig, load_config
from antkingdom.core.engine import Simulation
from antkingdom.core.rng import RandomSource
from antkingdom.evolution import BEHAVIOUR_FIELDS, E1_GENES, Gene, Genome, GenomeSpec
from helpers import make_config

# The allowlist, written out a second time on purpose: widening what evolution may
# touch has to be done in two places and so cannot happen by accident (ADR 0020).
PINNED_BEHAVIOUR_FIELDS = {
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

# A sample of the laws of the world. None may ever become a gene.
PHYSICS = [
    "colony.energy_per_move",
    "colony.energy_rest_gain",
    "colony.perception_radius",
    "colony.carry_capacity",
    "colony.initial_workers",
    "pheromone.evaporation",
    "pheromone.deposit",
    "signals.radius",
    "roles.scout_perception_radius",
    "danger.max_predators",
    "danger.predator_health",
    "danger.soldier_damage",
    "world.food_per_cluster",
    "world.obstacle_density",
    "engine.max_ticks",
    "seed",
]


def all_config_fields() -> set[str]:
    """Every "section.field" path of SimulationConfig."""
    paths = set()
    for section, field in SimulationConfig.model_fields.items():
        model = field.annotation
        if isinstance(model, type) and issubclass(model, BaseModel):
            paths |= {f"{section}.{name}" for name in model.model_fields}
    return paths


@pytest.fixture(scope="module")
def default() -> SimulationConfig:
    return load_config("configs/default.toml")


# ------------------------------------------------------------- the allowlist


def test_allowlist_is_pinned() -> None:
    assert set(BEHAVIOUR_FIELDS) == PINNED_BEHAVIOUR_FIELDS


def test_allowlist_names_real_config_fields() -> None:
    assert all_config_fields() >= BEHAVIOUR_FIELDS


@pytest.mark.parametrize("path", PHYSICS)
def test_a_gene_cannot_name_physics(path: str) -> None:
    assert path not in BEHAVIOUR_FIELDS
    with pytest.raises(ValueError, match="not a behaviour field"):
        Gene(path, 0.0, 1.0)


def test_e1_genes_stay_inside_the_config_validators(default: SimulationConfig) -> None:
    """Each end of every gene's range, and all ends at once, make a valid config."""
    for unit in (0.0, 1.0):
        for i in range(len(E1_GENES.genes)):
            units = E1_GENES.to_unit(E1_GENES.read(default))
            units[i] = unit
            E1_GENES.apply(E1_GENES.from_unit(units), default)
        E1_GENES.apply(E1_GENES.from_unit([unit] * len(E1_GENES.genes)), default)


# ----------------------------------------------------------- genome <-> config


def test_hand_set_genome_is_the_shipped_config(default: SimulationConfig) -> None:
    hand = E1_GENES.read(default)
    assert E1_GENES.to_dict(hand) == {
        "colony.return_energy_ratio": 0.30,
        "colony.explore_persistence": 0.85,
        "pheromone.follow_threshold": 0.05,
        "pheromone.cooldown": 20,
        "roles.scout_ratio": 0.0,
    }
    assert E1_GENES.apply(hand, default) == default


def test_hand_set_genome_reproduces_the_published_hash(default: SimulationConfig) -> None:
    """M3.1's acceptance line: going through a genome changes nothing, bit for bit.

    00993c1fd16394a0 is the v1.1.0 hash of configs/default.toml (seed 42, 1,000 ticks),
    pinned in tests/test_phase1_parity.py.
    """
    sim = Simulation(E1_GENES.apply(E1_GENES.read(default), default))
    sim.run(1000)
    assert sim.state_hash() == "00993c1fd16394a0"


def test_apply_changes_only_the_genes(default: SimulationConfig) -> None:
    genome = E1_GENES.from_unit([0.9, 0.1, 0.5, 0.25, 0.1])
    before, after = default.model_dump(), E1_GENES.apply(genome, default).model_dump()
    changed = {
        f"{section}.{name}"
        for section, values in before.items()
        if isinstance(values, dict)
        for name in values
        if values[name] != after[section][name]
    }
    assert changed == {g.path for g in E1_GENES.genes}
    assert before["seed"] == after["seed"]
    assert E1_GENES.read(E1_GENES.apply(genome, default)) == genome


def test_apply_leaves_the_base_config_alone(default: SimulationConfig) -> None:
    snapshot = default.model_dump()
    E1_GENES.apply(E1_GENES.from_unit([0.5] * 5), default)
    assert default.model_dump() == snapshot


def test_apply_rejects_out_of_range_and_wrong_length(default: SimulationConfig) -> None:
    with pytest.raises(ValueError, match="outside the gene's range"):
        E1_GENES.apply(Genome((0.3, 0.85, 0.05, 500, 0.0)), default)
    with pytest.raises(ValueError, match="5 genes"):
        E1_GENES.apply(Genome((0.3, 0.85)), default)


def test_apply_still_runs_the_config_validators(default: SimulationConfig) -> None:
    """A genome cannot build a config a human could not have written."""
    spec = GenomeSpec((Gene("roles.scout_ratio", 0.0, 1.0), Gene("roles.soldier_ratio", 0.0, 1.0)))
    with pytest.raises(ValueError, match=r"exceeds 1\.0"):
        spec.apply(Genome((0.7, 0.7)), default)


def test_read_refuses_a_config_outside_the_range(default: SimulationConfig) -> None:
    spec = GenomeSpec((Gene("pheromone.cooldown", 0, 10, integer=True),))
    with pytest.raises(ValueError, match="outside the gene's range"):
        spec.read(default)


# ------------------------------------------------------------------ the genes


def test_unit_scale_round_trip() -> None:
    linear = Gene("colony.return_energy_ratio", 0.0, 1.0)
    assert linear.from_unit(0.0) == 0.0
    assert linear.from_unit(1.0) == 1.0
    assert linear.from_unit(linear.to_unit(0.3)) == 0.3

    log = Gene("pheromone.follow_threshold", 0.001, 1.0, log=True)
    assert log.from_unit(0.0) == 0.001
    assert log.from_unit(1.0) == 1.0
    assert log.from_unit(0.5) == pytest.approx(0.031623, abs=1e-6)  # the geometric middle
    assert log.from_unit(log.to_unit(0.05)) == 0.05

    whole = Gene("pheromone.cooldown", 0, 200, integer=True)
    assert whole.from_unit(0.1) == 20
    assert isinstance(whole.from_unit(0.1), int)


def test_from_unit_clamps() -> None:
    gene = Gene("colony.explore_persistence", 0.0, 1.0)
    assert gene.from_unit(-0.4) == 0.0
    assert gene.from_unit(1.7) == 1.0


def test_bad_genes_and_specs_are_refused() -> None:
    with pytest.raises(ValueError, match="must be below"):
        Gene("pheromone.cooldown", 5, 5)
    with pytest.raises(ValueError, match="low > 0"):
        Gene("pheromone.follow_threshold", 0.0, 1.0, log=True)
    with pytest.raises(ValueError, match="listed twice"):
        GenomeSpec((Gene("pheromone.cooldown", 0, 5), Gene("pheromone.cooldown", 0, 9)))
    with pytest.raises(ValueError, match="at least one"):
        GenomeSpec(())


# ------------------------------------------------------------- random genomes


def draw(seed: int, count: int) -> list[Genome]:
    gen = RandomSource(seed).gen
    return [E1_GENES.random(gen) for _ in range(count)]


def test_random_genomes_are_reproducible_and_valid(default: SimulationConfig) -> None:
    first = draw(7, 50)
    assert first == draw(7, 50)
    assert first != draw(8, 50)
    assert len(set(first)) == 50
    for genome in first:
        E1_GENES.apply(genome, default)  # every one is a valid config
        assert isinstance(genome.values[3], int)


def test_random_genome_does_not_touch_the_world_rng(default: SimulationConfig) -> None:
    """Evolution has its own random stream: drawing genomes never moves a simulation's."""
    sim = Simulation(default)
    state = sim.rng.get_state()
    draw(1, 3)
    assert sim.rng.get_state() == state


def test_dict_round_trip_and_immutability() -> None:
    genome = E1_GENES.from_unit([0.2, 0.4, 0.6, 0.8, 0.1])
    assert E1_GENES.from_dict(E1_GENES.to_dict(genome)) == genome
    with pytest.raises(ValueError, match="expected genes"):
        E1_GENES.from_dict({"colony.return_energy_ratio": 0.3})
    with pytest.raises(dataclasses.FrozenInstanceError):
        genome.values = ()  # type: ignore[misc]
    assert hash(genome) == hash(Genome(genome.values))


def test_extreme_and_random_genomes_run_with_invariants_on() -> None:
    """Evolution will try the corners of the range: none of them may break the engine."""
    base = make_config(seed=131, pheromone={"enabled": True}, signals={"enabled": True})
    n = len(E1_GENES.genes)
    genomes = [E1_GENES.from_unit([0.0] * n), E1_GENES.from_unit([1.0] * n), *draw(3, 4)]
    for genome in genomes:
        sim = Simulation(E1_GENES.apply(genome, base))
        sim.run(400)
        assert sim.tick == 400 or sim.finished
