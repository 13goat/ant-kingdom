"""Observation -> a fixed-length vector of numbers the network reads (ADR 0025).

Every feature is computed from the Observation and the config alone, so the
network knows nothing the rule-based policy did not know. Positions are made
*relative to the ant* (egocentric): "food 3 cells east" means the same thing
anywhere on the map, which is what lets one policy work on maps it never saw.

Every value lies in [-1, 1]. The list is versioned: a saved network records the
version and names it was trained with, and refuses to load against another list.

Deliberately absent: the tick. The rules do not know the time, and a policy
that does could learn "stop resting near the end of the episode", which games
the 1,200-tick score without being a better forager.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

from antkingdom.behavior.decision import Observation
from antkingdom.config.models import SimulationConfig
from antkingdom.entities.ant import Task
from antkingdom.learning.options import OptionSet

FEATURE_VERSION = 1

FEATURE_NAMES: tuple[str, ...] = (
    "energy",  # energy / energy_max
    "health",  # health / health_max
    "load",  # carrying / capacity
    "at_nest",
    "food_here",  # food on this cell, as a share of the carrying capacity (capped at 1)
    "task_exploring",  # the task the ant is in (its last choice), one-hot
    "task_going_to_food",
    "task_returning",
    "task_resting",
    "sees_food",  # food within the perception radius
    "food_dx",  # / perception radius
    "food_dy",
    "food_dist",  # Manhattan / (2 x radius)
    "has_memory",
    "memory_dx",  # / world width
    "memory_dy",  # / world height
    "memory_dist",  # Manhattan / (width + height)
    "memory_here",  # standing on the remembered cell
    "home_dx",  # / world width
    "home_dy",  # / world height
    "home_dist",  # Manhattan / (width + height)
    "energy_spare",  # (steps the energy allows - steps home) / steps of a full tank
    "trail_here",  # tanh(trail / deposit)
    "trail_rises",  # a neighbour's trail is stronger (the ant could follow it)
    "has_tip",  # another ant announced food the rules would heed
    "tip_dx",  # / world width
    "tip_dy",
    "tip_dist",  # Manhattan / (width + height)
)
N_FEATURES = len(FEATURE_NAMES)

_TASK_SLOT = {
    Task.EXPLORING: 5,
    Task.GOING_TO_FOOD: 6,
    Task.RETURNING: 7,
    Task.RESTING: 8,
}


class FeatureEncoder:
    """Turns Observations into feature vectors for one simulation's config."""

    def __init__(self, cfg: SimulationConfig, options: OptionSet | None = None) -> None:
        """Capture the scales every feature is divided by.

        Args:
            cfg: the simulation config (world E1).
            options: the option set, for its definition of the heeded tip.
        """
        self._options = options or OptionSet(cfg)
        self._w = float(cfg.world.width)
        self._h = float(cfg.world.height)
        self._span = self._w + self._h
        self._radius = float(cfg.colony.perception_radius)
        self._capacity = float(cfg.colony.carry_capacity)
        self._steps_per_energy = cfg.colony.energy_max / cfg.colony.energy_per_move
        self._deposit = cfg.pheromone.deposit

    def encode(self, obs: Observation) -> np.ndarray:
        """One observation -> float64 vector of length N_FEATURES."""
        f = np.zeros(N_FEATURES, dtype=np.float64)
        self._fill(obs, f)
        return f

    def encode_batch(self, observations: Sequence[Observation]) -> np.ndarray:
        """Many observations -> (n, N_FEATURES) float64 matrix."""
        out = np.zeros((len(observations), N_FEATURES), dtype=np.float64)
        for row, obs in zip(out, observations, strict=True):
            self._fill(obs, row)
        return out

    def _fill(self, obs: Observation, f: np.ndarray) -> None:
        x, y = obs.x, obs.y
        w, h, span = self._w, self._h, self._span
        f[0] = obs.energy_ratio
        f[1] = obs.health_ratio
        f[2] = obs.carrying / self._capacity
        f[3] = 1.0 if obs.at_nest else 0.0
        f[4] = min(1.0, obs.food_here / self._capacity)
        slot = _TASK_SLOT.get(obs.task)
        if slot is not None:
            f[slot] = 1.0
        if obs.visible_food is not None:
            dx, dy = obs.visible_food[0] - x, obs.visible_food[1] - y
            f[9] = 1.0
            f[10] = dx / self._radius
            f[11] = dy / self._radius
            f[12] = (abs(dx) + abs(dy)) / (2.0 * self._radius)
        if obs.memory is not None:
            dx, dy = obs.memory[0] - x, obs.memory[1] - y
            f[13] = 1.0
            f[14] = dx / w
            f[15] = dy / h
            f[16] = (abs(dx) + abs(dy)) / span
            f[17] = 1.0 if dx == 0 and dy == 0 else 0.0
        hdx, hdy = obs.home[0] - x, obs.home[1] - y
        home_steps = abs(hdx) + abs(hdy)
        f[18] = hdx / w
        f[19] = hdy / h
        f[20] = home_steps / span
        spare = obs.energy_ratio * self._steps_per_energy - home_steps
        f[21] = min(1.0, max(-1.0, spare / self._steps_per_energy))
        if obs.trail_here is not None:
            f[22] = math.tanh(obs.trail_here / self._deposit)
        f[23] = 1.0 if obs.trail_step is not None else 0.0
        tip = self._options.tip(obs) if obs.inbox else None
        if tip is not None and tip.payload is not None:
            dx, dy = tip.payload[0] - x, tip.payload[1] - y
            f[24] = 1.0
            f[25] = dx / w
            f[26] = dy / h
            f[27] = (abs(dx) + abs(dy)) / span
