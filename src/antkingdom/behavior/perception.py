"""Builds the Observation an ant decides from. Strictly read-only."""

from __future__ import annotations

import numpy as np

from antkingdom.behavior.decision import Observation
from antkingdom.config.models import ColonyConfig
from antkingdom.entities.ant import Ant, Cell, Task
from antkingdom.world.grid import World


class Perception:
    """Turns (ant, world) into an Observation.

    Phase 1 simplification: sight passes through walls. An ant "sees" any food
    inside its perception square. Line of sight is deferred until something
    depends on it.
    """

    def __init__(self, world: World, cfg: ColonyConfig) -> None:
        """Bind to one world and one colony's sensing parameters."""
        self._world = world
        self._radius = cfg.perception_radius
        self._energy_max = cfg.energy_max
        self._health_max = cfg.health_max
        self._capacity = cfg.carry_capacity

    def observe(self, ant: Ant) -> Observation:
        """Snapshot what `ant` can perceive right now."""
        world = self._world
        x, y = ant.x, ant.y
        # Looking for food is the expensive part, so skip it when the answer
        # cannot matter: a full or resting ant is not going to chase food.
        looking = ant.carrying < self._capacity and ant.task is not Task.RESTING
        return Observation(
            ant_id=ant.id,
            x=x,
            y=y,
            energy_ratio=ant.energy / self._energy_max,
            health_ratio=ant.health / self._health_max,
            carrying=ant.carrying,
            task=ant.task,
            at_nest=world.is_nest(x, y),
            food_here=int(world.food[y, x]),
            visible_food=self.nearest_food(x, y) if looking else None,
            memory=ant.memory,
            home=ant.home,
        )

    def nearest_food(self, x: int, y: int) -> Cell | None:
        """Closest food cell within the perception square, or None.

        "Closest" is Manhattan distance; ties break on (y, x) so the answer
        never depends on iteration order.
        """
        r = self._radius
        food = self._world.food
        y0, x0 = max(y - r, 0), max(x - r, 0)
        window = food[y0 : y + r + 1, x0 : x + r + 1]
        if not window.any():
            return None
        ys, xs = np.nonzero(window)
        best: tuple[int, int, int] | None = None
        for wy, wx in zip(ys.tolist(), xs.tolist(), strict=True):
            fy, fx = wy + y0, wx + x0
            candidate = (abs(fx - x) + abs(fy - y), fy, fx)
            if best is None or candidate < best:
                best = candidate
        assert best is not None
        return (best[2], best[1])
