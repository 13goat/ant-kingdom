"""The world must be deterministic, valid as an experiment, and honest about food."""

from __future__ import annotations

from collections import deque

import numpy as np
import pytest
from numpy.random import PCG64, Generator

from antkingdom.config import WorldConfig
from antkingdom.world import TileType, World, generate_world


def _gen(seed: int = 42) -> Generator:
    return Generator(PCG64(seed))


def _world(seed: int = 42, **overrides: object) -> World:
    return generate_world(WorldConfig(**overrides), _gen(seed))  # type: ignore[arg-type]


def _oracle_reachable(world: World) -> set[tuple[int, int]]:
    """Independent, deliberately naive flood fill used to check the real one."""
    start = world.nest_position
    seen = {start}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            inside = 0 <= nx < world.width and 0 <= ny < world.height
            if inside and world.terrain[ny, nx] != TileType.OBSTACLE and (nx, ny) not in seen:
                seen.add((nx, ny))
                queue.append((nx, ny))
    return seen


# ------------------------------------------------------------------ shape


def test_dimensions_and_dtypes_follow_config() -> None:
    world = _world(width=64, height=40, nest_position=(10, 10))
    assert world.terrain.shape == (40, 64)  # [y, x]: rows first
    assert world.width == 64
    assert world.height == 40
    assert world.terrain.dtype == np.int8
    assert world.food.dtype == np.int32


# ----------------------------------------------------------- determinism


def test_same_seed_builds_identical_world() -> None:
    a, b = _world(seed=7), _world(seed=7)
    assert np.array_equal(a.terrain, b.terrain)
    assert np.array_equal(a.food, b.food)


def test_different_seed_builds_different_world() -> None:
    a, b = _world(seed=7), _world(seed=8)
    assert not np.array_equal(a.terrain, b.terrain)


# ---------------------------------------------------------------- nest


def test_nest_is_a_3x3_block_at_the_configured_position() -> None:
    world = _world(nest_position=(30, 20))
    block = world.terrain[19:22, 29:32]
    assert (block == TileType.NEST).all()
    assert int((world.terrain == TileType.NEST).sum()) == 9


def test_nest_surroundings_are_clear_of_obstacles() -> None:
    world = _world(obstacle_density=0.35, nest_position=(50, 50))
    area = world.terrain[47:54, 47:54]
    assert not (area == TileType.OBSTACLE).any()


def test_nest_at_the_edge_is_clipped_not_crashing() -> None:
    world = _world(nest_position=(0, 0))
    assert world.is_nest(0, 0)
    assert int((world.terrain == TileType.NEST).sum()) == 4  # 2x2 after clipping


# ------------------------------------------------------------ obstacles


def test_obstacle_density_is_close_to_config() -> None:
    world = _world(width=200, height=200, nest_position=(100, 100), obstacle_density=0.2)
    density = float((world.terrain == TileType.OBSTACLE).mean())
    assert density == pytest.approx(0.2, abs=0.02)


def test_zero_density_means_no_obstacles() -> None:
    world = _world(obstacle_density=0.0)
    assert not (world.terrain == TileType.OBSTACLE).any()


# ----------------------------------------------------------------- food


def test_total_food_matches_config() -> None:
    world = _world(food_cluster_count=7, food_per_cluster=33)
    assert world.food_total() == 7 * 33


def test_food_is_never_on_an_obstacle_or_the_nest() -> None:
    world = _world(obstacle_density=0.35)
    has_food = world.food > 0
    assert not (has_food & (world.terrain == TileType.OBSTACLE)).any()
    assert not (has_food & (world.terrain == TileType.NEST)).any()


@pytest.mark.parametrize("seed", range(20))
def test_every_food_cell_is_reachable_from_the_nest(seed: int) -> None:
    """The experiment-validity guarantee at the density cap, against an independent oracle."""
    world = _world(seed=seed, obstacle_density=0.35)
    reachable = _oracle_reachable(world)
    for y, x in np.argwhere(world.food > 0):
        assert (int(x), int(y)) in reachable, f"seed {seed}: food at {(x, y)} is sealed off"


def test_real_flood_fill_agrees_with_oracle() -> None:
    world = _world(seed=3, obstacle_density=0.35)
    mask = world.reachable_from(*world.nest_position)
    from_mask = {(int(x), int(y)) for y, x in np.argwhere(mask)}
    assert from_mask == _oracle_reachable(world)


def test_tiny_crowded_world_still_generates() -> None:
    world = _world(width=8, height=8, nest_position=(4, 4), food_cluster_count=3)
    assert world.food_total() == 3 * 40


def test_take_food_returns_what_was_actually_taken() -> None:
    world = _world()
    y, x = (int(v) for v in np.argwhere(world.food > 0)[0])
    before_cell, before_total = world.food_at(x, y), world.food_total()

    assert world.take_food(x, y, 1) == 1
    assert world.food_at(x, y) == before_cell - 1
    assert world.food_total() == before_total - 1

    world.food[y, x] = 0
    assert world.take_food(x, y, 1) == 0  # someone else got there first


def test_take_food_never_goes_negative() -> None:
    world = _world()
    y, x = (int(v) for v in np.argwhere(world.food > 0)[0])
    world.food[y, x] = 2
    assert world.take_food(x, y, 5) == 2
    assert world.food_at(x, y) == 0


# ------------------------------------------------------------- queries


def test_out_of_bounds_is_never_walkable_and_has_no_food() -> None:
    world = _world()
    for x, y in ((-1, 0), (0, -1), (world.width, 0), (0, world.height)):
        assert not world.is_walkable(x, y)
        assert world.food_at(x, y) == 0


def test_mismatched_layers_are_rejected() -> None:
    with pytest.raises(ValueError):
        World(np.zeros((5, 5), np.int8), np.zeros((5, 6), np.int32), (0, 0))
