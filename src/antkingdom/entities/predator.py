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
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Predator:
        """Inverse of to_dict."""
        return cls(**data)
