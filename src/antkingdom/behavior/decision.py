"""The data that flows through one tick: what an ant sees, and what it chooses.

    world + ant  ──Perception──▶  Observation  ──Policy──▶  Decision  ──Engine──▶  world changes

Both ends of the policy are plain data. That is deliberate: in Phase 4 the
rule-based policy is swapped for a neural network, and the only requirement is
that the replacement maps an Observation to a Decision. Nothing else moves.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Protocol

from antkingdom.entities.ant import Cell, Task


class Action(IntEnum):
    """Everything a worker can ask the engine to do in one tick."""

    MOVE_TO = 0  # take one step along a route to `goal`
    EXPLORE = 1  # take one wandering step
    COLLECT = 2  # pick up food from the current cell
    DEPOSIT = 3  # put carried food into the colony store
    REST = 4  # recover energy on the nest


class MemoryOp(IntEnum):
    """What to do with the ant's remembered food location."""

    KEEP = 0
    SET = 1
    FORGET = 2


@dataclass(slots=True, frozen=True)
class Observation:
    """Everything one ant knows at the start of a tick. Read-only."""

    ant_id: int
    x: int
    y: int
    energy_ratio: float  # energy / energy_max, 0..1
    health_ratio: float
    carrying: int
    task: Task
    at_nest: bool
    food_here: int
    visible_food: Cell | None  # nearest food within perception radius
    memory: Cell | None
    home: Cell

    def to_dict(self) -> dict[str, Any]:
        """Flatten for the decision log."""
        return {
            "position": [self.x, self.y],
            "energy_ratio": round(self.energy_ratio, 4),
            "health_ratio": round(self.health_ratio, 4),
            "carrying": self.carrying,
            "task": self.task.name,
            "at_nest": self.at_nest,
            "food_here": self.food_here,
            "visible_food": list(self.visible_food) if self.visible_food else None,
            "remembered_food": list(self.memory) if self.memory else None,
        }


@dataclass(slots=True, frozen=True)
class Decision:
    """One ant's choice for this tick, plus why it was made.

    `reasons` is only filled in for ants being explained; it stays empty for
    everyone else so the common case pays nothing for the feature.
    """

    action: Action
    task: Task  # the state the ant moves into
    goal: Cell | None = None  # for MOVE_TO
    memory_op: MemoryOp = MemoryOp.KEEP
    memory: Cell | None = None  # for MemoryOp.SET
    reasons: tuple[str, ...] = ()


class Policy(Protocol):
    """Anything that can turn an Observation into a Decision.

    Implementations must be pure: no randomness, no mutation, no I/O.
    The engine owns all of those.
    """

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        """Choose this tick's action for one ant."""
        ...
