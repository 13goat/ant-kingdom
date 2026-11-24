"""Phase 2 switched off must be Phase 1, bit for bit (ADR 0010).

The hashes below were recorded from release v1.0.0 (commit 7dd7ebe) with
configs/default.toml as it was then — 1,000 ticks, the seed and mode shown.
configs/phase1_baseline.toml is that same experiment with the new Phase 2
sections present but disabled.

If this test fails, a change has altered Phase 1 behaviour. Every comparison
of Phase 2 against the Phase 1 baseline (REPORT.md section 5) would then be
comparing against a moving target, so this is not a test to "update the
expected value" on without a recorded decision.
"""

from __future__ import annotations

import pytest

from antkingdom.cli import with_overrides
from antkingdom.config import load_config
from antkingdom.core.engine import Simulation

V1_0_0_HASHES = {
    (42, "astar"): "44cb21e9a6b96e12",
    (42, "greedy"): "f63a3e58eecb8cb7",
    (3, "astar"): "9d1d75053194dd5f",
    (3, "greedy"): "cd4bfa2f6d8f8109",
}


@pytest.mark.parametrize(("seed", "mode"), sorted(V1_0_0_HASHES))
def test_phase1_baseline_config_reproduces_v1_0_0(seed: int, mode: str) -> None:
    cfg = with_overrides(load_config("configs/phase1_baseline.toml"), seed=seed, mode=mode)
    assert not cfg.pheromone.enabled
    assert not cfg.signals.enabled
    sim = Simulation(cfg)
    sim.run(1000)
    assert sim.state_hash() == V1_0_0_HASHES[(seed, mode)]


def test_baseline_and_default_differ_only_in_phase2_switches() -> None:
    """The two shipped configs describe the same world and colony."""
    base = load_config("configs/phase1_baseline.toml").model_dump()
    default = load_config("configs/default.toml").model_dump()
    for section in ("pheromone", "signals"):  # the only difference between the two files
        base[section]["enabled"] = default[section]["enabled"] = None
    assert base == default


# v1.1.0 (commit d3fae2b): configs/default.toml with pheromone and signals on,
# before any v1.2.0 code existed. v1.2.0 features (roles, danger, queen) are off
# in that file, so it must still reproduce these exactly.
V1_1_0_HASHES = {
    (42, "astar"): "00993c1fd16394a0",
    (42, "greedy"): "7af70672521ce295",
    (3, "astar"): "1a4480a374acdba5",
    (3, "greedy"): "bd4acb00a4a35ba6",
}


@pytest.mark.parametrize(("seed", "mode"), sorted(V1_1_0_HASHES))
def test_v1_2_features_off_reproduce_v1_1_0(seed: int, mode: str) -> None:
    cfg = with_overrides(load_config("configs/default.toml"), seed=seed, mode=mode)
    assert not cfg.danger.enabled and not cfg.queen.enabled
    assert cfg.roles.scout_ratio == 0 and cfg.roles.soldier_ratio == 0
    sim = Simulation(cfg)
    sim.run(1000)
    assert sim.state_hash() == V1_1_0_HASHES[(seed, mode)]
