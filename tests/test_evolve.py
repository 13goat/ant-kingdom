"""M3.3: the evolution loop and random search (ADR 0022)."""

from __future__ import annotations

import pytest

from antkingdom.config import SimulationConfig
from antkingdom.evolution import E1_GENES
from antkingdom.evolution.evolve import EvolutionSettings, evolve, random_search
from antkingdom.evolution.fitness import Evaluator
from helpers import make_config

SEEDS = [201, 202]
TICKS = 200
SETTINGS = EvolutionSettings(
    population=6, parents=2, generations=3, sigma=0.2, sigma_decay=0.8, seed=5
)


@pytest.fixture(scope="module")
def base() -> SimulationConfig:
    return make_config(
        pheromone={"enabled": True}, signals={"enabled": True}, engine={"check_invariants": False}
    )


@pytest.fixture(scope="module")
def steps(base: SimulationConfig) -> list:
    return evolve(Evaluator(E1_GENES, base, TICKS), SEEDS, SETTINGS)


def test_one_step_per_generation_with_the_right_shape(steps: list) -> None:
    assert [s.index for s in steps] == [0, 1, 2, 3]
    assert all(len(s.scored) == 6 for s in steps)
    assert steps[0].sigma == 0.0
    assert [s.sigma for s in steps[1:]] == pytest.approx([0.2, 0.16, 0.128])


def test_best_never_gets_worse_and_is_really_the_best(steps: list) -> None:
    """Parents survive until beaten (mu + lambda), so the best score is monotone."""
    best = [s.best_fitness for s in steps]
    assert best == sorted(best)
    seen = [f for s in steps for _, f in s.scored]
    assert steps[-1].best_fitness == max(seen)
    assert steps[0].best_fitness == max(f for _, f in steps[0].scored)


def test_budget_is_counted_in_simulation_runs(steps: list) -> None:
    runs = [s.runs for s in steps]
    assert runs == sorted(runs)
    assert runs[0] == 6 * len(SEEDS)
    assert runs[-1] <= 4 * 6 * len(SEEDS)  # a duplicate child costs nothing


def test_every_genome_is_inside_the_ranges(steps: list) -> None:
    for step in steps:
        for genome, _ in step.scored:
            for gene, value in zip(E1_GENES.genes, genome.values, strict=True):
                assert gene.low <= value <= gene.high


def test_same_seed_same_search_and_other_seed_differs(base: SimulationConfig, steps: list) -> None:
    again = evolve(Evaluator(E1_GENES, base, TICKS), SEEDS, SETTINGS)
    assert again == steps
    other = EvolutionSettings(6, 2, 1, 0.2, 0.8, seed=6)
    assert evolve(Evaluator(E1_GENES, base, TICKS), SEEDS, other)[0].scored != steps[0].scored


def test_children_come_from_the_survivors(base: SimulationConfig) -> None:
    """With a tiny step, every child sits next to one of the parents."""
    tiny = EvolutionSettings(
        population=6, parents=1, generations=1, sigma=1e-4, sigma_decay=1, seed=5
    )
    first, second = evolve(Evaluator(E1_GENES, base, TICKS), SEEDS, tiny)
    parent = E1_GENES.to_unit(first.best)
    for child, _ in second.scored:
        gaps = [abs(a - b) for a, b in zip(E1_GENES.to_unit(child), parent, strict=True)]
        assert max(gaps) < 0.01


def test_random_search_spends_exactly_the_budget(base: SimulationConfig, steps: list) -> None:
    budget = steps[-1].runs
    ev = Evaluator(E1_GENES, base, TICKS)
    rs = random_search(ev, SEEDS, budget, batch=6, seed=9)
    assert ev.runs == rs[-1].runs == budget - budget % len(SEEDS)
    best = [s.best_fitness for s in rs]
    assert best == sorted(best)
    assert all(s.sigma == 0.0 for s in rs)
    assert rs == random_search(Evaluator(E1_GENES, base, TICKS), SEEDS, budget, batch=6, seed=9)


def test_random_search_with_no_budget_does_nothing(base: SimulationConfig) -> None:
    assert random_search(Evaluator(E1_GENES, base, TICKS), SEEDS, budget=1, batch=6, seed=9) == []


def test_a_search_cannot_reach_test_seeds(base: SimulationConfig) -> None:
    with pytest.raises(PermissionError):
        evolve(Evaluator(E1_GENES, base, TICKS), [201, 401], SETTINGS)


def test_bad_settings_are_refused() -> None:
    with pytest.raises(ValueError, match="parents"):
        EvolutionSettings(4, 5, 1, 0.1, 0.9, 1)
    with pytest.raises(ValueError, match="generations"):
        EvolutionSettings(4, 2, -1, 0.1, 0.9, 1)
    with pytest.raises(ValueError, match="sigma"):
        EvolutionSettings(4, 2, 1, 0.0, 0.9, 1)
    with pytest.raises(ValueError, match="sigma"):
        EvolutionSettings(4, 2, 1, 0.1, 1.5, 1)


def test_on_step_reports_every_step_without_changing_the_search(
    base: SimulationConfig, steps: list
) -> None:
    seen: list = []
    assert evolve(Evaluator(E1_GENES, base, TICKS), SEEDS, SETTINGS, on_step=seen.append) == steps
    assert seen == steps
    seen_rs: list = []
    rs = random_search(Evaluator(E1_GENES, base, TICKS), SEEDS, 24, 6, 9, on_step=seen_rs.append)
    assert seen_rs == rs
