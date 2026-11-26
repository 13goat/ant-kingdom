"""The evolution loop, and the random search it has to beat (ADR 0022).

The whole algorithm, a (mu + lambda) evolution strategy:

    generation 0   draw `population` random genomes, score them
    repeat         keep the best `parents` of everything alive      (selection)
                   make `population` children: copy a random parent
                   and nudge every gene by a small random step      (mutation)
                   score the children; parents and children compete

A parent survives until something better replaces it, so the best score can
never go down. Steps are taken in each gene's unit scale and shrink a little
every generation: wide exploration first, fine adjustment later.

Random search is the control: it draws genomes blindly and keeps the best. Given
the same number of simulation runs, evolution must do better, or its selection
and mutation are doing nothing.

Both use their own random stream (never the world's), so a seed fixes every
generation exactly.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from antkingdom.core.rng import RandomSource
from antkingdom.evolution.fitness import Evaluator
from antkingdom.evolution.genome import Genome


@dataclass(frozen=True)
class EvolutionSettings:
    """Every number of the algorithm. Nothing about the search is hardcoded elsewhere."""

    population: int  # genomes in generation 0, and children made per generation
    parents: int  # survivors that breed
    generations: int  # generations after generation 0
    sigma: float  # mutation step (sd) in unit scale, in generation 1
    sigma_decay: float  # the step is multiplied by this each generation
    seed: int  # the search's own random stream

    def __post_init__(self) -> None:
        """Refuse settings that cannot describe a search."""
        if not 1 <= self.parents <= self.population:
            raise ValueError(
                f"parents ({self.parents}) must be between 1 and population ({self.population})"
            )
        if self.generations < 0:
            raise ValueError(f"generations must be >= 0, got {self.generations}")
        if self.sigma <= 0 or not 0 < self.sigma_decay <= 1:
            raise ValueError("sigma must be > 0 and sigma_decay in (0, 1]")


@dataclass(frozen=True)
class Step:
    """The state of a search after one generation (or one batch of random search)."""

    index: int  # generation number; 0 is the random start
    runs: int  # simulations spent so far (the budget)
    best: Genome  # the best genome found so far
    best_fitness: float
    mean_fitness: float  # mean over the genomes scored in this step
    sigma: float  # mutation step used to make this step's genomes; 0 for random draws
    scored: tuple[tuple[Genome, float], ...]  # the genomes scored in this step


def _ranked(pool: list[tuple[Genome, float]]) -> list[tuple[Genome, float]]:
    """Best first. Ties keep their order, so earlier genomes win: fully deterministic."""
    return sorted(pool, key=lambda item: -item[1])


def evolve(
    evaluator: Evaluator,
    seeds: Sequence[int],
    settings: EvolutionSettings,
    on_step: Callable[[Step], None] | None = None,
) -> list[Step]:
    """Run the evolution strategy; one Step per generation, generation 0 first.

    `on_step` is called with each finished Step (for progress output); it cannot
    change the search.
    """
    spec = evaluator.spec
    gen = RandomSource(settings.seed).gen

    def score(genomes: list[Genome]) -> list[tuple[Genome, float]]:
        return list(zip(genomes, evaluator.fitnesses(genomes, seeds), strict=True))

    scored = score([spec.random(gen) for _ in range(settings.population)])
    survivors = _ranked(scored)[: settings.parents]
    steps = [_step(0, evaluator, survivors, scored, 0.0)]
    if on_step:
        on_step(steps[-1])

    sigma = settings.sigma
    for index in range(1, settings.generations + 1):
        children = []
        for _ in range(settings.population):
            parent = survivors[int(gen.integers(len(survivors)))][0]
            noise = gen.normal(0.0, sigma, len(spec.genes))
            units = [u + float(n) for u, n in zip(spec.to_unit(parent), noise, strict=True)]
            children.append(spec.from_unit(units))  # from_unit clamps into the range
        scored = score(children)
        survivors = _ranked(survivors + scored)[: settings.parents]
        steps.append(_step(index, evaluator, survivors, scored, sigma))
        if on_step:
            on_step(steps[-1])
        sigma *= settings.sigma_decay
    return steps


def random_search(
    evaluator: Evaluator,
    seeds: Sequence[int],
    budget: int,
    batch: int,
    seed: int,
    on_step: Callable[[Step], None] | None = None,
) -> list[Step]:
    """Draw random genomes until `budget` simulation runs are spent; keep the best.

    Args:
        evaluator: a fresh one, so that its run counter is this search's budget.
        seeds: the same training seeds evolution used.
        budget: simulation runs allowed (evolution's `runs` after its last generation).
        batch: genomes per Step, so the two learning curves have comparable points.
        seed: the search's own random stream.
        on_step: called with each finished Step (for progress output).
    """
    if batch < 1:
        raise ValueError(f"batch must be >= 1, got {batch}")
    gen = RandomSource(seed).gen
    best: list[tuple[Genome, float]] = []
    steps: list[Step] = []
    while (room := (budget - evaluator.runs) // len(seeds)) > 0:
        genomes = [evaluator.spec.random(gen) for _ in range(min(batch, room))]
        scored = list(zip(genomes, evaluator.fitnesses(genomes, seeds), strict=True))
        best = _ranked(best + scored)[:1]
        steps.append(_step(len(steps), evaluator, best, scored, 0.0))
        if on_step:
            on_step(steps[-1])
    return steps


def _step(
    index: int,
    evaluator: Evaluator,
    survivors: list[tuple[Genome, float]],
    scored: list[tuple[Genome, float]],
    sigma: float,
) -> Step:
    return Step(
        index=index,
        runs=evaluator.runs,
        best=survivors[0][0],
        best_fitness=survivors[0][1],
        mean_fitness=sum(f for _, f in scored) / len(scored),
        sigma=sigma,
        scored=tuple(scored),
    )
