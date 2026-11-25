"""A predator's state. Plain data; the rules that move it live in `danger/`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class Predator:
    """One predator (ADR 0013)."""

    id: int
    x: int
    y: int
    health: float
    dx: int = 1  # heading for the random walk
    dy: int = 0
    alive: bool = True
    kills: int = 0
    idle_ticks: int = 0  # ticks since its last kill (or spawn); see give_up_ticks
    left: bool = False  # gave up and left the map (alive is then False too)
    busy: int = 0  # ticks left eating or entering (handling_ticks); no move, no catch

    def to_dict(self) -> dict[str, Any]:
        """Snapshot form."""
        return {
            "id": self.id,
            "x": self.x,
            "y": self.y,
            "health": self.health,
            "dx": self.dx,
            "dy": self.dy,
            "alive": self.alive,
            "kills": self.kills,
            "idle_ticks": self.idle_ticks,
            "left": self.left,
            "busy": self.busy,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Predator:
        """Inverse of to_dict. Snapshots from v1.2.0 lack idle_ticks/left: defaults apply."""
        return cls(**data)
