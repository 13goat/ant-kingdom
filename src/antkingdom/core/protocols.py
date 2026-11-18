"""Contracts between the simulation core and the outside world.

A Protocol is a *structural* interface: any class with matching methods
satisfies it, with no inheritance required. That keeps the core unaware of
who is listening, and makes test doubles three lines long.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MetricSink(Protocol):
    """Receives one aggregated sample per collection interval."""

    def record(self, tick: int, sample: dict[str, float]) -> None:
        """Store one sample. Must not raise; metrics are never critical."""
        ...


@runtime_checkable
class EventSink(Protocol):
    """Receives discrete things that happened, for the event log."""

    def emit(self, tick: int, kind: str, data: dict[str, Any]) -> None:
        """Record one event. Must not raise."""
        ...


class NullMetricSink:
    """Does nothing, correctly. See the Null Object pattern.

    Having this means the engine never needs `if self.metrics is not None`.
    One code path is one thing that can be wrong, instead of eight.
    """

    def record(self, tick: int, sample: dict[str, float]) -> None:
        return None


class NullEventSink:
    """Does nothing, correctly."""

    def emit(self, tick: int, kind: str, data: dict[str, Any]) -> None:
        return None


class ListEventSink:
    """Keeps events in memory. Used by tests and, later, the side panel.

    Bounded on purpose: a 100k-tick run must not grow without limit.
    """

    def __init__(self, capacity: int = 5000) -> None:
        self.capacity = capacity
        self.events: list[tuple[int, str, dict[str, Any]]] = []

    def emit(self, tick: int, kind: str, data: dict[str, Any]) -> None:
        self.events.append((tick, kind, data))
        if len(self.events) > self.capacity:
            del self.events[: len(self.events) - self.capacity]
