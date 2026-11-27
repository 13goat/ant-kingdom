"""Scoring a genome: run the ordinary simulation and count the food (ADR 0021).

Fitness of a genome = mean `food_collected` at the end of a fixed-length episode,
over a set of seeds (maps). Nothing here changes the simulation: an episode is
`Simulation(config).step()` in a loop, exactly what `antkingdom headless` does.

Three things make this more than a for-loop:

* Seed sets. Training, validation and test seeds are disjoint ranges, and the
  evaluator refuses a test seed unless it was unlocked on purpose. The test set is
  what makes the final claim honest, so touching it by accident must be impossible.
* A cache. A (genome, seed) pair always gives the same result, so it is run once.
  `runs` counts simulations actually executed: the budget that evolution and
  random search must spend equally (PHASE3 section 6.3).
* Worker processes. Episodes are independent, so they run in parallel; results come
  back in the order they were asked for, so parallel and serial runs are identical.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import Any

from antkingdom.behavior.decision import Policy
from antkingdom.config.models import SimulationConfig
from antkingdom.core.engine import Simulation
from antkingdom.evolution.genome import Genome, GenomeSpec

# Disjoint seed sets (ADR 0021). Seeds below 201 belong to earlier experiments,
# pilots and audits and are never used for evolution.
TRAIN_SEEDS = range(201, 301)
VALIDATION_SEEDS = range(301, 401)
TEST_SEEDS = range(401, 501)


def seed_set(seed: int) -> str:
    """Which set a seed belongs to: "train", "validation" or "test".

    Raises:
        ValueError: the seed is outside all three sets.
    """
    for name, seeds in (
        ("train", TRAIN_SEEDS),
        ("validation", VALIDATION_SEEDS),
        ("test", TEST_SEEDS),
    ):
        if seed in seeds:
            return name
    raise ValueError(
        f"seed {seed} is not an evolution seed: use train {TRAIN_SEEDS.start}-{TRAIN_SEEDS[-1]}, "
        f"validation {VALIDATION_SEEDS.start}-{VALIDATION_SEEDS[-1]} "
        f"or test {TEST_SEEDS.start}-{TEST_SEEDS[-1]}"
    )


@dataclass(frozen=True)
class Episode:
    """What one colony did on one map."""

    seed: int
    food_collected: int  # the fitness measure (F1)
    alive: int  # workers alive at the end (queen not counted): reported, never selected on
    ticks_to_half_food: float  # first tick with half the world's food home; NaN if never
    ticks: int  # ticks actually run (less than asked if the colony died out)
    finished_reason: str  # "" unless the colony ended early
    state_hash: str


def run_episode(cfg: SimulationConfig, ticks: int, policy: Policy | None = None) -> Episode:
    """Run one simulation for up to `ticks` ticks and measure it.

    Args:
        cfg: the world and colony.
        ticks: episode length.
        policy: the workers' brain; None = the rule-based policy (Phase 4 passes a network).
    """
    sim = Simulation(cfg, policy=policy)
    half_of_food = sim.world.food_total() / 2
    half = math.nan
    for _ in range(ticks):
        if sim.finished:
            break
        sim.step()
        if math.isnan(half) and sim.colony.collected_total >= half_of_food:
            half = float(sim.tick)
    return Episode(
        seed=cfg.seed,
        food_collected=int(sim.colony.collected_total),
        alive=sum(1 for ant in sim.colony.workers if ant.alive),
        ticks_to_half_food=half,
        ticks=sim.tick,
        finished_reason=sim.finished_reason or "",
        state_hash=sim.state_hash(),
    )


def _job(job: tuple[dict[str, Any], int]) -> Episode:
    """One episode in a worker process. The config travels as plain data."""
    data, ticks = job
    return run_episode(SimulationConfig.model_validate(data), ticks)


class Evaluator:
    """Scores genomes of one search space, on one base config and episode length.

    Use as a context manager so the worker processes are shut down:

        with Evaluator(E1_GENES, base, ticks=1000, workers=10) as ev:
            score = ev.fitness(genome, seeds=[201, 202, 203])
    """

    def __init__(
        self,
        spec: GenomeSpec,
        base: SimulationConfig,
        ticks: int,
        workers: int = 1,
        unlock_test: bool = False,
    ) -> None:
        """Fix the search space, the world and the episode length.

        Args:
            spec: the genes a genome holds.
            base: the config every genome is written into; only its seed changes.
            ticks: episode length.
            workers: processes to run episodes in; 1 runs them in this process.
            unlock_test: allow test seeds. Only the pre-registered experiment sets this.
        """
        if ticks < 1:
            raise ValueError(f"ticks must be >= 1, got {ticks}")
        if workers < 1:
            raise ValueError(f"workers must be >= 1, got {workers}")
        self.spec = spec
        self.base = base
        self.ticks = ticks
        self.workers = workers
        self.unlock_test = unlock_test
        self.runs = 0  # simulations actually executed (cache hits are free)
        self._cache: dict[tuple[Genome, int], Episode] = {}
        self._pool: ProcessPoolExecutor | None = None

    def __enter__(self) -> Evaluator:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        """Stop the worker processes, if any were started."""
        if self._pool is not None:
            self._pool.shutdown()
            self._pool = None

    def _allowed(self, seed: int) -> None:
        if seed_set(seed) == "test" and not self.unlock_test:
            raise PermissionError(
                f"seed {seed} is a test seed: it may be run once, by the pre-registered "
                "experiment (ADR 0021). Train on 201-300, check on 301-400."
            )

    def config(self, genome: Genome, seed: int) -> SimulationConfig:
        """The exact config an episode runs: base + genome + seed."""
        data = self.spec.apply(genome, self.base).model_dump()
        data["seed"] = seed
        return SimulationConfig.model_validate(data)

    def episodes(self, genomes: Sequence[Genome], seeds: Sequence[int]) -> list[list[Episode]]:
        """Every genome on every seed: result[i][j] is genomes[i] on seeds[j]."""
        for seed in seeds:
            self._allowed(seed)
        todo = list(
            dict.fromkeys((g, s) for g in genomes for s in seeds if (g, s) not in self._cache)
        )
        jobs = [(self.config(g, s).model_dump(), self.ticks) for g, s in todo]
        if self.workers == 1 or len(jobs) <= 1:
            done = [_job(job) for job in jobs]
        else:
            if self._pool is None:
                self._pool = ProcessPoolExecutor(max_workers=self.workers)
            done = list(self._pool.map(_job, jobs))
        self.runs += len(done)
        self._cache.update(zip(todo, done, strict=True))
        return [[self._cache[g, s] for s in seeds] for g in genomes]

    def fitnesses(self, genomes: Sequence[Genome], seeds: Sequence[int]) -> list[float]:
        """Mean food collected over the seeds, one value per genome. Higher is better."""
        if not seeds:
            raise ValueError("fitness needs at least one seed")
        return [
            sum(e.food_collected for e in row) / len(row) for row in self.episodes(genomes, seeds)
        ]

    def fitness(self, genome: Genome, seeds: Sequence[int]) -> float:
        """Mean food collected by one genome over the seeds."""
        return self.fitnesses([genome], seeds)[0]
