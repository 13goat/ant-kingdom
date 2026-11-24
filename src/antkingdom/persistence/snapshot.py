"""Snapshots: a complete, resumable simulation state in one JSON file.

The file is written atomically (temp file, then rename), so a crash mid-save
leaves the previous snapshot intact rather than a half-written one.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from antkingdom.core.engine import Simulation


def save_snapshot(sim: Simulation, path: str | Path) -> Path:
    """Write the simulation's full state to `path`. Returns the resolved path."""
    target = Path(path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(sim.to_state(), handle)
    os.replace(temp, target)
    return target


def load_snapshot(path: str | Path, **kwargs: Any) -> Simulation:
    """Recreate a simulation from a snapshot file.

    Args:
        path: a file written by `save_snapshot`.
        **kwargs: forwarded to `Simulation.from_state` (metrics, events, explain_ants).

    Raises:
        FileNotFoundError: the file does not exist (message has the absolute path).
        ValueError: the file is not a valid snapshot.
    """
    source = Path(path).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"snapshot not found: {source}")
    try:
        state = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{source} is not valid JSON: {exc}") from exc
    if not isinstance(state, dict):
        raise ValueError(f"{source} does not contain a snapshot object")
    return Simulation.from_state(state, **kwargs)
