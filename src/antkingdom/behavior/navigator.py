"""Turns "go to that cell" and "wander" into one concrete step.

Two interchangeable strategies for reaching a goal, selected by config:

    astar   follow a cached shortest path                     (the real pathfinder)
    greedy  step to whichever neighbour is closer to the goal (the baseline)

Greedy is kept on purpose. It gets stuck behind concave walls, and that
failure is *measurable* — it is what lets us put a number on what A* buys.
"""

from __future__ import annotations

from numpy.random import Generator

from antkingdom.config.models import ColonyConfig
from antkingdom.entities.ant import Ant, Cell
from antkingdom.pathfinding.astar import NEIGHBOURS, PathCache
from antkingdom.world.grid import World

# Random steps a greedy ant takes after hitting a dead end, to shake it loose.
GREEDY_DETOUR_STEPS = 8


class Navigator:
    """Chooses the next cell for an ant. Owns the path cache.

    The navigator is the one place outside `entities` that writes to an ant:
    it maintains the ant's `path`, `path_index`, `path_goal` and `detour`
    fields, which exist solely for its use.
    """

    def __init__(self, world: World, cfg: ColonyConfig) -> None:
        """Bind to one world and pick the strategy named in the config."""
        self._world = world
        self._mode = cfg.pathfinding
        self._persistence = cfg.explore_persistence
        self.cache = PathCache(world, cfg.path_cache_size)

    # ------------------------------------------------------------ to a goal

    def step_towards(self, ant: Ant, goal: Cell, gen: Generator) -> Cell | None:
        """Next cell on the way to `goal`, or None if the ant should stay put.

        Returns None when already at the goal, or when no move is possible.
        """
        if (ant.x, ant.y) == goal:
            return None
        if self._mode == "astar":
            return self._astar_step(ant, goal, gen)
        return self._greedy_step(ant, goal, gen)

    def _astar_step(self, ant: Ant, goal: Cell, gen: Generator) -> Cell | None:
        """Advance one cell along a shortest path, planning it if needed."""
        position = (ant.x, ant.y)
        path = ant.path
        if (
            path is None
            or ant.path_goal != goal
            or ant.path_index >= len(path) - 1
            or path[ant.path_index] != position
        ):
            path = self.cache.find(position, goal)
            if path is None or len(path) < 2:
                # Unreachable goal. Food is only ever placed on reachable
                # cells, so this is a safety net rather than a normal case.
                ant.path = None
                ant.path_goal = None
                return self.explore_step(ant, gen)
            ant.path = path
            ant.path_goal = goal
            ant.path_index = 0
        ant.path_index += 1
        return path[ant.path_index]

    def _greedy_step(self, ant: Ant, goal: Cell, gen: Generator) -> Cell | None:
        """Step to the neighbour nearest the goal; wander briefly when stuck."""
        if ant.detour > 0:
            ant.detour -= 1
            return self.explore_step(ant, gen)

        x, y = ant.x, ant.y
        gx, gy = goal
        best_distance = abs(x - gx) + abs(y - gy)
        best: Cell | None = None
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if not self._world.is_walkable(nx, ny):
                continue
            distance = abs(nx - gx) + abs(ny - gy)
            if distance < best_distance:
                best_distance = distance
                best = (nx, ny)
        if best is not None:
            return best

        # No neighbour is closer: a wall is in the way.
        ant.detour = GREEDY_DETOUR_STEPS
        return self.explore_step(ant, gen)

    # -------------------------------------------------------------- wander

    def explore_step(self, ant: Ant, gen: Generator) -> Cell | None:
        """One step of a correlated random walk.

        Usually keeps the current heading (so ants cover ground instead of
        jittering in place); otherwise turns, avoiding a U-turn unless it is
        the only way out. Always draws exactly two random numbers, so the
        position in the random stream never depends on which branch ran.
        """
        keep_roll = gen.random()
        turn_roll = gen.random()

        x, y = ant.x, ant.y
        walkable = self._world.is_walkable
        forward = (x + ant.dx, y + ant.dy)
        if keep_roll < self._persistence and walkable(*forward):
            return forward

        options = [(x + dx, y + dy) for dx, dy in NEIGHBOURS if walkable(x + dx, y + dy)]
        if not options:
            return None
        backward = (x - ant.dx, y - ant.dy)
        choices = [cell for cell in options if cell != backward] or options
        return choices[min(int(turn_roll * len(choices)), len(choices) - 1)]
