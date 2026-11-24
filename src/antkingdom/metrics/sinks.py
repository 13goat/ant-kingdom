"""Metric sinks: keep samples in memory, or stream them to a CSV file."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import IO


class MemoryMetricSink:
    """Keeps every sample in a list. For tests, the viewer, and short runs."""

    def __init__(self) -> None:
        """Start with no samples."""
        self.samples: list[tuple[int, dict[str, float]]] = []

    def record(self, tick: int, sample: dict[str, float]) -> None:
        """Store one sample."""
        self.samples.append((tick, dict(sample)))

    def latest(self) -> dict[str, float] | None:
        """The most recent sample, or None before the first."""
        return self.samples[-1][1] if self.samples else None


class CsvMetricSink:
    """Streams samples to a CSV file, one row per sample.

    The column set is fixed by the first sample plus a known list of optional
    columns (deaths by cause), so a cause that first appears late in the run
    still has a column. Unknown later keys are an error rather than silently
    dropped data.
    """

    def __init__(self, path: str | Path, extra_columns: tuple[str, ...] = ()) -> None:
        """Open (and truncate) the target file.

        Args:
            path: CSV file to write.
            extra_columns: columns to reserve beyond the first sample's keys.
        """
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file: IO[str] = self.path.open("w", newline="", encoding="utf-8")
        self._extra = extra_columns
        self._writer: csv.DictWriter[str] | None = None

    def record(self, tick: int, sample: dict[str, float]) -> None:
        """Append one row. The first call fixes the header.

        Raises:
            ValueError: a sample carries a column the header does not have.
        """
        if self._writer is None:
            columns = list(sample) + [c for c in self._extra if c not in sample]
            self._writer = csv.DictWriter(self._file, fieldnames=columns, restval=0)
            self._writer.writeheader()
        unknown = set(sample) - set(self._writer.fieldnames)
        if unknown:
            raise ValueError(f"tick {tick}: unexpected metric columns {sorted(unknown)}")
        self._writer.writerow(sample)

    def close(self) -> None:
        """Flush and close the file. Safe to call twice."""
        if not self._file.closed:
            self._file.close()
