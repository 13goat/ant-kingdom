"""Shared test helpers, importable from any test as `from helpers import ...`."""

from __future__ import annotations

from typing import Any

from antkingdom.config import SimulationConfig


def make_config(**overrides: Any) -> SimulationConfig:
    """A small, fast world for behaviour tests: 30x30, 20 workers, 60 food.

    Pass section dicts to override, e.g. make_config(colony={"pathfinding": "greedy"}).
    Section overrides are merged into the small defaults, not replacing them.
    """
    sections: dict[str, dict[str, Any]] = {
        "world": {
            "width": 30,
            "height": 30,
            "nest_position": (15, 15),
            "obstacle_density": 0.10,
            "food_cluster_count": 2,
            "food_per_cluster": 30,
        },
        "colony": {"initial_workers": 20, "max_population": 50},
        "engine": {"check_invariants": True},
        "metrics": {"sample_interval": 10},
    }
    seed = overrides.pop("seed", 42)
    for name, values in overrides.items():
        sections.setdefault(name, {}).update(values)
    return SimulationConfig(seed=seed, **sections)
