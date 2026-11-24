"""Phase 2 communication: pheromone trail and direct messages.

Unit tests first (world layer, perception, policy rules, message bus), then
whole-simulation properties (determinism, save/load, conservation, logging).
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from antkingdom.behavior import Action, Decision, MemoryOp, Observation, Perception, RuleBasedPolicy
from antkingdom.communication import Message, MessageBus, MessageKind
from antkingdom.config import ColonyConfig, PheromoneConfig
from antkingdom.core.engine import Simulation
from antkingdom.core.protocols import ListEventSink
from antkingdom.entities import Ant, Role, Task
from antkingdom.world import TileType, World
from helpers import make_config

ON = {"pheromone": {"enabled": True}, "signals": {"enabled": True}}


def _open_world(size: int = 9) -> World:
    return World(np.zeros((size, size), np.int8), np.zeros((size, size), np.int32), (0, 0))


def _ant(ant_id: int = 1, x: int = 4, y: int = 4, **kw: Any) -> Ant:
    return Ant(id=ant_id, role=Role.WORKER, x=x, y=y, home=(0, 0), energy=100.0, health=100.0, **kw)


# ======================================================== world: trail layer


def test_trail_refreshes_to_the_strongest_deposit_and_never_adds_up() -> None:
    """ADR 0008 rev 1: accumulation saturated busy paths and erased the gradient."""
    world = _open_world()
    assert world.refresh_trail(1, 1, 0.6) == pytest.approx(0.6)
    assert world.refresh_trail(1, 1, 0.6) == 0.0  # same strength again: no change
    assert world.refresh_trail(1, 1, 0.4) == 0.0  # weaker: no change
    assert world.refresh_trail(1, 1, 0.9) == pytest.approx(0.3)  # stronger: rises to 0.9
    assert world.trail_at(1, 1) == pytest.approx(0.9)


def test_busy_path_keeps_its_gradient() -> None:
    """Many ants laying the same fading trail must leave it fading, not flat."""
    world = _open_world(12)
    for _ in range(50):  # fifty ants walk home along row 5, food at x=0
        for x in range(10):
            world.refresh_trail(x, 5, 1.0 - x / 40)
    row = [world.trail_at(x, 5) for x in range(10)]
    assert row == sorted(row, reverse=True)
    assert row[0] > row[-1]


def test_evaporation_is_exponential_and_clears_residue() -> None:
    world = _open_world()
    world.refresh_trail(2, 2, 1.0)
    world.refresh_trail(3, 3, 0.011)
    world.evaporate(rate=0.5, floor=0.01)
    assert world.trail_at(2, 2) == pytest.approx(0.5)
    assert world.trail_at(3, 3) == 0.0  # 0.0055 fell below the floor and vanished


def test_out_of_bounds_trail_is_ignored() -> None:
    world = _open_world()
    assert world.refresh_trail(-1, 0, 1.0) == 0.0
    assert world.trail_at(99, 99) == 0.0


# =================================================== perception: smelling


def _perception(world: World, **pher: Any) -> Perception:
    return Perception(world, ColonyConfig(), PheromoneConfig(enabled=True, **pher))


def test_sniff_points_uphill_to_the_strongest_neighbour() -> None:
    world = _open_world()
    world.refresh_trail(4, 4, 0.2)  # here
    world.refresh_trail(5, 4, 0.5)  # east
    world.refresh_trail(4, 3, 0.9)  # north: strongest
    obs = _perception(world).observe(_ant())
    assert obs.trail_here == pytest.approx(0.2)
    assert obs.trail_step == (4, 3)


def test_sniff_ties_go_to_the_first_neighbour_in_fixed_order() -> None:
    world = _open_world()
    world.refresh_trail(3, 4, 0.7)  # west
    world.refresh_trail(4, 5, 0.7)  # south
    assert _perception(world).observe(_ant()).trail_step == (3, 4)  # order is E, W, S, N


def test_no_step_at_a_peak_or_below_threshold() -> None:
    world = _open_world()
    world.refresh_trail(4, 4, 0.8)
    world.refresh_trail(5, 4, 0.5)  # downhill
    world.refresh_trail(3, 4, 0.04)  # under the 0.05 threshold
    obs = _perception(world).observe(_ant())
    assert obs.trail_step is None
    assert obs.trail_here == pytest.approx(0.8)


def test_walls_are_never_a_trail_step() -> None:
    world = _open_world()
    world.refresh_trail(5, 4, 0.9)
    world.set_tile(5, 4, TileType.OBSTACLE)
    assert _perception(world).observe(_ant()).trail_step is None


def test_cooldown_and_disabled_both_mean_no_smell() -> None:
    world = _open_world()
    world.refresh_trail(5, 4, 0.9)
    cooling = _perception(world).observe(_ant(trail_cooldown=3))
    assert cooling.trail_here is None and cooling.trail_step is None
    off = Perception(world, ColonyConfig(), PheromoneConfig(enabled=False)).observe(_ant())
    assert off.trail_here is None and off.trail_step is None


# ======================================================= policy: new rules


def _obs(**overrides: Any) -> Observation:
    base: dict[str, Any] = {
        "ant_id": 1,
        "x": 5,
        "y": 5,
        "energy_ratio": 0.9,
        "health_ratio": 1.0,
        "carrying": 0,
        "task": Task.EXPLORING,
        "at_nest": False,
        "food_here": 0,
        "visible_food": None,
        "memory": None,
        "home": (15, 15),
    }
    base.update(overrides)
    return Observation(**base)


def _tip(sender: int, payload: tuple[int, int]) -> Message:
    return Message(sender, MessageKind.FOOD_FOUND, payload, (0, 0), sent_tick=0)


POLICY = RuleBasedPolicy(ColonyConfig(), PheromoneConfig(enabled=True))


def test_tip_is_adopted_when_the_ant_knows_nothing() -> None:
    d = POLICY.decide(_obs(inbox=(_tip(7, (9, 9)),)))
    assert d.action is Action.MOVE_TO and d.goal == (9, 9)
    assert d.memory_op is MemoryOp.SET and d.memory == (9, 9)
    assert d.heeded is not None and d.heeded.sender == 7
    assert not d.announce  # second-hand news is never re-broadcast


def test_nearest_tip_wins_and_ties_break_deterministically() -> None:
    tips = (_tip(3, (20, 5)), _tip(9, (5, 8)), _tip(2, (8, 5)))  # distances 15, 3, 3
    assert POLICY.decide(_obs(inbox=tips)).goal == (8, 5)  # tie on 3: lower y wins


def test_tip_about_the_ants_own_empty_cell_is_ignored() -> None:
    d = POLICY.decide(_obs(inbox=(_tip(3, (5, 5)),)))
    assert d.action is Action.EXPLORE


def test_own_knowledge_beats_tips() -> None:
    assert POLICY.decide(_obs(memory=(1, 1), inbox=(_tip(3, (9, 9)),))).goal == (1, 1)
    assert POLICY.decide(_obs(visible_food=(6, 5), inbox=(_tip(3, (9, 9)),))).goal == (6, 5)


def test_tips_beat_trail() -> None:
    d = POLICY.decide(_obs(trail_here=0.3, trail_step=(6, 5), inbox=(_tip(3, (9, 9)),)))
    assert d.goal == (9, 9)


def test_trail_is_followed_uphill_when_nothing_else_is_known() -> None:
    d = POLICY.decide(_obs(trail_here=0.3, trail_step=(6, 5)))
    assert d.action is Action.FOLLOW_TRAIL and d.goal == (6, 5)


def test_trail_peak_without_food_starts_a_cooldown() -> None:
    d = POLICY.decide(_obs(trail_here=0.6, trail_step=None))
    assert d.action is Action.EXPLORE and d.start_cooldown


def test_faint_trail_below_threshold_is_not_a_dead_end() -> None:
    d = POLICY.decide(_obs(trail_here=0.01, trail_step=None))
    assert not d.start_cooldown


def test_announce_only_on_first_hand_discovery_from_ignorance() -> None:
    assert POLICY.decide(_obs(visible_food=(6, 5))).announce
    assert not POLICY.decide(_obs(visible_food=(6, 5), memory=(7, 5))).announce
    assert POLICY.decide(_obs(food_here=3)).announce
    assert not POLICY.decide(_obs(food_here=3, memory=(5, 5))).announce


def test_explaining_never_changes_phase2_decisions() -> None:
    cases = [
        _obs(inbox=(_tip(3, (9, 9)),)),
        _obs(trail_here=0.3, trail_step=(6, 5)),
        _obs(trail_here=0.6),
        _obs(visible_food=(6, 5)),
    ]
    for obs in cases:
        quiet, loud = POLICY.decide(obs), POLICY.decide(obs, explain=True)
        assert quiet.reasons == ()
        assert loud.reasons
        assert quiet == replace(loud, reasons=())


# ============================================================ message bus


def test_messages_reach_ants_in_range_next_delivery_only() -> None:
    bus = MessageBus(radius=2)
    sender = _ant(1, 5, 5)
    near, edge, far, dead = _ant(2, 6, 6), _ant(3, 7, 3), _ant(4, 8, 5), _ant(5, 5, 6)
    dead.alive = False
    bus.send(sender, MessageKind.FOOD_FOUND, (9, 9), tick=10)

    inbox, deliveries = bus.deliver([sender, near, edge, far, dead])
    assert deliveries[0].receivers == (2, 3)  # Chebyshev 1 and 2; not 3 away; not dead/self
    assert set(inbox) == {2, 3}
    assert inbox[2][0].payload == (9, 9) and inbox[2][0].sent_tick == 10
    assert bus.deliver([sender, near]) == ({}, [])  # the queue was emptied
    assert (bus.sent_total, bus.delivered_total) == (1, 2)


def test_bus_snapshot_round_trip_keeps_pending_messages() -> None:
    bus = MessageBus(radius=3)
    bus.send(_ant(1, 2, 2), MessageKind.FOOD_FOUND, (4, 4), tick=7)
    copy = MessageBus(radius=3)
    copy.load_dict(json.loads(json.dumps(bus.to_dict())))
    assert copy.fingerprint() == bus.fingerprint()
    assert copy.pending == bus.pending


# ================================================ engine: trail laying (ACT)


def test_trail_fades_with_every_step_away_from_the_food() -> None:
    """The gradient that points explorers towards food (ADR 0008)."""
    sim = Simulation(make_config(**ON))
    world, colony = sim.world, sim.colony
    fy, fx = (int(v) for v in np.argwhere(world.food > 0)[0])
    ant = colony.workers[0]
    ant.x, ant.y = fx, fy

    sim._act([(ant, Decision(Action.COLLECT, Task.RETURNING))])
    assert world.trail_at(fx, fy) == pytest.approx(1.0)

    laid: list[float] = []
    for _ in range(3):
        before = world.trail.copy()
        sim._act([(ant, Decision(Action.MOVE_TO, Task.RETURNING, goal=world.nest_position))])
        laid.append(float((world.trail - before).sum()))
    assert laid == pytest.approx([1 - 1 / 40, 1 - 2 / 40, 1 - 3 / 40])


def test_ants_lay_no_trail_when_pheromone_is_off() -> None:
    sim = Simulation(make_config(signals={"enabled": True}))
    sim.run(400)
    assert sim.world.trail_total() == 0.0
    assert sim.sample()["trail_follow_steps"] == 0.0


# ==================================================== engine: messaging


def test_announcement_reaches_a_neighbour_who_adopts_it_next_tick() -> None:
    sim = Simulation(make_config(**ON))
    speaker, listener, stranger = sim.colony.workers[:3]
    speaker.x, speaker.y = 5, 5
    listener.x, listener.y = 6, 7
    stranger.x, stranger.y = 25, 25
    for ant in (speaker, listener, stranger):
        ant.memory = None
    sim._act(
        [
            (
                speaker,
                Decision(
                    Action.EXPLORE,
                    Task.GOING_TO_FOOD,
                    memory_op=MemoryOp.SET,
                    memory=(9, 9),
                    announce=True,
                ),
            )
        ]
    )

    observed = dict((ant.id, obs) for ant, obs in sim._sense())
    assert [m.payload for m in observed[listener.id].inbox] == [(9, 9)]
    assert observed[stranger.id].inbox == ()
    # Remove anything the listener happens to see first-hand, so the tip is all it knows.
    heard = replace(observed[listener.id], visible_food=None, food_here=0, trail_step=None)
    decision = sim.policy.decide(heard)
    assert decision.heeded is not None and decision.heeded.sender == speaker.id
    assert decision.goal == (9, 9)


def test_every_acted_signal_was_sent_to_that_receiver() -> None:
    """Spec: every signal visible — sender, receivers, and what the receiver did."""
    events = ListEventSink(capacity=100_000)
    sim = Simulation(make_config(**ON), events=events)
    sim.run(600)
    sent = {}
    for _, kind, data in events.events:
        if kind == "SIGNAL_SENT":
            sent[(data["sender"], data["sent_tick"])] = set(data["receivers"])
    acted = [d for _, k, d in events.events if k == "SIGNAL_ACTED"]
    assert acted, "expected at least one message to be acted on in 600 ticks"
    for d in acted:
        assert d["receiver"] in sent[(d["sender"], d["sent_tick"])]
    sample = sim.sample()
    assert sample["signals_acted"] == len(acted)
    assert 0.0 < sample["communication_success"] <= 1.0


# ======================================== engine: whole-run guarantees


@pytest.mark.parametrize("mode", ["astar", "greedy"])
def test_features_on_same_seed_same_hash_every_tick(mode: str) -> None:
    a = Simulation(make_config(colony={"pathfinding": mode}, **ON))
    b = Simulation(make_config(colony={"pathfinding": mode}, **ON))
    for _ in range(300):
        a.step()
        b.step()
        assert a.state_hash() == b.state_hash(), f"diverged at tick {a.tick}"


@pytest.mark.parametrize("mode", ["astar", "greedy"])
def test_features_on_save_resume_equals_straight_run(mode: str) -> None:
    """Includes trail, cooldowns, discoveries, and messages still in the queue."""
    cfg = make_config(colony={"pathfinding": mode}, **ON)
    straight = Simulation(cfg)
    straight.run(500)

    half = Simulation(cfg)
    half.run(1)
    while not half.bus.pending:  # cut at a moment when messages are in flight
        half.step()
    cut = half.tick
    resumed = Simulation.from_state(json.loads(json.dumps(half.to_state())))
    assert resumed.state_hash() == half.state_hash()
    resumed.run(500 - cut)
    assert resumed.state_hash() == straight.state_hash()


def test_features_on_hash_sees_trail_and_queue() -> None:
    a, b = Simulation(make_config(**ON)), Simulation(make_config(**ON))
    a.run(50)
    b.run(50)
    b.world.refresh_trail(0, 0, 0.5)
    assert a.state_hash() != b.state_hash()


def test_conservation_and_invariants_hold_with_features_on() -> None:
    """make_config turns invariant checks on: any leak raises mid-run."""
    sim = Simulation(make_config(**ON))
    sim.run(1000)
    assert sim.world.food_total() + sim.colony.carried_total() + sim.colony.stored == 60


def test_ants_actually_follow_trail_and_heed_messages() -> None:
    sim = Simulation(make_config(**ON))
    sim.run(1000)
    sample = sim.sample()
    assert sample["trail_follow_steps"] > 0
    assert sample["signals_acted"] > 0
    assert sample["trail_deposited"] > 0
    assert sample["pheromone_efficiency"] > 0


def test_food_sources_are_discovered_and_recorded() -> None:
    events = ListEventSink()
    sim = Simulation(make_config(), events=events)  # bookkeeping works in Phase 1 too
    sim.run(800)
    assert len(sim.discoveries) == len(sim.world.food_sources) == 2
    logged = [d for _, k, d in events.events if k == "FOOD_SOURCE_DISCOVERED"]
    assert sorted(d["source"] for d in logged) == [0, 1]


def test_v1_snapshot_is_rejected_with_a_hint() -> None:
    state = Simulation(make_config()).to_state()
    state["format"] = 1
    with pytest.raises(ValueError, match=r"v1\.0\.0"):
        Simulation.from_state(state)


def test_decision_log_shows_trail_and_inbox() -> None:
    events = ListEventSink(capacity=100_000)
    sim = Simulation(make_config(**ON), events=events, explain_ants=list(range(1, 21)))
    sim.run(300)
    perceived = [d["perceived"] for _, k, d in events.events if k == "DECISION"]
    assert any("trail_here" in p for p in perceived)
    assert any("inbox" in p for p in perceived)


def test_adopting_a_tip_is_not_logged_as_finding_food() -> None:
    """Review finding 4: tip adoption used to emit FOOD_FOUND too, over-counting discoveries."""
    events = ListEventSink(capacity=100_000)
    sim = Simulation(make_config(signals={"enabled": True}), events=events)
    sim.run(800)
    adopted = {(t, d["receiver"]) for t, k, d in events.events if k == "SIGNAL_ACTED"}
    found = {(t, d["ant"]) for t, k, d in events.events if k == "FOOD_FOUND"}
    assert adopted, "expected some tip adoptions"
    assert not adopted & found
