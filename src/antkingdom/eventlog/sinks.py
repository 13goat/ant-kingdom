"""Event sinks: a JSON-lines file, and a fan-out to several sinks at once."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import IO, Any, Protocol


class _Sink(Protocol):
    def emit(self, tick: int, kind: str, data: dict[str, Any]) -> None: ...


class JsonlEventSink:
    """Writes one JSON object per line: {"tick": .., "kind": .., ...data}.

    JSON lines can be read with one line of pandas (`pd.read_json(path, lines=True)`)
    and survive a crash: every line written so far is valid on its own.

    Args:
        path: file to write.
        kinds: if given, only these event kinds are written (others are counted).
    """

    def __init__(self, path: str | Path, kinds: Iterable[str] | None = None) -> None:
        """Open (and truncate) the target file."""
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file: IO[str] = self.path.open("w", encoding="utf-8")
        self._kinds = frozenset(kinds) if kinds is not None else None
        self.counts: Counter[str] = Counter()

    def emit(self, tick: int, kind: str, data: dict[str, Any]) -> None:
        """Count every event; write the ones that pass the kind filter."""
        self.counts[kind] += 1
        if self._kinds is None or kind in self._kinds:
            self._file.write(json.dumps({"tick": tick, "kind": kind, **data}) + "\n")

    def close(self) -> None:
        """Flush and close the file. Safe to call twice."""
        if not self._file.closed:
            self._file.close()


class FanOutEventSink:
    """Forwards every event to several sinks, e.g. a file and the viewer's panel."""

    def __init__(self, *sinks: _Sink) -> None:
        """Wrap the given sinks."""
        self._sinks = sinks

    def emit(self, tick: int, kind: str, data: dict[str, Any]) -> None:
        """Send the event to every wrapped sink, in order."""
        for sink in self._sinks:
            sink.emit(tick, kind, data)
