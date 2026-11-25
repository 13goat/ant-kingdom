"""Builds the Observation an ant decides from. Strictly read-only."""

from __future__ import annotations

import numpy as np

from antkingdom.behavior.decision import Observation
from antkingdom.communication.messages import Message, MessageKind
from antkingdom.config.models import ColonyConfig, PheromoneConfig, RolesConfig
from antkingdom.entities.ant import Ant, Cell, Role, Task
from antkingdom.pathfinding.astar import NEIGHBOURS
from antkingdom.world.grid import World


class Perception:
    """Turns (ant, world) into an Observation.

    Phase 1 simplification: sight passes through walls. An ant "sees" any food
    inside its perception square. Line of sight is deferred until something
    depends on it.
    """

    def __init__(
        self,
        world: World,
        cfg: ColonyConfig,
        pheromone: PheromoneConfig | None = None,
        roles: RolesConfig | None = None,
    ) -> None:
        """Bind to one world and one colony's sensing parameters.

        Args:
            world: the grid to look at.
            cfg: colony sensing parameters (radius, capacity, energy scale).
            pheromone: trail settings; None or disabled means ants cannot smell trail.
        """
        self._world = world
        self._smell = pheromone is not None and pheromone.enabled
        self._trail_threshold = pheromone.follow_threshold if pheromone is not None else 0.0
        self._radius = cfg.perception_radius
        self._scout_radius = roles.scout_perception_radius if roles is not None else self._radius
        self._energy_max = cfg.energy_max
        self._health_max = cfg.health_max
        self._capacity = cfg.carry_capacity

    def observe(
        self,
        ant: Ant,
        inbox: tuple[Message, ...] = (),
        predators: tuple[Cell, ...] = (),
        return_ratio: float | None = None,
    ) -> Observation:
        """Snapshot what `ant` can perceive right now.

        Args:
            ant: the observer.
            inbox: messages delivered to this ant this tick (empty when signals are off).
            predators: positions of living predators (empty when danger is off).
            return_ratio: the queen's energy threshold override, if any.
        """
        world = self._world
        x, y = ant.x, ant.y
        radius = self._scout_radius if ant.role is Role.SCOUT else self._radius
        # Looking for food is the expensive part, so skip it when the answer
        # cannot matter: a full or resting ant is not going to chase food.
        looking = ant.carrying < self._capacity and ant.task is not Task.RESTING
        trail_here: float | None = None
        trail_step: Cell | None = None
        if self._smell and looking and ant.trail_cooldown == 0:
            trail_here, trail_step = self._sniff(x, y)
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
            visible_food=self.nearest_food(x, y, radius) if looking else None,
            memory=ant.memory,
            home=ant.home,
            trail_here=trail_here,
            trail_step=trail_step,
            inbox=inbox,
            role=ant.role,
            predator=self._nearest(x, y, predators, radius) if predators else None,
            return_ratio=return_ratio,
            call_kind=MessageKind(ant.call_kind) if ant.call_kind is not None else None,
            call_target=ant.call_target,
        )

    @staticmethod
    def _nearest(x: int, y: int, cells: tuple[Cell, ...], radius: int) -> Cell | None:
        """Closest cell within the perception square; ties on (y, x)."""
        best: tuple[int, int, int] | None = None
        for cx, cy in cells:
            if max(abs(cx - x), abs(cy - y)) > radius:
                continue
            key = (abs(cx - x) + abs(cy - y), cy, cx)
            if best is None or key < best:
                best = key
        return (best[2], best[1]) if best is not None else None

    def _sniff(self, x: int, y: int) -> tuple[float, Cell | None]:
        """Trail on this cell, and the neighbour to step to if the trail rises there.

        A neighbour qualifies only if its trail is at least the follow threshold
        *and* stronger than here, so following always climbs the gradient and
        stops at the top. Ties keep the first neighbour in the fixed E, W, S, N
        order — deterministic, no randomness.
        """
        world = self._world
        threshold = self._trail_threshold
        here = world.trail_at(x, y)
        best: Cell | None = None
        best_value = 0.0
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if not world.is_walkable(nx, ny):
                continue
            value = world.trail_at(nx, ny)
            # strictly greater than the running best: the first of equals wins
            if value >= threshold and value > here and value > best_value:
                best_value = value
                best = (nx, ny)
        return here, best

    def nearest_food(self, x: int, y: int, radius: int | None = None) -> Cell | None:
        """Closest food cell within the perception square, or None.

        "Closest" is Manhattan distance; ties break on (y, x) so the answer
        never depends on iteration order.
        """
        r = self._radius if radius is None else radius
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
