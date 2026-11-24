"""A* must return genuinely shortest paths, deterministically."""

from __future__ import annotations

from collections import deque
from itertools import pairwise

import numpy as np
import pytest
from numpy.random import PCG64, Generator

from antkingdom.config import WorldConfig
from antkingdom.pathfinding import PathCache, astar, manhattan
from antkingdom.world import TileType, World, generate_world


def _world(seed: int = 1, density: float = 0.3) -> World:
    cfg = WorldConfig(width=40, height=40, nest_position=(20, 20), obstacle_density=density)
    return generate_world(cfg, Generator(PCG64(seed)))


def _open_world(width: int = 10, height: int = 10) -> World:
    return World(np.zeros((height, width), np.int8), np.zeros((height, width), np.int32), (0, 0))


def _oracle_distance(world: World, start: tuple[int, int], goal: tuple[int, int]) -> int | None:
    """Plain breadth-first search: slow, obviously correct, used to check A*."""
    seen = {start: 0}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        if (x, y) == goal:
            return seen[(x, y)]
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if world.is_walkable(nx, ny) and (nx, ny) not in seen:
                seen[(nx, ny)] = seen[(x, y)] + 1
                queue.append((nx, ny))
    return None


@pytest.mark.parametrize("seed", range(15))
def test_astar_length_matches_bfs_oracle(seed: int) -> None:
    """Optimality: on random mazes A* is exactly as short as exhaustive search."""
    world = _world(seed)
    gen = Generator(PCG64(seed + 1000))
    floor = [(int(x), int(y)) for y, x in np.argwhere(world.terrain != TileType.OBSTACLE)]
    for _ in range(25):
        start = floor[int(gen.integers(len(floor)))]
        goal = floor[int(gen.integers(len(floor)))]
        path = astar(world, start, goal)
        expected = _oracle_distance(world, start, goal)
        if expected is None:
            assert path is None
        else:
            assert path is not None
            assert len(path) - 1 == expected


def test_path_is_contiguous_walkable_and_has_both_ends() -> None:
    world = _world(3)
    start = world.nest_position
    goal = next(
        (int(x), int(y)) for y, x in np.argwhere(world.reachable_from(*start)) if x + y > 70
    )
    path = astar(world, start, goal)
    assert path is not None
    assert path[0] == start
    assert path[-1] == goal
    for a, b in pairwise(path):
        assert manhattan(a, b) == 1
        assert world.is_walkable(*b)


def test_start_equals_goal_is_a_single_cell_path() -> None:
    assert astar(_open_world(), (3, 3), (3, 3)) == ((3, 3),)


def test_straight_line_in_open_space_has_manhattan_length() -> None:
    path = astar(_open_world(), (0, 0), (7, 4))
    assert path is not None
    assert len(path) - 1 == 11


def test_unreachable_goal_returns_none() -> None:
    world = _open_world(5, 5)
    for x in range(5):
        world.set_tile(x, 2, TileType.OBSTACLE)  # a wall across the whole map
    assert astar(world, (0, 0), (0, 4)) is None


def test_wall_start_or_goal_returns_none() -> None:
    world = _open_world(5, 5)
    world.set_tile(2, 2, TileType.OBSTACLE)
    assert astar(world, (2, 2), (0, 0)) is None
    assert astar(world, (0, 0), (2, 2)) is None


def test_path_goes_around_a_wall() -> None:
    world = _open_world(7, 7)
    for y in range(6):
        world.set_tile(3, y, TileType.OBSTACLE)  # wall with a gap at the bottom
    path = astar(world, (0, 0), (6, 0))
    assert path is not None
    assert (3, 6) in path  # the only way through
    assert len(path) - 1 == 18


def test_same_query_always_returns_the_same_path() -> None:
    """Determinism: needed so a loaded snapshot recomputes identical routes."""
    world = _world(5)
    a = astar(world, (20, 20), (5, 33))
    b = astar(world, (20, 20), (5, 33))
    assert a == b


# ---------------------------------------------------------------- cache


def test_cache_hits_on_repeat_and_returns_identical_object() -> None:
    world = _world(2)
    cache = PathCache(world, capacity=10)
    first = cache.find((20, 20), (21, 25))
    second = cache.find((20, 20), (21, 25))
    assert first is second
    assert (cache.hits, cache.misses) == (1, 1)


def test_cached_paths_are_immutable() -> None:
    """A shared path that one ant could modify would corrupt every other ant's route."""
    cache = PathCache(_open_world(), capacity=10)
    path = cache.find((0, 0), (3, 0))
    assert isinstance(path, tuple)


def test_cache_evicts_least_recently_used() -> None:
    cache = PathCache(_open_world(), capacity=2)
    cache.find((0, 0), (1, 0))
    cache.find((0, 0), (2, 0))
    cache.find((0, 0), (1, 0))  # refresh the first
    cache.find((0, 0), (3, 0))  # evicts (0,0)->(2,0)
    assert len(cache) == 2
    misses = cache.misses
    cache.find((0, 0), (1, 0))
    assert cache.misses == misses  # still cached
    cache.find((0, 0), (2, 0))
    assert cache.misses == misses + 1  # was evicted


def test_cache_drops_everything_when_terrain_changes() -> None:
    world = _open_world(6, 3)
    cache = PathCache(world, capacity=10)
    before = cache.find((0, 1), (5, 1))
    assert before is not None and len(before) - 1 == 5

    world.set_tile(3, 1, TileType.OBSTACLE)  # block the straight route
    after = cache.find((0, 1), (5, 1))
    assert after is not None
    assert (3, 1) not in after
    assert len(after) - 1 == 7


def test_zero_capacity_disables_caching() -> None:
    cache = PathCache(_open_world(), capacity=0)
    cache.find((0, 0), (3, 0))
    cache.find((0, 0), (3, 0))
    assert len(cache) == 0
    assert cache.misses == 2
