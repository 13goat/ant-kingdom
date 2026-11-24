"""Whole-simulation behaviour: the foraging loop, determinism, death, save/load."""

from __future__ import annotations

import json

import pytest

from antkingdom.config import SimulationConfig
from antkingdom.core.engine import Simulation
from antkingdom.core.protocols import ListEventSink
from antkingdom.entities import Role, Task
from helpers import make_config

# ------------------------------------------------------------- spawning


def test_spawns_one_queen_and_the_configured_workers_on_the_nest() -> None:
    sim = Simulation(make_config())
    colony = sim.colony
    assert colony.queen is not None
    assert colony.queen.role is Role.QUEEN
    assert len(colony.workers) == 20
    assert all(sim.world.is_nest(a.x, a.y) for a in colony.workers)
    assert sorted(a.id for a in colony.workers) == list(range(1, 21))


# --------------------------------------------------------- the main loop


@pytest.mark.parametrize("mode", ["astar", "greedy"])
def test_ants_bring_food_home(mode: str) -> None:
    """The Phase 1 objective: search, collect, return, deposit — in both nav modes."""
    sim = Simulation(make_config(colony={"pathfinding": mode}))
    sim.run(1500)
    assert sim.colony.stored > 0
    assert sim.colony.trips_completed == sim.colony.collected_total  # capacity 1


def test_food_is_conserved_every_tick_while_foraging() -> None:
    """make_config turns invariant checks on, so any leak raises mid-run."""
    sim = Simulation(make_config())
    sim.run(800)
    world, colony = sim.world, sim.colony
    assert world.food_total() + colony.carried_total() + colony.stored == 60


def test_ants_never_stand_on_walls() -> None:
    sim = Simulation(make_config(world={"obstacle_density": 0.3}))
    for _ in range(300):
        sim.step()
        for ant in sim.colony.workers:
            assert sim.world.is_walkable(ant.x, ant.y)


def test_moving_costs_energy() -> None:
    sim = Simulation(make_config())
    sim.run(20)
    assert sim.colony.average_energy() < sim.cfg.colony.energy_max


# ---------------------------------------------------------- determinism


@pytest.mark.parametrize("mode", ["astar", "greedy"])
def test_same_seed_gives_identical_hash_every_tick(mode: str) -> None:
    a = Simulation(make_config(colony={"pathfinding": mode}))
    b = Simulation(make_config(colony={"pathfinding": mode}))
    for _ in range(300):
        a.step()
        b.step()
        assert a.state_hash() == b.state_hash(), f"diverged at tick {a.tick}"


def test_different_seed_gives_different_run() -> None:
    a = Simulation(make_config(seed=1))
    b = Simulation(make_config(seed=2))
    a.run(100)
    b.run(100)
    assert a.state_hash() != b.state_hash()


def test_explaining_ants_does_not_change_the_run() -> None:
    """Observation must never disturb the experiment."""
    quiet = Simulation(make_config())
    loud = Simulation(make_config(), events=ListEventSink(), explain_ants=[1, 2, 3])
    quiet.run(300)
    loud.run(300)
    assert quiet.state_hash() == loud.state_hash()


def test_path_cache_size_does_not_change_the_run() -> None:
    """The cache is a pure speed-up: results must not depend on it."""
    cached = Simulation(make_config())
    uncached = Simulation(make_config(colony={"path_cache_size": 0}))
    cached.run(300)
    uncached.run(300)
    assert cached.state_hash() == uncached.state_hash()


# ------------------------------------------------------------ save/load


@pytest.mark.parametrize("mode", ["astar", "greedy"])
def test_save_then_resume_equals_running_straight_through(mode: str) -> None:
    """Spec 8.1: resuming from tick 250 must reproduce the uninterrupted run exactly."""
    cfg = make_config(colony={"pathfinding": mode})
    straight = Simulation(cfg)
    straight.run(500)

    first_half = Simulation(cfg)
    first_half.run(250)
    snapshot = json.loads(json.dumps(first_half.to_state()))  # through real JSON
    resumed = Simulation.from_state(snapshot)
    assert resumed.tick == 250
    assert resumed.state_hash() == first_half.state_hash()
    resumed.run(250)

    assert resumed.state_hash() == straight.state_hash()


