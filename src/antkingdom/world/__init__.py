"""The grid world: terrain, food, and the nest.

The world knows nothing about ants. It answers questions like "is this cell
walkable?" and "how much food is here?" — which lets it be tested without a
single ant, and lets several colonies share one world in Phase 8.
"""

from antkingdom.world.generator import generate_world
from antkingdom.world.grid import TileType, World

__all__ = ["TileType", "World", "generate_world"]
