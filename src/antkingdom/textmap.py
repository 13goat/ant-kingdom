"""Draw a world (and optionally its ants) as text, for terminals and docs.

Legend:
    #  obstacle      N  nest      .  empty floor
    1-9 / *  food units on that cell (* = 10 or more)
    ,  floor that CANNOT be reached from the nest (sealed off by walls)
    a  an ant (when ants are drawn)
"""

from __future__ import annotations

from collections.abc import Iterable

from antkingdom.world import TileType, World


def render_world(world: World, ants: Iterable[tuple[int, int]] = ()) -> str:
    """Return the map as text plus a one-line summary."""
    reachable = world.reachable_from(*world.nest_position)
    ant_cells = set(ants)

    lines: list[str] = []
    for y in range(world.height):
        row: list[str] = []
        for x in range(world.width):
            tile = world.terrain[y, x]
            amount = int(world.food[y, x])
            if (x, y) in ant_cells:
                row.append("a")
            elif tile == TileType.OBSTACLE:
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
        f"size={world.width}x{world.height}  walls={walls:.1%}  "
        f"food={world.food_total()} units on {food_cells} cells  sealed-off floor={sealed}"
    )
    return "\n".join(lines)
