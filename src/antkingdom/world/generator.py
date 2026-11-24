"""Build a World from config + randomness. Same config and seed → same world.

Generation order (each step only reads what earlier steps produced):

    1. obstacles   scattered at random to the configured density
    2. clearing    the area around the nest is forced empty
    3. nest        a 3x3 block of nest tiles
    4. reachable   flood-fill from the nest: which cells can an ant get to?
    5. food        clusters placed ONLY on reachable cells

Step 5 is why every generated world is a valid experiment: food behind a
sealed wall would make "food collected" measure map luck, not ant behaviour.
We choose to *place food where it can be reached* rather than *carve paths
through walls*, so obstacle density stays exactly what the config asked for.
"""

from __future__ import annotations

import numpy as np
from numpy.random import Generator

from antkingdom.config.models import WorldConfig
from antkingdom.world.grid import TileType, World

NEST_RADIUS = 1  # nest is (2 * radius + 1) squared: 3x3
CLEAR_RADIUS = 3  # obstacles are never placed this close to the nest centre
CLUSTER_RADIUS = 2  # food in one cluster spreads over a 5x5 patch


def _square(cx: int, cy: int, radius: int, width: int, height: int) -> tuple[slice, slice]:
    """Row and column slices for a square around (cx, cy), clipped to the grid."""
    rows = slice(max(cy - radius, 0), min(cy + radius + 1, height))
    cols = slice(max(cx - radius, 0), min(cx + radius + 1, width))
    return rows, cols


def generate_world(cfg: WorldConfig, gen: Generator) -> World:
    """Create a world deterministically from config and the simulation's generator.

    Args:
        cfg: world size, densities, cluster counts, nest position.
        gen: the simulation's numpy Generator (from RandomSource). Passed in,
            never created here — the world must not own randomness.

    Returns:
        A World whose food is all reachable from the nest.
    """
    width, height = cfg.width, cfg.height
    nx, ny = cfg.nest_position

    # 1. obstacles
    terrain = np.where(
        gen.random((height, width)) < cfg.obstacle_density,
        np.int8(TileType.OBSTACLE),
        np.int8(TileType.EMPTY),
    ).astype(np.int8)

    # 2. clearing
    terrain[_square(nx, ny, CLEAR_RADIUS, width, height)] = TileType.EMPTY

    # 3. nest
    terrain[_square(nx, ny, NEST_RADIUS, width, height)] = TileType.NEST

    food = np.zeros((height, width), dtype=np.int32)
    world = World(terrain, food, (nx, ny))

    # 4. reachable floor cells that are not nest — the only legal food spots
    candidates = world.reachable_from(nx, ny) & (terrain == TileType.EMPTY)

    # 5. food clusters
    _place_food(world, candidates, cfg, gen)
    return world


def _place_food(world: World, candidates: np.ndarray, cfg: WorldConfig, gen: Generator) -> None:
    """Drop `food_cluster_count` clusters of `food_per_cluster` units each.

    Cluster centres prefer cells far from the nest, so foraging requires a real
    journey. On small or crowded maps that preference is relaxed rather than
    failing, because a slightly-too-close cluster beats no experiment at all.
    """
    width, height = world.width, world.height
    nx, ny = world.nest_position

    # Chebyshev distance from the nest for every cell.
    ys, xs = np.indices((height, width))
    distance = np.maximum(np.abs(xs - nx), np.abs(ys - ny))
    min_distance = max(CLEAR_RADIUS + 2, min(width, height) // 5)

    far = candidates & (distance >= min_distance)
    centre_pool = far if far.any() else candidates
    centres = np.argwhere(centre_pool)  # rows of (y, x), in stable row-major order
    if len(centres) == 0:
        raise ValueError("no reachable empty cell available for food")

    for _ in range(cfg.food_cluster_count):
        cy, cx = centres[gen.integers(len(centres))]
        world.food_sources.append((int(cx), int(cy)))
        patch = np.zeros_like(candidates)
        patch[_square(int(cx), int(cy), CLUSTER_RADIUS, width, height)] = True
        cells = np.argwhere(patch & candidates)
        # Each unit lands on a random cell of the patch; stacking is allowed.
        picks = gen.integers(len(cells), size=cfg.food_per_cluster)
        np.add.at(world.food, (cells[picks, 0], cells[picks, 1]), 1)
