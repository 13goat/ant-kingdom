"""M3.2: scoring a genome (ADR 0021)."""

from __future__ import annotations

import math

import pytest

from antkingdom.config import SimulationConfig
from antkingdom.core.engine import Simulation
from antkingdom.core.rng import RandomSource
from antkingdom.evolution import E1_GENES
from antkingdom.evolution.fitness import (
    TEST_SEEDS,
    TRAIN_SEEDS,
    VALIDATION_SEEDS,
    Evaluator,
    run_episode,
    seed_set,
)
from helpers import make_config

TICKS = 300


@pytest.fixture(scope="module")
def base() -> SimulationConfig:
    """The small test world with Phase 2 on, invariants off (speed)."""
    return make_config(
        pheromone={"enabled": True}, signals={"enabled": True}, engine={"check_invariants": False}
    )


def genomes(count: int) -> list:
    gen = RandomSource(11).gen
    return [E1_GENES.random(gen) for _ in range(count)]


# ------------------------------------------------------------------ seed sets


def test_seed_sets_are_disjoint_and_clear_of_earlier_work() -> None:
    sets = [set(TRAIN_SEEDS), set(VALIDATION_SEEDS), set(TEST_SEEDS)]
    assert not (sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])
    assert min(min(s) for s in sets) > 131  # experiments 1-10, pilots/audits/probes 101-131
    assert [seed_set(s) for s in (201, 300, 301, 400, 401, 500)] == [
        "train",
        "train",
        "validation",
        "validation",
        "test",
        "test",
    ]


@pytest.mark.parametrize("seed", [0, 1, 10, 42, 101, 131, 200, 501])
def test_seeds_outside_the_sets_are_refused(base: SimulationConfig, seed: int) -> None:
    with pytest.raises(ValueError, match="not an evolution seed"):
        Evaluator(E1_GENES, base, TICKS).fitness(E1_GENES.read(base), [seed])


def test_test_seeds_are_locked_until_unlocked(base: SimulationConfig) -> None:
    hand = E1_GENES.read(base)
    locked = Evaluator(E1_GENES, base, TICKS)
    with pytest.raises(PermissionError, match="test seed"):
        locked.fitness(hand, [201, 401])
    assert locked.runs == 0  # refused before anything ran, including the train seed
    assert Evaluator(E1_GENES, base, TICKS, unlock_test=True).fitness(hand, [401]) >= 0


# ------------------------------------------------------------------- episodes


def test_episode_is_the_ordinary_simulation(base: SimulationConfig) -> None:
    """Scoring adds nothing: same hash and food as running the config by hand."""
    ev = Evaluator(E1_GENES, base, TICKS)
    hand = E1_GENES.read(base)
    (episode,) = ev.episodes([hand], [205])[0]

    sim = Simulation(ev.config(hand, 205))
    sim.run(TICKS)
    assert episode.state_hash == sim.state_hash()
    assert episode.food_collected == sim.colony.collected_total
    assert episode.alive == sum(1 for ant in sim.colony.workers if ant.alive) == 20
    assert episode.seed == 205
    assert episode.ticks == TICKS


def test_config_changes_only_genes_and_seed(base: SimulationConfig) -> None:
    genome = genomes(1)[0]
    got = Evaluator(E1_GENES, base, TICKS).config(genome, 207).model_dump()
    want = E1_GENES.apply(genome, base).model_dump()
    assert got.pop("seed") == 207
    want.pop("seed")
    assert got == want


def test_half_food_tick_is_exact(base: SimulationConfig) -> None:
    episode = run_episode(base.model_copy(update={"seed": 203}), 2000)
    assert not math.isnan(episode.ticks_to_half_food)
    sim = Simulation(base.model_copy(update={"seed": 203}))
    half = sim.world.food_total() / 2
    sim.run(int(episode.ticks_to_half_food) - 1)
    assert sim.colony.collected_total < half
    sim.step()
    assert sim.colony.collected_total >= half


def test_a_colony_that_dies_out_keeps_its_food(base: SimulationConfig) -> None:
    """Never resting starves the colony; the episode ends early and still has a score."""
    spec_units = E1_GENES.to_unit(E1_GENES.read(base))
    spec_units[0] = 0.0  # return_energy_ratio = 0
    ev = Evaluator(E1_GENES, base, ticks=3000)
    (episode,) = ev.episodes([E1_GENES.from_unit(spec_units)], [201])[0]
    assert episode.finished_reason
    assert episode.alive == 0
    assert episode.ticks < 3000
    assert episode.food_collected > 0


# ---------------------------------------------------------- fitness and cache


def test_fitness_is_mean_food_over_seeds(base: SimulationConfig) -> None:
    ev = Evaluator(E1_GENES, base, TICKS)
    hand = E1_GENES.read(base)
    seeds = [201, 202, 203]
    row = ev.episodes([hand], seeds)[0]
    assert [e.seed for e in row] == seeds
    assert ev.fitness(hand, seeds) == sum(e.food_collected for e in row) / 3
    with pytest.raises(ValueError, match="at least one seed"):
        ev.fitness(hand, [])


def test_same_question_same_answer_and_cache_counts_runs(base: SimulationConfig) -> None:
    pop = genomes(3)
    seeds = [201, 202]
    ev = Evaluator(E1_GENES, base, TICKS)
    first = ev.episodes(pop, seeds)
    assert ev.runs == 6
    assert ev.episodes(pop, seeds) == first
    assert ev.runs == 6  # all from the cache
    ev.episodes([*pop, pop[0]], [202, 203])  # only seed 203 is new; the duplicate is free
    assert ev.runs == 9
    assert Evaluator(E1_GENES, base, TICKS).episodes(pop, seeds) == first  # a fresh evaluator


def test_parallel_equals_serial(base: SimulationConfig) -> None:
    pop = genomes(3)
    seeds = [201, 202]
    serial = Evaluator(E1_GENES, base, TICKS).episodes(pop, seeds)
    with Evaluator(E1_GENES, base, TICKS, workers=2) as ev:
        assert ev.episodes(pop, seeds) == serial
        assert ev.runs == 6


def test_bad_arguments(base: SimulationConfig) -> None:
    with pytest.raises(ValueError, match="ticks"):
        Evaluator(E1_GENES, base, 0)
    with pytest.raises(ValueError, match="workers"):
        Evaluator(E1_GENES, base, 10, workers=0)
