"""One ant's state. Plain data — the rules that change it live in Colony."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Any

Cell = tuple[int, int]


class Role(IntEnum):
    """What kind of ant this is. Nurses arrive in Phase 6."""

    QUEEN = 0
    WORKER = 1
    SCOUT = 2  # explores and announces food; never carries (ADR 0012)
    SOLDIER = 3  # patrols the nest and fights predators (ADR 0012)


class Task(IntEnum):
    """What a worker is currently doing — the states of its state machine."""

    EXPLORING = 0
    GOING_TO_FOOD = 1
    RETURNING = 2
    RESTING = 3
    DEAD = 4
    GUARDING = 5  # soldier patrolling near the nest
    FIGHTING = 6  # soldier heading for, or striking, a predator


@dataclass(slots=True)
class Ant:
    """State of a single ant.

    `slots=True` removes the per-instance dict: less memory and faster
    attribute access, which matters when the engine touches every ant every tick.

    Path fields belong to the navigator: `path` is a shared immutable tuple
    from the path cache, and `path_index` is this ant's own position in it.
    """

    id: int
    role: Role
    x: int
    y: int
    home: Cell
    energy: float
    health: float
    task: Task = Task.EXPLORING
    age: int = 0
    carrying: int = 0
    dx: int = 1  # heading, used by exploration to keep walking straight
    dy: int = 0
    memory: Cell | None = None  # last known food location
    path: tuple[Cell, ...] | None = None
    path_index: int = 0
    path_goal: Cell | None = None
    detour: int = 0  # greedy mode: random steps left after getting stuck
    trip_start: int = 0  # tick this foraging trip began
    trail_steps: int = 0  # steps walked since picking up food (pheromone gradient)
    trail_cooldown: int = 0  # ticks left ignoring trail after a dead end
    alarm_cooldown: int = 0  # ticks before this ant may raise DANGER again
    # A call this ant is answering (DANGER, NEED_HELP, PROTECT_QUEEN, RETURN_HOME),
    # kept until it arrives — a message lives one tick, the errand does not.
    call_kind: int | None = None
    call_target: Cell | None = None
    alive: bool = True
    death_cause: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialise for snapshots. Lists stand in for tuples (JSON has no tuples)."""
        return {
            "id": self.id,
            "role": int(self.role),
            "x": self.x,
            "y": self.y,
            "home": list(self.home),
            "energy": self.energy,
            "health": self.health,
            "task": int(self.task),
            "age": self.age,
            "carrying": self.carrying,
            "dx": self.dx,
            "dy": self.dy,
            "memory": list(self.memory) if self.memory is not None else None,
            "path": [list(c) for c in self.path] if self.path is not None else None,
            "path_index": self.path_index,
            "path_goal": list(self.path_goal) if self.path_goal is not None else None,
            "detour": self.detour,
            "trip_start": self.trip_start,
            "trail_steps": self.trail_steps,
            "trail_cooldown": self.trail_cooldown,
            "alarm_cooldown": self.alarm_cooldown,
            "call_kind": self.call_kind,
            "call_target": list(self.call_target) if self.call_target is not None else None,
            "alive": self.alive,
            "death_cause": self.death_cause,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Ant:
        """Inverse of to_dict."""
        return cls(
            id=data["id"],
            role=Role(data["role"]),
            x=data["x"],
            y=data["y"],
            home=tuple(data["home"]),
            energy=data["energy"],
            health=data["health"],
            task=Task(data["task"]),
            age=data["age"],
            carrying=data["carrying"],
            dx=data["dx"],
            dy=data["dy"],
            memory=tuple(data["memory"]) if data["memory"] is not None else None,
            path=tuple(tuple(c) for c in data["path"]) if data["path"] is not None else None,
            path_index=data["path_index"],
            path_goal=tuple(data["path_goal"]) if data["path_goal"] is not None else None,
            detour=data["detour"],
            trip_start=data["trip_start"],
            trail_steps=data["trail_steps"],
            trail_cooldown=data["trail_cooldown"],
            alarm_cooldown=data["alarm_cooldown"],
            call_kind=data["call_kind"],
            call_target=tuple(data["call_target"]) if data["call_target"] is not None else None,
            alive=data["alive"],
            death_cause=data["death_cause"],
        )
