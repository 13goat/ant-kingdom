"""Where metric samples go. Each sink satisfies core.protocols.MetricSink structurally."""

from antkingdom.metrics.sinks import CsvMetricSink, MemoryMetricSink

__all__ = ["CsvMetricSink", "MemoryMetricSink"]