def test_snapshot_with_wrong_format_is_rejected() -> None:
    state = Simulation(make_config()).to_state()
    state["format"] = 999
    with pytest.raises(ValueError, match="format"):
        Simulation.from_state(state)


# --------------------------------------------------------------- death


def test_starving_ants_die_and_drop_their_food() -> None:
    """No energy regeneration away from the nest -> starvation -> death."""
    cfg = make_config(
        colony={
            "energy_max": 5.0,
            "energy_per_move": 1.0,
            "return_energy_ratio": 0.0,  # never go home to rest
            "health_max": 3.0,
            "starvation_damage": 1.0,
        }
    )
    events = ListEventSink()
    sim = Simulation(cfg, events=events)
    sim.run(200)
    colony = sim.colony
    assert colony.deaths.get("starvation", 0) > 0
    assert all(not a.carrying for a in colony.workers if not a.alive)
    assert any(kind == "ANT_DIED" for _, kind, _ in events.events)
    # conservation still holds: dropped food went back into the world
    assert sim.world.food_total() + colony.carried_total() + colony.stored == 60


def test_colony_collapse_stops_time() -> None:
    cfg = make_config(
        colony={
            "initial_workers": 3,
            "energy_max": 2.0,
            "energy_per_move": 1.0,
            "return_energy_ratio": 0.0,
            "health_max": 1.0,
        }
    )
    events = ListEventSink()
    sim = Simulation(cfg, events=events)
    ran = sim.run(1000)
    assert sim.finished_reason == "no_workers_left"
    assert ran < 1000
    tick = sim.tick
    sim.step()
    assert sim.tick == tick  # finished simulations do not advance
    assert any(kind == "COLONY_COLLAPSED" for _, kind, _ in events.events)


def test_queen_death_ends_the_simulation() -> None:
    sim = Simulation(make_config())
    assert sim.colony.queen is not None
    sim.colony.kill(sim.colony.queen, "test")
    sim.step()
    assert sim.finished_reason == "queen_dead"


def test_ants_rest_on_the_nest_and_recover() -> None:
    cfg = make_config(colony={"energy_max": 20.0, "energy_per_move": 1.0})
    sim = Simulation(cfg)
    seen_resting = False
    for _ in range(400):
        sim.step()
        if any(a.task is Task.RESTING for a in sim.colony.workers):
            seen_resting = True
            break
    assert seen_resting
    assert sim.colony.deaths_total() == 0


# ---------------------------------------------------------- explanation


def test_explained_ant_logs_perception_action_and_reasons() -> None:
    events = ListEventSink()
    sim = Simulation(make_config(), events=events, explain_ants=[5])
    sim.run(50)
    decisions = [data for _, kind, data in events.events if kind == "DECISION"]
    assert len(decisions) == 50
    entry = decisions[-1]
    assert entry["ant"] == 5
    assert {"position", "energy_ratio", "remembered_food"} <= entry["perceived"].keys()
    assert entry["action"]
    assert entry["reasons"]


def test_unexplained_ants_produce_no_decision_events() -> None:
    events = ListEventSink()
    Simulation(make_config(), events=events).run(50)
    assert not [1 for _, kind, _ in events.events if kind == "DECISION"]


# -------------------------------------------------------------- metrics


def test_metrics_sample_has_spec_fields() -> None:
    sample = Simulation(make_config()).sample()
    required = {
        "population",
        "food_stored",
        "food_collected",
        "deaths_total",
        "avg_energy",
        "avg_trip_ticks",
        "exploration_coverage",
        "task_exploring",
        "task_returning",
    }
    assert required <= sample.keys()


def test_default_config_is_runnable() -> None:
    from antkingdom.config import load_config

    sim = Simulation(load_config("configs/default.toml"))
    sim.run(50)
    assert sim.tick == 50
    assert isinstance(sim.cfg, SimulationConfig)
