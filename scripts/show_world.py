"""Print a generated world as text, so it can be inspected before any graphics exist.

Usage:
    uv run python scripts/show_world.py                       # configs/default.toml
    uv run python scripts/show_world.py --seed 7
    uv run python scripts/show_world.py --config configs/default.toml --seed 7

Legend:
    #  obstacle      N  nest      .  empty floor
    1-9 / *  food units on that cell (* = 10 or more)
    ,  floor that CANNOT be reached from the nest (sealed off by walls)
"""

from __future__ import annotations

import argparse

import numpy as np

from antkingdom.config import WorldConfig, load_config
from antkingdom.core.rng import RandomSource
from antkingdom.world import TileType, generate_world


def render(world_cfg: WorldConfig, seed: int) -> str:
    """Return the map as lines of text plus a short summary."""
    world = generate_world(world_cfg, RandomSource(seed).gen)
    reachable = world.reachable_from(*world.nest_position)

    lines: list[str] = []
    for y in range(world.height):
        row: list[str] = []
        for x in range(world.width):
            tile = world.terrain[y, x]
            amount = int(world.food[y, x])
            if tile == TileType.OBSTACLE:
                row.append("#")
            elif tile == TileType.NEST:
                row.append("N")
            elif amount:
                row.append(str(amount) if amount < 10 else "*")
            elif not reachable[y, x]:
                row.append(",")
            else:
                row.append(".")
        lines.append("".join(row))

    walls = float((world.terrain == TileType.OBSTACLE).mean())
    sealed = int(((world.terrain == TileType.EMPTY) & ~reachable).sum())
    food_cells = int((world.food > 0).sum())
    lines.append("")
    lines.append(
        f"seed={seed}  size={world.width}x{world.height}  walls={walls:.1%}  "
        f"food={world.food_total()} units on {food_cells} cells  sealed-off floor={sealed}"
    )
    return "\n".join(lines)


def main() -> None:
    """Parse arguments and print the map."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default="configs/default.toml")
    parser.add_argument("--seed", type=int, default=None, help="override the config seed")
    args = parser.parse_args()

    cfg = load_config(args.config)
    seed = cfg.seed if args.seed is None else args.seed
    print(render(cfg.world, seed))


if __name__ == "__main__":
    np.set_printoptions(linewidth=200)
    main()
