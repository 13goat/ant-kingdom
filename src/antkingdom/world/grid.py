"""World state as two NumPy layers: what a cell *is*, and how much food it holds.

Indexing convention (decided once, used everywhere — see ADR 0001):
    arrays are indexed  [y, x]   (row, column)
    public methods take (x, y)   (the way humans say coordinates)
Mixing these up mirrors the map and lets ants walk through walls, so every
conversion happens inside this file and nowhere else.
"""

from __future__ import annotations

from collections import deque
from enum import IntEnum

import numpy as np


class TileType(IntEnum):
    """What a cell is. Stored as int8, so values must stay within -128..127."""

    EMPTY = 0
    OBSTACLE = 1
    NEST = 2


class World:
    """Terrain and food for one simulation.

    Two separate layers rather than one, because they answer different
    questions: terrain is a *category* (wall / floor / nest) that rarely
    changes, food is a *quantity* that changes every time an ant picks some up.
    """

    def __init__(
        self,
        terrain: np.ndarray,
        food: np.ndarray,
        nest_position: tuple[int, int],
    ) -> None:
        """Wrap prepared layers. Use `generate_world` rather than calling this directly.

        Raises:
            ValueError: if the layers disagree in shape or have the wrong dtype.
        """
        if terrain.shape != food.shape:
            raise ValueError(f"terrain {terrain.shape} and food {food.shape} shapes differ")
        if terrain.dtype != np.int8:
            raise ValueError(f"terrain must be int8, got {terrain.dtype}")
        if food.dtype != np.int32:
            raise ValueError(f"food must be int32, got {food.dtype}")

        self.terrain = terrain
        self.food = food
        self.nest_position = nest_position
        # Third layer (Phase 2): food-trail pheromone. Stays all-zero when unused.
        self.trail = np.zeros(terrain.shape, dtype=np.float32)
        # Centres of the food clusters, as generated. Used only to measure when
        # each source is first discovered; never read by ants.
        self.food_sources: list[tuple[int, int]] = []
        # Bumped whenever terrain changes, so path caches know to drop themselves.
        self.version = 0
        self._rebuild_lookups()

    def _rebuild_lookups(self) -> None:
        """Plain-Python copies of the terrain for the per-ant hot loop.

        Indexing a nested list is several times faster than indexing a NumPy
        array one scalar at a time, and the engine asks "walkable?" millions
        of times per run. Terrain changes are rare, so we pay on write.
        """
        self._walkable: list[list[bool]] = (self.terrain != TileType.OBSTACLE).tolist()
        self._nest: list[list[bool]] = (self.terrain == TileType.NEST).tolist()

    def set_tile(self, x: int, y: int, tile: TileType) -> None:
        """Change one cell's type. The only sanctioned way to edit terrain."""
        if not self.in_bounds(x, y):
            raise ValueError(f"({x}, {y}) is outside the {self.width}x{self.height} world")
        self.terrain[y, x] = tile
        self.version += 1
        self._rebuild_lookups()

    # ------------------------------------------------------------ geometry

    @property
    def height(self) -> int:
        """Number of rows."""
        return int(self.terrain.shape[0])

    @property
    def width(self) -> int:
        """Number of columns."""
        return int(self.terrain.shape[1])

    def in_bounds(self, x: int, y: int) -> bool:
        """True if (x, y) lies inside the grid."""
        return 0 <= x < self.width and 0 <= y < self.height

    def tile(self, x: int, y: int) -> TileType:
        """The tile type at (x, y). Caller must check bounds first."""
        return TileType(int(self.terrain[y, x]))

    def is_walkable(self, x: int, y: int) -> bool:
        """True if an ant may stand on (x, y). Out-of-bounds is never walkable."""
        return 0 <= x < self.width and 0 <= y < self.height and self._walkable[y][x]

    def is_nest(self, x: int, y: int) -> bool:
        """True if (x, y) is a nest tile."""
        return 0 <= x < self.width and 0 <= y < self.height and self._nest[y][x]

    def nest_cells(self) -> list[tuple[int, int]]:
        """Every nest tile as (x, y), in stable row-major order."""
        return [(int(x), int(y)) for y, x in np.argwhere(self.terrain == TileType.NEST)]

    # ---------------------------------------------------------------- food

    def food_at(self, x: int, y: int) -> int:
        """Units of food on (x, y); zero when out of bounds."""
        return int(self.food[y, x]) if self.in_bounds(x, y) else 0

    def take_food(self, x: int, y: int, amount: int = 1) -> int:
        """Remove up to `amount` units from (x, y).

        Returns:
            How many units were actually taken — possibly fewer than asked,
            possibly zero if another ant got there first. Callers must use the
            return value, never assume they received `amount`.

        Raises:
            ValueError: if amount is negative.
        """
        if amount < 0:
            raise ValueError(f"amount must be >= 0, got {amount}")
        available = self.food_at(x, y)
        taken = min(available, amount)
        if taken:
            self.food[y, x] -= taken
        return taken

    def add_food(self, x: int, y: int, amount: int) -> None:
        """Put food down on (x, y) — used when a carrying ant dies.

        Raises:
            ValueError: if the cell is not walkable or amount is negative.
        """
        if amount < 0:
            raise ValueError(f"amount must be >= 0, got {amount}")
        if not self.is_walkable(x, y):
            raise ValueError(f"cannot place food on non-walkable cell ({x}, {y})")
        self.food[y, x] += amount

    def food_total(self) -> int:
        """All food still lying in the world."""
        return int(self.food.sum())

    # ----------------------------------------------------------- pheromone

    def trail_at(self, x: int, y: int) -> float:
        """Trail strength on (x, y); zero when out of bounds."""
        return float(self.trail[y, x]) if self.in_bounds(x, y) else 0.0

    def refresh_trail(self, x: int, y: int, amount: float) -> float:
        """Raise the trail on (x, y) to at least `amount`; never add on top.

        Refreshing instead of accumulating keeps the gradient intact: the trail
        along a busy path stays highest near the food however many ants pass.
        (Accumulation saturated every cell of a busy path at the cap and left
        followers stranded mid-path — see ADR 0008, revision 1.)

        Returns:
            How much the cell actually rose (0 if it was already that strong).
        """
        if amount <= 0.0 or not self.in_bounds(x, y):
            return 0.0
        before = float(self.trail[y, x])
        if amount <= before:
            return 0.0
        self.trail[y, x] = amount
        return float(self.trail[y, x]) - before

    def evaporate(self, rate: float, floor: float) -> None:
        """Every cell loses `rate` of its trail; values below `floor` vanish.

        The floor matters: without it, exponential decay never reaches zero,
        old trails linger as invisible noise, and the hash would depend on
        float residue nobody can see.
        """
        self.trail *= np.float32(1.0 - rate)
        self.trail[self.trail < floor] = 0.0

    def trail_total(self) -> float:
        """Sum of all trail in the world."""
        return float(self.trail.sum(dtype=np.float64))

    # -------------------------------------------------------- connectivity

    def reachable_from(self, x: int, y: int) -> np.ndarray:
        """Boolean mask of every cell reachable from (x, y) by 4-way moves.

        Breadth-first flood fill over walkable cells. Used by the generator to
        guarantee that every food cell can actually be reached from the nest.
        """
        mask = np.zeros(self.terrain.shape, dtype=bool)
        if not self.is_walkable(x, y):
            return mask
        mask[y, x] = True
        queue: deque[tuple[int, int]] = deque([(x, y)])
        while queue:
            cx, cy = queue.popleft()
            for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if self.is_walkable(nx, ny) and not mask[ny, nx]:
                    mask[ny, nx] = True
                    queue.append((nx, ny))
        return mask

    # ------------------------------------------------------------ identity

    def fingerprint(self) -> bytes:
        """Raw bytes of both layers, for the simulation's state hash."""
        return self.terrain.tobytes() + self.food.tobytes()
