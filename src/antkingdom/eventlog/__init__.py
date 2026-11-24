"""Where events go. Each sink satisfies core.protocols.EventSink structurally."""

from antkingdom.eventlog.sinks import FanOutEventSink, JsonlEventSink

__all__ = ["FanOutEventSink", "JsonlEventSink"]
