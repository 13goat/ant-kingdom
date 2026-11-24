"""Local symbolic messages: sent during one tick, received at the start of the next.

    tick t   ACT      an ant decides to announce -> bus.send(...)   (queued)
    tick t+1 SENSE    bus.deliver(ants)  -> each receiver's inbox
    tick t+1 DECIDE   the policy reads Observation.inbox

Why a one-tick delay: if a message reached other ants inside the same ACT
phase, whether ant 7 heard ant 3 would depend on processing order. Delivering
at the next SENSE means every ant hears exactly the messages sent last tick,
regardless of id — the same double-buffering rule the rest of the tick follows.

Why receivers are chosen at delivery, not at sending: the sender's position is
fixed when it speaks, but other ants are still moving during ACT. Choosing the
audience at the start of the next tick uses one consistent snapshot of where
everyone is. See docs/decisions/0009-messages.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Any

from antkingdom.entities.ant import Ant, Cell


class MessageKind(IntEnum):
    """Symbolic message vocabulary. v1.1.0 uses FOOD_FOUND only."""

    FOOD_FOUND = 0
    DANGER = 1
    NEED_HELP = 2
    RETURN_HOME = 3
    PROTECT_QUEEN = 4


@dataclass(slots=True, frozen=True)
class Message:
    """One message as a receiver sees it."""

    sender: int
    kind: MessageKind
    payload: Cell | None  # e.g. the food location for FOOD_FOUND
    origin: Cell  # where the sender stood when it spoke
    sent_tick: int
    radius: int | None = None  # None: the bus default (scouts and the queen reach further)

    def to_dict(self) -> dict[str, Any]:
        """JSON-friendly form, for snapshots and logs."""
        data: dict[str, Any] = {
            "sender": self.sender,
            "kind": int(self.kind),
            "payload": list(self.payload) if self.payload is not None else None,
            "origin": list(self.origin),
            "sent_tick": self.sent_tick,
        }
        if self.radius is not None:
            data["radius"] = self.radius
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Message:
        """Inverse of to_dict."""
        return cls(
            sender=data["sender"],
            kind=MessageKind(data["kind"]),
            payload=tuple(data["payload"]) if data["payload"] is not None else None,
            origin=tuple(data["origin"]),
            sent_tick=data["sent_tick"],
            radius=data.get("radius"),
        )


@dataclass(slots=True, frozen=True)
class Delivery:
    """A message together with the ants that received it."""

    message: Message
    receivers: tuple[int, ...]


class MessageBus:
    """Queues messages and hands them to ants within range one tick later."""

    def __init__(self, radius: int) -> None:
        """Messages reach ants within `radius` cells (Chebyshev distance)."""
        self.radius = radius
        self.pending: list[Message] = []
        self.sent_total = 0
        self.delivered_total = 0  # receiver count, summed over messages

    def send(
        self,
        sender: Ant,
        kind: MessageKind,
        payload: Cell | None,
        tick: int,
        radius: int | None = None,
    ) -> None:
        """Queue a message spoken by `sender` at its current position.

        Args:
            radius: reach in cells; None uses the bus default.
        """
        self.pending.append(Message(sender.id, kind, payload, (sender.x, sender.y), tick, radius))
        self.sent_total += 1

    def deliver(self, ants: list[Ant]) -> tuple[dict[int, tuple[Message, ...]], list[Delivery]]:
        """Hand every queued message to living ants in range, then empty the queue.

        Args:
            ants: candidate receivers, in id order.

        Returns:
            (inbox by ant id, one Delivery record per message in send order).
            An ant never receives its own message.
        """
        inbox: dict[int, list[Message]] = {}
        deliveries: list[Delivery] = []
        for message in self.pending:
            r = self.radius if message.radius is None else message.radius
            ox, oy = message.origin
            receivers = tuple(
                ant.id
                for ant in ants
                if ant.alive
                and ant.id != message.sender
                and abs(ant.x - ox) <= r
                and abs(ant.y - oy) <= r
            )
            for ant_id in receivers:
                inbox.setdefault(ant_id, []).append(message)
            deliveries.append(Delivery(message, receivers))
            self.delivered_total += len(receivers)
        self.pending = []
        return {k: tuple(v) for k, v in inbox.items()}, deliveries

    def fingerprint(self) -> bytes:
        """Queue contents and counters, for the state hash."""
        parts = [f"sent:{self.sent_total};delivered:{self.delivered_total}"]
        # The radius is appended only when it differs from the default, so v1.1.0
        # queues hash exactly as they did before per-message radii existed.
        parts.extend(
            f"{m.sender}|{int(m.kind)}|{m.payload}|{m.origin}|{m.sent_tick}"
            + (f"|r{m.radius}" if m.radius is not None else "")
            for m in self.pending
        )
        return "\n".join(parts).encode()

    def to_dict(self) -> dict[str, Any]:
        """Snapshot form."""
        return {
            "pending": [m.to_dict() for m in self.pending],
            "sent_total": self.sent_total,
            "delivered_total": self.delivered_total,
        }

    def load_dict(self, data: dict[str, Any]) -> None:
        """Restore from to_dict."""
        self.pending = [Message.from_dict(item) for item in data["pending"]]
        self.sent_total = data["sent_total"]
        self.delivered_total = data["delivered_total"]
