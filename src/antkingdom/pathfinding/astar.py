"""A* shortest paths on the 4-connected grid, plus a bounded path cache.

A* is breadth-first search with two upgrades:

    1. a priority queue, so the most promising cell is expanded first
    2. a heuristic h(cell) — a guess of the distance still to go

Each cell is ranked by  f = g + h  where g is the cost paid so far. With
4-way moves of cost 1, Manhattan distance never overestimates the true
remaining cost ("admissible"), which is exactly the condition under which A*
is guaranteed to return a shortest path.

Determinism: ties in f are broken by (h, y, x), and neighbours are visited in
a fixed order, so the same (start, goal) always yields the same path. That is
what lets a loaded snapshot recompute a path and get the identical one.
"""

from __future__ import annotations

import heapq
from collections import OrderedDict

from antkingdom.world.grid import World

Cell = tuple[int, int]
Path = tuple[Cell, ...]

# Fixed visiting order: east, west, south, north. (dx, dy)
NEIGHBOURS: tuple[Cell, ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))


def manhattan(a: Cell, b: Cell) -> int:
    """Grid distance with 4-way movement and no obstacles."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(world: World, start: Cell, goal: Cell) -> Path | None:
    """Shortest 4-connected path from start to goal, both ends included.

    Args:
        world: the grid to search.
        start: (x, y) to begin from.
        goal: (x, y) to reach.

    Returns:
        A tuple of cells `(start, ..., goal)`, a one-cell tuple when
        start == goal, or None if the goal cannot be reached.
    """
    if not world.is_walkable(*start) or not world.is_walkable(*goal):
        return None
    if start == goal:
        return (start,)

    gx, gy = goal
    walkable = world.is_walkable
    # Heap entries: (f, h, y, x, g). Stale entries are skipped via best_g.
    open_heap: list[tuple[int, int, int, int, int]] = []
    h0 = abs(start[0] - gx) + abs(start[1] - gy)
    heapq.heappush(open_heap, (h0, h0, start[1], start[0], 0))
    best_g: dict[Cell, int] = {start: 0}
    came_from: dict[Cell, Cell] = {}

    while open_heap:
        _, _, y, x, g = heapq.heappop(open_heap)
        if (x, y) == goal:
            return _rebuild(came_from, start, goal)
        if g > best_g[(x, y)]:
            continue  # a cheaper route to this cell was already expanded
        next_g = g + 1
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if not walkable(nx, ny):
                continue
            neighbour = (nx, ny)
            known = best_g.get(neighbour)
            if known is not None and known <= next_g:
                continue
            best_g[neighbour] = next_g
            came_from[neighbour] = (x, y)
            h = abs(nx - gx) + abs(ny - gy)
            heapq.heappush(open_heap, (next_g + h, h, ny, nx, next_g))
    return None


def _rebuild(came_from: dict[Cell, Cell], start: Cell, goal: Cell) -> Path:
    """Walk the came_from links backwards from goal to start."""
    cells = [goal]
    while cells[-1] != start:
        cells.append(came_from[cells[-1]])
    cells.reverse()
    return tuple(cells)


class PathCache:
    """Remembers computed paths, keyed by (start, goal). Bounded, LRU-evicted.

    Paths are stored as tuples: immutable, so many ants can share one cached
    path safely — each ant keeps its own index into it. (A cached *list* that
    one ant pops from would silently corrupt every other ant's route.)

    The cache watches `world.version` and empties itself when terrain changes.
    """

    def __init__(self, world: World, capacity: int) -> None:
        """Create a cache for one world. capacity == 0 disables caching."""
        self._world = world
        self._capacity = capacity
        self._version = world.version
        self._paths: OrderedDict[tuple[Cell, Cell], Path | None] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def find(self, start: Cell, goal: Cell) -> Path | None:
        """Return the shortest path, computing and remembering it if needed."""
        if self._version != self._world.version:
            self._paths.clear()
            self._version = self._world.version

        key = (start, goal)
        if key in self._paths:
            self._paths.move_to_end(key)
            self.hits += 1
            return self._paths[key]

        self.misses += 1
        path = astar(self._world, start, goal)
        if self._capacity > 0:
            self._paths[key] = path
            if len(self._paths) > self._capacity:
                self._paths.popitem(last=False)
        return path

    def __len__(self) -> int:
        return len(self._paths)
