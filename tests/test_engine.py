"""The clock must advance predictably and reproducibly."""

from __future__ import annotations

import numpy as np
import pytest

from antkingdom.config import SimulationConfig
from antkingdom.core.engine import MAX_SPEED, MIN_SPEED, Simulation
from antkingdom.core.protocols import ListEventSink


def _sim(seed: int = 42) -> Simulation:
    return Simulation(SimulationConfig(seed=seed))


def test_starts_at_tick_zero() -> None:
    assert _sim().tick == 0


def test_step_advances_exactly_one_tick() -> None:
    sim = _sim()
    sim.step()
    assert sim.tick == 1


def test_run_advances_and_reports_how_far() -> None:
    sim = _sim()
    assert sim.run(100) == 100
    assert sim.tick == 100


def test_run_refuses_while_paused() -> None:
    sim = _sim()
    sim.pause()
    assert sim.run(50) == 0
    assert sim.tick == 0


def test_step_works_while_paused() -> None:
    """Single-stepping is a debugging tool; pause must not block it."""
    sim = _sim()
    sim.pause()
    sim.step()
    assert sim.tick == 1


def test_negative_run_is_rejected() -> None:
    with pytest.raises(ValueError):
        _sim().run(-1)


def test_speed_is_clamped_at_both_ends() -> None:
    sim = _sim()
    for _ in range(20):
        sim.faster()
    assert sim.speed == MAX_SPEED
    for _ in range(40):
        sim.slower()
    assert sim.speed == MIN_SPEED


def test_same_seed_produces_identical_hash_sequences() -> None:
    """The reproducibility guarantee, checked every tick, not just at the end."""
    a, b = _sim(42), _sim(42)
    for _ in range(200):
        a.step()
        b.step()
        assert a.state_hash() == b.state_hash()


def test_different_seed_produces_a_different_hash() -> None:
    a, b = _sim(42), _sim(43)
    a.run(50)
    b.run(50)
    assert a.state_hash() != b.state_hash()


def test_metrics_receive_one_sample_per_tick() -> None:
    samples: list[tuple[int, dict[str, float]]] = []

    class Recorder:
        def record(self, tick: int, sample: dict[str, float]) -> None:
            samples.append((tick, sample))

    cfg = SimulationConfig(metrics={"sample_interval": 1})  # type: ignore[arg-type]
    sim = Simulation(cfg, metrics=Recorder())
    sim.run(10)
    # Row k = the state after k completed ticks, so 0..10 inclusive: 11 rows.
    assert [tick for tick, _ in samples] == list(range(11))


def test_metric_row_k_describes_the_state_after_k_ticks() -> None:
    """Regression (independent review, finding 1): rows used to be one tick ahead."""
    samples: dict[int, dict[str, float]] = {}

    class Recorder:
        def record(self, tick: int, sample: dict[str, float]) -> None:
            samples[tick] = sample

    cfg = SimulationConfig(metrics={"sample_interval": 1})  # type: ignore[arg-type]
    Simulation(cfg, metrics=Recorder()).run(30)
    for k in (0, 1, 17, 30):
        reference = Simulation(cfg)
        reference.run(k)
        assert samples[k] == reference.sample(), f"row {k} does not match tick {k}"


def test_hash_covers_the_dynamics_config() -> None:
    """Regression (review, minor): configs differing only in a rule used to hash equal."""
    a = Simulation(SimulationConfig())
    b = Simulation(SimulationConfig(colony={"energy_per_move": 0.5}))  # type: ignore[arg-type]
    assert a.state_hash() != b.state_hash()


def test_seed_also_fixes_the_map() -> None:
    a, b = _sim(42), _sim(42)
    assert a.world.fingerprint() == b.world.fingerprint()


def test_hash_changes_when_the_world_changes() -> None:
    """The fingerprint must cover the map, or two different worlds could look equal."""
    a, b = _sim(42), _sim(42)
    y, x = (int(v) for v in np.argwhere(b.world.food > 0)[0])
    b.world.take_food(x, y, 1)
    assert a.state_hash() != b.state_hash()


def test_invariant_check_passes_on_a_clean_run() -> None:
    cfg = SimulationConfig(engine={"check_invariants": True})  # type: ignore[arg-type]
    sim = Simulation(cfg)
    sim.run(100)
    assert sim.tick == 100


def test_invariant_check_catches_vanishing_food() -> None:
    cfg = SimulationConfig(engine={"check_invariants": True})  # type: ignore[arg-type]
    sim = Simulation(cfg)
    y, x = (int(v) for v in np.argwhere(sim.world.food > 0)[0])
    sim.world.take_food(x, y, 1)  # food disappears with nobody carrying it
    with pytest.raises(AssertionError, match="food not conserved"):
        sim.step()


def test_event_sink_is_bounded() -> None:
    sink = ListEventSink(capacity=10)
    for i in range(100):
        sink.emit(i, "TEST", {})
    assert len(sink.events) == 10
    assert sink.events[0][0] == 90
