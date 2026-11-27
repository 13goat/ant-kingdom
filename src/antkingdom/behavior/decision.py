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

from antkingdom.communication.messages import Message, MessageKind
from antkingdom.entities.ant import Cell, Role, Task


class Action(IntEnum):
    """Everything a worker can ask the engine to do in one tick."""

    MOVE_TO = 0  # take one step along a route to `goal`
    EXPLORE = 1  # take one wandering step
    COLLECT = 2  # pick up food from the current cell
    DEPOSIT = 3  # put carried food into the colony store
    REST = 4  # recover energy on the nest
    FOLLOW_TRAIL = 5  # step onto the adjacent cell in `goal` (uphill on the pheromone)
    ATTACK = 6  # soldier strikes the predator next to it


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
    # Phase 2 senses. None / empty whenever the feature is switched off, so the
    # Phase 1 rules see exactly the observation they always did.
    trail_here: float | None = None  # pheromone on this cell
    trail_step: Cell | None = None  # neighbour with the strongest trail, if uphill
    inbox: tuple[Message, ...] = ()  # messages delivered this tick
    # v1.2.0 senses. Defaults reproduce v1.1.0 exactly when the features are off.
    role: Role = Role.WORKER
    predator: Cell | None = None  # nearest predator in sight
    return_ratio: float | None = None  # the queen's energy threshold override (CONSERVE)
    call_kind: MessageKind | None = None  # a call this ant is still answering
    call_target: Cell | None = None

    def to_dict(self) -> dict[str, Any]:
        """Flatten for the decision log."""
        extra: dict[str, Any] = {}
        if self.trail_here is not None:
            extra["trail_here"] = round(self.trail_here, 4)
            extra["trail_step"] = list(self.trail_step) if self.trail_step else None
        if self.role is not Role.WORKER:
            extra["role"] = self.role.name
        if self.predator is not None:
            extra["predator"] = list(self.predator)
        if self.call_kind is not None:
            extra["answering"] = [self.call_kind.name, list(self.call_target or ())]
        if self.inbox:
            extra["inbox"] = [
                {"from": m.sender, "kind": m.kind.name, "payload": m.payload} for m in self.inbox
            ]
        return extra | {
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
    announce: bool = False  # tell nearby ants about the food just found (FOOD_FOUND)
    start_cooldown: bool = False  # ignore trail for a while: it led nowhere
    heeded: Message | None = None  # the message this decision acted on, if any
    alarm: Cell | None = None  # raise DANGER about a predator at this cell
    avoid: Cell | None = None  # a threat to keep clear of while moving (danger.flee_avoid)
    call_for_help: Cell | None = None  # soldier: NEED_HELP at this cell
    clear_call: bool = False  # the call being answered is done (arrived, or superseded)


class Policy(Protocol):
    """Anything that can turn an Observation into a Decision.

    Implementations must be pure: no randomness, no mutation, no I/O.
    The engine owns all of those. One exception (ADR 0025 rev 2): a learned brain
    may sample its choices from a random stream it owns and seeds, so that its runs
    are still exactly reproducible. It never touches the world's stream.
    """

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        """Choose this tick's action for one ant."""
        ...
