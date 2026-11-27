"""Scoring a brain on maps: greedy episodes, in parallel, Phase 4 seeds only.

The measure is Phase 3's (ADR 0021): food collected in a fixed-length episode of
world E1. `weights=None` scores the rule-based policy on the same maps, which is
the baseline every learned brain is compared with.
"""

from __future__ import annotations

from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from typing import Any

from antkingdom.config.models import SimulationConfig
from antkingdom.evolution.fitness import Episode, run_episode
from antkingdom.learning.imitation import Labelled, collect
from antkingdom.learning.network import Weights
from antkingdom.learning.policy import NetworkPolicy
from antkingdom.learning.rollout import Rollout, run_rollout
from antkingdom.learning.seeds import check_seeds, refuse_test_seeds

# A sampling brain's stream on map s is seeded with eval_sample_seed(s), fixed so
# that every reported score can be re-run exactly (ADR 0025 rev 2).
EVAL_SAMPLE_OFFSET = 1_000_000


def eval_sample_seed(map_seed: int, repeat: int = 0) -> int:
    """The sampling seed used when scoring a brain on `map_seed` (repeat 0, 1, ...)."""
    return EVAL_SAMPLE_OFFSET * (1 + repeat) + map_seed


def _episode(job: tuple[dict[str, Any], Weights | None, int, int | None]) -> Episode:
    data, weights, ticks, sample_seed = job
    cfg = SimulationConfig.model_validate(data)
    policy = NetworkPolicy(cfg, weights, sample_seed) if weights is not None else None
    return run_episode(cfg, ticks, policy=policy)


def _labelled(job: tuple[dict[str, Any], Weights | None, int, int, int | None]) -> Labelled:
    data, driver, ticks, every, sample_seed = job
    return collect(SimulationConfig.model_validate(data), ticks, driver, every, sample_seed)


def _rollout(job: tuple[dict[str, Any], Weights, int, int, str]) -> Rollout:
    data, weights, ticks, sample_seed, reward = job
    return run_rollout(SimulationConfig.model_validate(data), weights, ticks, sample_seed, reward)


class Pool:
    """Worker processes for episodes and rollouts. Results keep the order asked for.

    Use as a context manager. With workers=1 everything runs in this process.
    """

    def __init__(self, workers: int = 1, *, check: bool = True) -> None:
        """Args:
        workers: processes; 1 = run in this process.
        check: refuse non-Phase-4 seeds and test seeds (step-1 toy worlds pass False).
        """
        self.workers = workers
        self.check = check
        self.unlock_test = False
        self._pool: ProcessPoolExecutor | None = None

    def __enter__(self) -> Pool:
        if self.workers > 1:
            self._pool = ProcessPoolExecutor(max_workers=self.workers)
        return self

    def __exit__(self, *exc: object) -> None:
        if self._pool is not None:
            self._pool.shutdown()
            self._pool = None

    def _map(self, fn: Any, jobs: list[Any]) -> list[Any]:
        if self._pool is None:
            return [fn(j) for j in jobs]
        return list(self._pool.map(fn, jobs))

    def episodes(
        self,
        base: SimulationConfig,
        weights: Weights | None,
        seeds: Sequence[int],
        ticks: int,
        *,
        greedy: bool = False,
        repeat: int = 0,
    ) -> list[Episode]:
        """Episodes of a brain (None = the rules) on each map seed.

        A brain samples, seeded by `eval_sample_seed(map, repeat)`, unless `greedy`.
        """
        refuse_test_seeds(list(seeds), unlock_test=self.unlock_test)  # always (review M2)
        if self.check:
            check_seeds(list(seeds), unlock_test=self.unlock_test)
        jobs = [
            (
                base.model_copy(update={"seed": s}).model_dump(),
                weights,
                ticks,
                None if greedy or weights is None else eval_sample_seed(s, repeat),
            )
            for s in seeds
        ]
        return self._map(_episode, jobs)

    def labelled(
        self,
        base: SimulationConfig,
        driver: Weights | None,
        seeds: Sequence[int],
        ticks: int,
        every: int = 1,
    ) -> list[Labelled]:
        """States labelled with the rules' choice, one dataset per map.

        driver None = the rules act (cloning); weights = that brain acts, sampling with
        `eval_sample_seed(map)` (DAgger, and the agreement measure).
        """
        refuse_test_seeds(list(seeds), unlock_test=self.unlock_test)  # always (review M2)
        if self.check:
            check_seeds(list(seeds), unlock_test=self.unlock_test)
        jobs = [
            (
                base.model_copy(update={"seed": s}).model_dump(),
                driver,
                ticks,
                every,
                None if driver is None else eval_sample_seed(s),
            )
            for s in seeds
        ]
        return self._map(_labelled, jobs)

    def rollouts(
        self,
        base: SimulationConfig,
        weights: Weights,
        seeds: Sequence[int],
        sample_seeds: Sequence[int],
        ticks: int,
        reward: str = "ant",
    ) -> list[Rollout]:
        """Sampling episodes for training: one per (map seed, sampling seed) pair."""
        refuse_test_seeds(list(seeds))  # training never unlocks test seeds, whatever `check` says
        if self.check:
            check_seeds(list(seeds))
        jobs = [
            (base.model_copy(update={"seed": s}).model_dump(), weights, ticks, ss, reward)
            for s, ss in zip(seeds, sample_seeds, strict=True)
        ]
        return self._map(_rollout, jobs)
