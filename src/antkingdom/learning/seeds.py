"""Phase 4 seed sets (ADR 0024): fresh maps, disjoint from everything used before.

Phase 3 used training 201-210, validation 301-310 and test 401-430. Phase 4 takes
the untouched rest of the same ranges, so no Phase 4 verdict rests on a map that
evolution (or `configs/evolved.toml`'s selection) ever saw.
"""

from __future__ import annotations

RL_TRAIN_SEEDS = range(211, 301)
RL_VALIDATION_SEEDS = range(311, 401)
RL_TEST_SEEDS = range(431, 501)


def rl_seed_set(seed: int) -> str:
    """Which set a Phase 4 seed belongs to: "train", "validation" or "test".

    Raises:
        ValueError: the seed is not a Phase 4 seed.
    """
    for name, seeds in (
        ("train", RL_TRAIN_SEEDS),
        ("validation", RL_VALIDATION_SEEDS),
        ("test", RL_TEST_SEEDS),
    ):
        if seed in seeds:
            return name
    raise ValueError(
        f"seed {seed} is not a Phase 4 seed: train {RL_TRAIN_SEEDS.start}-{RL_TRAIN_SEEDS[-1]}, "
        f"validation {RL_VALIDATION_SEEDS.start}-{RL_VALIDATION_SEEDS[-1]}, "
        f"test {RL_TEST_SEEDS.start}-{RL_TEST_SEEDS[-1]}"
    )


def check_seeds(seeds: list[int] | range, *, unlock_test: bool = False) -> None:
    """Refuse non-Phase-4 seeds, and test seeds unless unlocked on purpose.

    Raises:
        ValueError: a seed outside the Phase 4 sets.
        PermissionError: a test seed while locked. Checked before anything runs.
    """
    for seed in seeds:
        if rl_seed_set(seed) == "test" and not unlock_test:
            raise PermissionError(
                f"seed {seed} is a Phase 4 test seed; only the pre-registered experiment unlocks it"
            )


def refuse_test_seeds(seeds: list[int] | range, *, unlock_test: bool = False) -> None:
    """The lock on test maps 431-500, applied everywhere regardless of other checks.

    Unlike `check_seeds`, seeds outside the Phase 4 sets pass (the step-1 toy world
    uses its own). Training and imitation call this with unlock_test=False always.

    Raises:
        PermissionError: a test seed while locked.
    """
    for seed in seeds:
        if seed in RL_TEST_SEEDS and not unlock_test:
            raise PermissionError(
                f"seed {seed} is a Phase 4 test seed; only the pre-registered experiment unlocks it"
            )
