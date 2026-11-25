"""v1.2.0: roles, predators, and the queen.

Unit tests first (role dealing, policies per role, the predator pack), then
whole-simulation guarantees (determinism, save/load, conservation, the queen).
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pytest
from numpy.random import PCG64, Generator
from pydantic import ValidationError

from antkingdom.behavior import Action, Decision, MemoryOp, Observation, RuleBasedPolicy
from antkingdom.communication import Message, MessageKind
from antkingdom.config import ColonyConfig, DangerConfig, RolesConfig
from antkingdom.core.engine import Simulation
from antkingdom.core.protocols import ListEventSink
from antkingdom.danger import PredatorPack
from antkingdom.entities import Ant, Role, Task, deal_roles, even_picks, rebalance_roles
from antkingdom.world import TileType, World
from helpers import make_config

ALL_ON = {
    "pheromone": {"enabled": True},
    "signals": {"enabled": True},
    "roles": {"scout_ratio": 0.1, "soldier_ratio": 0.2},
    # Gentle enough that the 20-ant test colony survives 600 ticks: the determinism and
    # save/load tests below must exercise predators, fights and the queen together,
    # not a colony that collapsed at tick ~240 (as an earlier, harsher setting did).
    "danger": {"enabled": True, "first_spawn": 60, "spawn_interval": 200, "max_predators": 1},
    "queen": {"enabled": True, "decision_interval": 10},
}


def _ant(ant_id: int, x: int = 5, y: int = 5, **kw: Any) -> Ant:
    return Ant(
        id=ant_id,
        role=kw.pop("role", Role.WORKER),
        x=x,
        y=y,
        home=(15, 15),
        energy=100.0,
        health=100.0,
        **kw,
    )


# ============================================================ role dealing


def test_even_picks_spread_across_the_range() -> None:
    assert even_picks(2, 10) == [2, 7]
    assert even_picks(0, 10) == []
    assert even_picks(20, 10) == list(range(10))


def test_roles_are_dealt_by_ratio_without_overlap() -> None:
    ants = [_ant(i) for i in range(1, 101)]
    deal_roles(ants, scout_ratio=0.1, soldier_ratio=0.2)
    roles = [a.role for a in ants]
    assert roles.count(Role.SCOUT) == 10
    assert roles.count(Role.SOLDIER) == 20
    assert roles.count(Role.WORKER) == 70
    scouts = [a.id for a in ants if a.role is Role.SCOUT]
    assert scouts[0] < 15 and scouts[-1] > 85  # spread out, not bunched at one end


def test_zero_ratios_keep_everyone_a_worker() -> None:
    ants = [_ant(i) for i in range(1, 21)]
    deal_roles(ants, 0.0, 0.0)
    assert {a.role for a in ants} == {Role.WORKER}


def test_role_ratios_cannot_exceed_the_colony() -> None:
    with pytest.raises(ValidationError):
        RolesConfig(scout_ratio=0.6, soldier_ratio=0.5)


def test_rebalance_changes_only_eligible_ants() -> None:
    ants = [_ant(i) for i in range(1, 11)]
    ants[0].role = Role.SOLDIER  # id 1
    changes = rebalance_roles(ants, {Role.SOLDIER: 3, Role.SCOUT: 0}, eligible={2, 3, 9})
    assert [a.id for a in ants if a.role is Role.SOLDIER] == [1, 2, 3]
    assert changes == [(2, Role.WORKER, Role.SOLDIER), (3, Role.WORKER, Role.SOLDIER)]


def test_rebalance_removes_surplus_before_filling() -> None:
    ants = [_ant(i, role=Role.SCOUT) for i in range(1, 6)]
    rebalance_roles(ants, {Role.SCOUT: 2, Role.SOLDIER: 1}, eligible={1, 2, 3, 4, 5})
    roles = {a.id: a.role for a in ants}
    assert sum(r is Role.SCOUT for r in roles.values()) == 2
    assert sum(r is Role.SOLDIER for r in roles.values()) == 1


# =================================================================== policy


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


def _msg(kind: MessageKind, payload: tuple[int, int] | None, sender: int = 9) -> Message:
    return Message(sender, kind, payload, (0, 0), sent_tick=0)


POLICY = RuleBasedPolicy(
    ColonyConfig(), roles=RolesConfig(patrol_radius=8), danger=DangerConfig(avoid_radius=8)
)


def test_worker_flees_a_predator_and_raises_the_alarm() -> None:
    d = POLICY.decide(_obs(predator=(7, 5), visible_food=(4, 5)))
    assert d.action is Action.MOVE_TO and d.goal == (15, 15)
    assert d.alarm == (7, 5)


def test_worker_on_the_nest_does_not_flee() -> None:
    d = POLICY.decide(_obs(predator=(7, 5), at_nest=True))
    assert d.alarm is None


def test_worker_heeds_nearby_danger_but_not_distant_danger() -> None:
    near = POLICY.decide(_obs(inbox=(_msg(MessageKind.DANGER, (9, 9)),)))
    assert near.goal == (15, 15) and near.heeded is not None
    far = POLICY.decide(_obs(inbox=(_msg(MessageKind.DANGER, (40, 40)),)))
    assert far.heeded is None and far.action is Action.EXPLORE


def test_return_home_sends_workers_home_and_rests_them_there() -> None:
    out = POLICY.decide(_obs(inbox=(_msg(MessageKind.RETURN_HOME, None, 0),)))
    assert out.goal == (15, 15)
    home = POLICY.decide(
        _obs(at_nest=True, energy_ratio=0.8, inbox=(_msg(MessageKind.RETURN_HOME, None, 0),))
    )
    assert home.action is Action.REST and home.task is Task.RESTING


def test_conserve_threshold_override_sends_ants_home_earlier() -> None:
    assert POLICY.decide(_obs(energy_ratio=0.45)).action is Action.EXPLORE
    d = POLICY.decide(_obs(energy_ratio=0.45, return_ratio=0.5))
    assert d.goal == (15, 15)


def test_scout_never_collects_and_announces_only_new_sites() -> None:
    underfoot = POLICY.decide(_obs(role=Role.SCOUT, food_here=5))
    assert underfoot.action is Action.EXPLORE
    new_site = POLICY.decide(_obs(role=Role.SCOUT, visible_food=(30, 30)))
    assert new_site.announce and new_site.memory == (30, 30)
    assert new_site.memory_op is MemoryOp.SET
    same_site = POLICY.decide(_obs(role=Role.SCOUT, visible_food=(31, 30), memory=(30, 30)))
    assert not same_site.announce


def test_soldier_attacks_adjacent_and_chases_visible_predators() -> None:
    adjacent = POLICY.decide(_obs(role=Role.SOLDIER, x=15, y=15, predator=(16, 15)))
    assert adjacent.action is Action.ATTACK and adjacent.call_for_help == (16, 15)
    visible = POLICY.decide(_obs(role=Role.SOLDIER, x=15, y=15, predator=(19, 15)))
    assert visible.action is Action.MOVE_TO and visible.goal == (19, 15)
    assert visible.task is Task.FIGHTING


def test_soldier_answers_calls_and_keeps_to_its_patrol() -> None:
    call = POLICY.decide(
        _obs(role=Role.SOLDIER, x=15, y=15, inbox=(_msg(MessageKind.NEED_HELP, (20, 12)),))
    )
    assert call.goal == (20, 12) and call.heeded is not None
    far = POLICY.decide(_obs(role=Role.SOLDIER, x=30, y=15))
    assert far.goal == (15, 15) and far.task is Task.GUARDING
    near = POLICY.decide(_obs(role=Role.SOLDIER, x=17, y=15))
    assert near.action is Action.EXPLORE and near.task is Task.GUARDING


def test_soldier_never_forages() -> None:
    d = POLICY.decide(_obs(role=Role.SOLDIER, x=15, y=15, food_here=3, visible_food=(16, 16)))
    assert d.action is not Action.COLLECT and d.memory_op is MemoryOp.KEEP


# ============================================================ predator pack


def _world(size: int = 12) -> World:
    terrain = np.zeros((size, size), np.int8)
    terrain[5:8, 5:8] = TileType.NEST
    return World(terrain, np.zeros((size, size), np.int32), (6, 6))


def test_spawn_follows_the_schedule_and_the_cap() -> None:
    pack = PredatorPack(
        DangerConfig(enabled=True, first_spawn=10, spawn_interval=5, max_predators=2), _world()
    )
    gen = Generator(PCG64(1))
    assert pack.spawn_if_due(9, gen) is None
    first = pack.spawn_if_due(10, gen)
    assert first is not None
    assert first.x in (0, 11) or first.y in (0, 11)  # on the edge
    assert pack.spawn_if_due(12, gen) is None  # off schedule
    assert pack.spawn_if_due(15, gen) is not None
    assert pack.spawn_if_due(20, gen) is None  # at the cap


def test_predators_never_enter_the_nest() -> None:
    world = _world()
    pack = PredatorPack(DangerConfig(enabled=True, chase_radius=20), world)
    pack.spawn_if_due(500, Generator(PCG64(3)))
    bait = [_ant(1, 6, 6)]  # sitting in the nest
    gen = Generator(PCG64(4))
    for _ in range(200):
        pack.move(bait, gen)
        p = pack.alive()[0]
        assert not world.is_nest(p.x, p.y)


def test_predator_chases_and_catches_the_lowest_id_on_its_cell() -> None:
    pack = PredatorPack(DangerConfig(enabled=True, chase_radius=6), _world())
    pack.spawn_if_due(500, Generator(PCG64(0)))
    p = pack.alive()[0]
    p.x, p.y = 1, 1
    prey = [_ant(4, 3, 1), _ant(2, 3, 1)]
    gen = Generator(PCG64(5))
    pack.move(prey, gen)
    assert (p.x, p.y) == (2, 1)  # one step closer
    pack.move(prey, gen)
    caught = pack.victims(sorted(prey, key=lambda a: a.id))
    assert [(c[0].id, c[1].id) for c in caught] == [(p.id, 2)]


def test_every_move_draws_exactly_two_numbers_chasing_or_not() -> None:
    """The random stream must not depend on where ants happen to be."""
    for prey in ([], [_ant(1, 2, 0)]):
        pack = PredatorPack(DangerConfig(enabled=True, chase_radius=5), _world())
        gen = Generator(PCG64(9))
        pack.spawn_if_due(500, gen)
        pack.alive()[0].x, pack.alive()[0].y = 0, 0
        pack.move(prey, gen)
        reference = Generator(PCG64(9))
        reference.integers(len(pack._edges))
        reference.random(2)
        assert gen.random() == reference.random()


def test_wounds_kill_at_zero_health() -> None:
    pack = PredatorPack(DangerConfig(enabled=True, predator_health=10), _world())
    pack.spawn_if_due(500, Generator(PCG64(0)))
    p = pack.alive()[0]
    assert not pack.wound(p, 6)
    assert pack.wound(p, 6)
    assert not p.alive and pack.killed_total == 1


# ------------------------------------------- giving up (ADR 0013 rev 2)


def _two_away(world: World, x: int, y: int) -> tuple[int, int]:
    """An off-nest walkable cell two steps from (x, y): in chase range, out of reach."""
    for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
        c = (x + dx, y + dy)
        if world.is_walkable(*c) and not world.is_nest(*c):
            return c
    raise AssertionError("no cell two steps away")


def test_a_predator_that_never_catches_anything_gives_up_and_leaves() -> None:
    """The pilot's siege: prey always in sight, never caught. It must end.

    The lure is put two steps away before every move, so the predator chases all
    the time and closes to one step - but never lands on it. The victims check
    sees every ant (an earlier version filtered out the one it could have caught).
    """
    world = _world()
    pack = PredatorPack(DangerConfig(enabled=True, chase_radius=6, give_up_ticks=50), world)
    pack.spawn_if_due(500, Generator(PCG64(0)))
    p = pack.alive()[0]
    p.x, p.y = 6, 2
    gen = Generator(PCG64(1))
    bait, lure = _ant(1, 6, 6), _ant(2, 0, 0)  # bait sits in the nest
    for tick in range(1, 51):
        lure.x, lure.y = _two_away(world, p.x, p.y)
        before = (p.x, p.y)
        pack.move([bait, lure], gen)
        assert (p.x, p.y) != before  # it really is chasing
        assert pack.victims([bait, lure]) == []
        gone = pack.give_up()
        assert gone == ([p] if tick == 50 else []), f"tick {tick}"
    assert not p.alive and p.left
    assert pack.left_total == 1 and pack.killed_total == 0
    assert pack.alive() == [] and pack.positions() == []


def test_a_kill_resets_the_give_up_clock() -> None:
    pack = PredatorPack(DangerConfig(enabled=True, give_up_ticks=10), _world())
    pack.spawn_if_due(500, Generator(PCG64(0)))
    p = pack.alive()[0]
    for _ in range(9):
        pack.give_up()
    assert p.idle_ticks == 9
    p.x, p.y = 1, 1
    assert pack.victims([_ant(3, 1, 1)])
    assert p.idle_ticks == 0
    for _ in range(9):
        assert pack.give_up() == []
    assert p.alive
    assert pack.give_up() == [p]  # the full limit after the kill: gone


def test_give_up_off_never_leaves_and_keeps_the_v120_fingerprint() -> None:
    """give_up_ticks = 0 is v1.2.0: no departures, and no new fields in the hash."""
    pack = PredatorPack(DangerConfig(enabled=True), _world())
    pack.spawn_if_due(500, Generator(PCG64(0)))
    for _ in range(10_000):
        assert pack.give_up() == []
    p = pack.alive()[0]
    assert p.idle_ticks == 0 and pack.left_total == 0
    v120 = "\n".join(
        [
            f"next:{pack.next_id};killed:0;seen:None",
            f"{p.id}|{p.x},{p.y}|{p.health!r}|{p.dx},{p.dy}|{p.alive}|{p.kills}",
        ]
    ).encode()
    assert pack.fingerprint() == v120


def test_give_up_off_reproduces_the_v121_hash() -> None:
    """Pinned from v1.2.1 (672ea94) before give_up_ticks existed. Adding the config
    field alone once changed this hash (the danger config is hashed as JSON) even
    though behaviour was identical — so v1.2.0's published runs no longer matched.
    Never update this value without an ADR."""
    sim = Simulation(make_config(**ALL_ON))
    sim.run(400)
    assert sim.state_hash() == "3bd646e7d416ce45"


def test_v120_predator_snapshot_loads_with_defaults() -> None:
    pack = PredatorPack(DangerConfig(enabled=True, give_up_ticks=5), _world())
    old = {
        "predators": [
            {"id": 1, "x": 0, "y": 3, "health": 30.0, "dx": 1, "dy": 0, "alive": True, "kills": 2}
        ],
        "next_id": 2,
        "killed_total": 0,
        "last_seen_tick": None,
    }
    pack.load_dict(old)
    assert pack.left_total == 0
    assert pack.alive()[0].idle_ticks == 0 and not pack.alive()[0].left


# ------------------------------------- sprint and satiety (ADR 0013 rev 4)


def test_predators_sprint_on_schedule_with_two_draws_per_step() -> None:
    """Two steps on sprint ticks, one otherwise; draws depend on the tick alone."""
    for prey in ([], [_ant(1, 0, 9)]):
        pack = PredatorPack(DangerConfig(enabled=True, sprint_interval=3), _world())
        pack.spawn_if_due(500, Generator(PCG64(0)))
        p = pack.alive()[0]
        p.x, p.y = 0, 0
        gen = Generator(PCG64(4))
        reference = Generator(PCG64(4))
        for tick in (1, 2, 3):
            before = (p.x, p.y)
            pack.move(prey, gen, tick)
            steps = 2 if tick == 3 else 1
            reference.random(2 * steps)
            moved = abs(p.x - before[0]) + abs(p.y - before[1])
            assert moved <= steps
            if prey:  # chasing in the open: every step counts
                assert moved == steps, f"tick {tick}"
        assert gen.random() == reference.random()


def test_a_full_predator_leaves() -> None:
    pack = PredatorPack(DangerConfig(enabled=True, satiety_kills=2), _world())
    pack.spawn_if_due(500, Generator(PCG64(0)))
    p = pack.alive()[0]
    p.x, p.y = 1, 1
    assert pack.victims([_ant(3, 1, 1)])
    assert pack.sate() == []  # one meal: still hungry
    assert pack.victims([_ant(4, 1, 1)])
    assert pack.sate() == [p]
    assert not p.alive and p.left
    assert pack.full_total == 1 and pack.left_total == 1 and pack.killed_total == 0


def test_satiety_off_never_fills_up() -> None:
    pack = PredatorPack(DangerConfig(enabled=True), _world())
    pack.spawn_if_due(500, Generator(PCG64(0)))
    p = pack.alive()[0]
    p.x, p.y = 1, 1
    for i in range(50):
        pack.victims([_ant(100 + i, 1, 1)])
        assert pack.sate() == []
    assert p.alive and p.kills == 50


def test_rev4_save_resume_equals_straight_run_and_logs_reasons() -> None:
    """Sprints, satiety, give-up and keeping clear together survive save/load."""
    danger = {
        **ALL_ON["danger"],
        "give_up_ticks": 60,
        "flee_avoid": True,
        "sprint_interval": 2,
        "satiety_kills": 2,
        "spawn_interval": 50,
    }
    cfg = make_config(**{**ALL_ON, "danger": danger})
    events = ListEventSink()
    straight = Simulation(cfg, events=events)
    straight.run(500)
    reasons = [e[2]["reason"] for e in events.events if e[1] == "PREDATOR_LEFT"]
    assert "full" in reasons, reasons
    sample = straight.sample()
    assert sample["predators_full"] == reasons.count("full") == straight.pack.full_total
    assert sample["predators_left"] == len(reasons)

    half = Simulation(cfg)
    half.run(237)
    resumed = Simulation.from_state(json.loads(json.dumps(half.to_state())))
    assert resumed.state_hash() == half.state_hash()
    resumed.run(500 - 237)
    assert resumed.state_hash() == straight.state_hash()


# ----------------------------------------- keeping clear (ADR 0013 rev 3)


def test_fleeing_and_warned_ants_name_the_threat() -> None:
    fled = POLICY.decide(_obs(predator=(7, 5)))
    assert fled.alarm == (7, 5) and fled.avoid == (7, 5)
    warned = POLICY.decide(_obs(inbox=(_msg(MessageKind.DANGER, (9, 9)),)))
    assert warned.goal == (15, 15) and warned.avoid == (9, 9)
    # D2b (on the way home later): no stale spot to avoid (rev 6) - see the freeze test
    still = POLICY.decide(_obs(call_kind=MessageKind.DANGER, call_target=(15, 15)))
    assert still.goal == (15, 15) and still.avoid is None


def test_an_ant_leaving_the_nest_names_a_predator_in_sight() -> None:
    """The second leak the pilot found: ants stepped off the nest into the predator."""
    leaving = POLICY.decide(_obs(at_nest=True, x=15, y=15, predator=(15, 12)))
    assert leaving.action is Action.EXPLORE and leaving.avoid == (15, 12)
    calm = POLICY.decide(_obs(at_nest=True, x=15, y=15))
    assert calm.avoid is None


def test_soldiers_never_avoid_predators() -> None:
    soldier = POLICY.decide(_obs(role=Role.SOLDIER, predator=(7, 5)))
    assert soldier.avoid is None


def _open_sim(flee: bool = True) -> tuple[Simulation, tuple[int, int]]:
    """A simulation and an off-nest cell whose 5x5 surroundings are all walkable."""
    sim = Simulation(make_config(danger={"enabled": True, "flee_avoid": flee}))
    w = sim.world
    for y in range(3, w.height - 3):
        for x in range(3, w.width - 3):
            block = [(x + i, y + j) for i in range(-2, 3) for j in range(-2, 3)]
            if all(w.is_walkable(*c) and not w.is_nest(*c) for c in block):
                return sim, (x, y)
    raise AssertionError("no open area")


def test_keep_clear_keeps_a_safe_step_and_replaces_an_unsafe_one() -> None:
    sim, (x, y) = _open_sim()
    ant = _ant(1, x, y)
    goal = (x + 10, y)
    # Predator two cells ahead, on the way home: the planned step (x+1, y) would be
    # next to it. Staying put is safe and nearer home than any sideways step -> wait.
    assert sim._keep_clear(ant, (x + 1, y), (x + 2, y), goal) is None
    # Predator diagonal-adjacent: staying is unsafe too; the safe options are
    # (x-1, y) and (x, y-1); with home up and to the right, (x, y-1) is nearer.
    assert sim._keep_clear(ant, (x + 1, y), (x + 1, y + 1), (x + 10, y - 10)) == (x, y - 1)
    # A safe planned step is kept unchanged.
    assert sim._keep_clear(ant, (x + 1, y), (x + 5, y), goal) == (x + 1, y)


def test_keep_clear_without_a_goal_moves_away_from_the_threat() -> None:
    sim, (x, y) = _open_sim()
    ant = _ant(1, x, y)
    step = sim._keep_clear(ant, (x + 1, y), (x + 1, y + 1), None)
    assert step == (x - 1, y)  # the farthest safe option (Manhattan 3)


def test_keep_clear_off_changes_nothing() -> None:
    """flee_avoid off = R2 (committed 8e55497): pinned before rev 3 existed."""
    on = {**ALL_ON, "danger": {**ALL_ON["danger"], "give_up_ticks": 40}}
    sim = Simulation(make_config(**on))
    sim.run(400)
    assert sim.state_hash() == "a7131c4466267c32"


# --------------------------------------- review fixes (ADR 0013 rev 5)


def test_a_sprinting_predator_catches_the_ant_next_to_it() -> None:
    """Review of R3: the second step used to walk off the ant the first had reached."""
    for tick in (1, 16):  # ordinary and sprint tick
        for s in range(30):
            pack = PredatorPack(DangerConfig(enabled=True, sprint_interval=16), _world())
            pack.spawn_if_due(500, Generator(PCG64(0)))
            p = pack.alive()[0]
            p.x, p.y = 2, 2
            prey = [_ant(1, 3, 2)]
            gen = Generator(PCG64(s))
            pack.move(prey, gen, tick)
            assert [a.id for _, a in pack.victims(prey)] == [1], (tick, s)
            reference = Generator(PCG64(s))  # still two draws per step
            reference.random(4 if tick == 16 else 2)
            assert gen.random() == reference.random()


def test_ants_stacked_on_a_predator_scatter() -> None:
    """Review of R3: stacked ants all fled the same way and were eaten in single file."""
    sim, (x, y) = _open_sim()
    picks = {sim._keep_clear(_ant(i, x, y), None, (x, y), None) for i in range(1, 5)}
    assert len(picks) == 4  # four ants, four directions


def test_a_warned_ant_whose_way_home_passes_the_danger_spot_gets_home() -> None:
    """Review of R4: with rev 5(c) a warned ant kept clear of a stale danger spot on its
    way home and stood still for thousands of ticks. Engine-driven; no predator exists."""
    on = {**ALL_ON, "danger": {**ALL_ON["danger"], "flee_avoid": True, "first_spawn": 10_000}}
    sim = Simulation(make_config(**on))
    hx, hy = sim.colony.queen.x, sim.colony.queen.y
    ant = next(a for a in sim.colony.workers if a.alive and a.role is Role.WORKER)
    start = next(
        (hx, hy - d)
        for d in range(6, 12)
        if all(sim.world.is_walkable(hx, hy - k) for k in range(d + 1))
    )
    ant.x, ant.y = start
    ant.call_kind, ant.call_target = int(MessageKind.DANGER), (hx, hy - 2)  # spot in between
    for _ in range(60):
        sim.step()
        if sim.world.is_nest(ant.x, ant.y):
            break
    assert sim.world.is_nest(ant.x, ant.y), f"stuck at {(ant.x, ant.y)}"


# ---------------------------------- handling time, entering (ADR 0013 rev 6)


def test_a_predator_eats_for_handling_ticks_then_hunts_again() -> None:
    pack = PredatorPack(DangerConfig(enabled=True, handling_ticks=2), _world())
    pack.spawn_if_due(500, Generator(PCG64(0)))
    p = pack.alive()[0]
    pack.tick_busy()  # the tick after it entered
    p.x, p.y = 1, 1
    first, second = _ant(1, 1, 1), _ant(2, 1, 1)  # stacked
    assert [a.id for _, a in pack.victims([first, second])] == [1]
    first.alive = False
    gen = Generator(PCG64(3))
    for _ in range(2):  # eating: no move, no catch, even with prey on its cell
        pack.tick_busy()
        pack.move([second], gen)
        assert (p.x, p.y) == (1, 1)
        assert pack.victims([second]) == []
    pack.tick_busy()  # done eating
    assert [a.id for _, a in pack.victims([second])] == [2]


def test_a_new_predator_spends_its_first_tick_entering() -> None:
    pack = PredatorPack(DangerConfig(enabled=True, handling_ticks=3), _world())
    gen = Generator(PCG64(0))
    p = pack.spawn_if_due(500, gen)
    assert p is not None
    prey = [_ant(1, p.x, p.y)]  # right where it appears
    before = (p.x, p.y)
    pack.move(prey, gen)
    assert (p.x, p.y) == before and pack.victims(prey) == []
    pack.tick_busy()  # next tick: hunting
    assert pack.victims(prey)


def test_busy_predators_still_draw_two_numbers_per_step() -> None:
    pack = PredatorPack(DangerConfig(enabled=True, handling_ticks=5, sprint_interval=2), _world())
    gen = Generator(PCG64(7))
    pack.spawn_if_due(500, gen)
    reference = Generator(PCG64(7))
    reference.integers(len(pack._edges))
    pack.move([], gen, tick=2)  # busy entering, sprint tick: 2 steps x 2 draws
    reference.random(4)
    assert gen.random() == reference.random()


# ------------------------------------------ soldiers hold (ADR 0013 rev 7)

HOLD = RuleBasedPolicy(
    ColonyConfig(),
    roles=RolesConfig(patrol_radius=8),
    danger=DangerConfig(avoid_radius=8, soldier_hold=True),
)


def test_a_soldier_two_steps_away_holds_and_lets_the_predator_come() -> None:
    for predator in ((7, 5), (6, 6)):  # straight and diagonal, both Manhattan 2
        held = HOLD.decide(_obs(role=Role.SOLDIER, predator=predator))
        assert held.action is Action.ATTACK and held.task is Task.FIGHTING
    # farther away: closes in; adjacent: strikes; with the rule off: closes in at 2 as well
    assert HOLD.decide(_obs(role=Role.SOLDIER, predator=(8, 5))).action is Action.MOVE_TO
    assert HOLD.decide(_obs(role=Role.SOLDIER, predator=(6, 5))).action is Action.ATTACK
    assert POLICY.decide(_obs(role=Role.SOLDIER, predator=(7, 5))).action is Action.MOVE_TO


def test_a_holding_soldier_strikes_before_the_predator_reaches_it() -> None:
    """Gate review of R5: a soldier stepping in from two away died without a blow.
    Engine-driven: soldier and predator two apart, no sprints; the soldier must land
    the first blow."""
    for hold in (False, True):
        danger = {"enabled": True, "first_spawn": 10_000, "soldier_hold": hold, "flee_avoid": True}
        sim = Simulation(make_config(roles={"soldier_ratio": 0.2}, danger=danger))
        soldier = next(a for a in sim.colony.workers if a.role is Role.SOLDIER)
        others = [a for a in sim.colony.workers if a is not soldier]
        for a in others:  # keep the scene to two actors
            a.alive = False
        w = sim.world
        spot = next(
            (cx, cy)
            for cy in range(3, w.height - 3)
            for cx in range(3, w.width - 3)
            if all(
                w.is_walkable(cx + i, cy + j) and not w.is_nest(cx + i, cy + j)
                for i in range(-1, 4)
                for j in range(-1, 2)
            )
        )
        soldier.x, soldier.y = spot
        soldier.energy = 100.0
        pred = sim.pack.spawn_if_due(sim.cfg.danger.first_spawn, sim.rng.gen)
        assert pred is not None
        pred.x, pred.y = spot[0] + 2, spot[1]
        health = pred.health
        for _ in range(3):
            sim.step()
            if not soldier.alive or pred.health < health:
                break
        # One soldier cannot kill a predator alone (6 blows); what matters is whether
        # it lands a blow at all before being caught.
        landed = pred.health < health
        assert landed is hold, f"hold={hold}: soldier alive {soldier.alive}, hp {pred.health}"


# ======================================================= whole simulation


@pytest.mark.parametrize("mode", ["astar", "greedy"])
def test_all_on_same_seed_same_hash_every_tick(mode: str) -> None:
    a = Simulation(make_config(colony={"pathfinding": mode}, **ALL_ON))
    b = Simulation(make_config(colony={"pathfinding": mode}, **ALL_ON))
    for _ in range(300):
        a.step()
        b.step()
        assert a.state_hash() == b.state_hash(), f"diverged at tick {a.tick}"


@pytest.mark.parametrize("mode", ["astar", "greedy"])
def test_all_on_save_resume_equals_straight_run(mode: str) -> None:
    """Includes live predators, alarm cooldowns, roles and the queen's state."""
    cfg = make_config(colony={"pathfinding": mode}, **ALL_ON)
    straight = Simulation(cfg)
    straight.run(400)
    half = Simulation(cfg)
    half.run(60)
    while not half.pack.alive():
        half.step()
    cut = half.tick
    resumed = Simulation.from_state(json.loads(json.dumps(half.to_state())))
    assert resumed.state_hash() == half.state_hash()
    resumed.run(400 - cut)
    assert resumed.state_hash() == straight.state_hash()


@pytest.mark.parametrize("flee", [False, True])
def test_give_up_save_resume_equals_straight_run_and_logs_departures(flee: bool) -> None:
    """Idle clocks and departures survive save/load; each departure is an event."""
    on = {**ALL_ON, "danger": {**ALL_ON["danger"], "give_up_ticks": 40, "flee_avoid": flee}}
    cfg = make_config(**on)
    events = ListEventSink()
    straight = Simulation(cfg, events=events)
    straight.run(500)
    left = [e for e in events.events if e[1] == "PREDATOR_LEFT"]
    assert left, "no predator gave up in 500 ticks"
    assert straight.sample()["predators_left"] == len(left) == straight.pack.left_total

    half = Simulation(cfg)
    half.run(60)
    while not (half.pack.alive() and half.pack.alive()[0].idle_ticks > 5):
        half.step()
    cut = half.tick
    resumed = Simulation.from_state(json.loads(json.dumps(half.to_state())))
    assert resumed.state_hash() == half.state_hash()
    resumed.run(500 - cut)
    assert resumed.state_hash() == straight.state_hash()


def test_predation_kills_drop_food_and_conservation_holds() -> None:
    """make_config turns invariant checks on, so any leak raises mid-run."""
    events = ListEventSink(capacity=100_000)
    sim = Simulation(make_config(**ALL_ON), events=events)
    sim.run(600)
    deaths = [d for _, k, d in events.events if k == "ANT_DIED" and d["cause"] == "predation"]
    assert deaths, "expected predators to catch someone in 600 ticks"
    assert sim.sample()["deaths_predation"] == len(deaths)
    assert sim.world.food_total() + sim.colony.carried_total() + sim.colony.stored == 60


def test_soldiers_can_kill_predators() -> None:
    sim = Simulation(make_config(**ALL_ON))
    soldier = next(a for a in sim.colony.workers if a.role is Role.SOLDIER)
    sim.pack.spawn_if_due(sim.cfg.danger.first_spawn, sim.rng.gen)
    predator = sim.pack.alive()[0]
    predator.x, predator.y = soldier.x + 1, soldier.y
    hits = int(np.ceil(sim.cfg.danger.predator_health / sim.cfg.danger.soldier_damage))
    for _ in range(hits):
        sim._attack(soldier)
    assert not predator.alive


def test_queen_moves_through_priorities() -> None:
    events = ListEventSink(capacity=100_000)
    sim = Simulation(make_config(**ALL_ON), events=events)
    sim.run(600)
    seen = {d["priority"] for _, k, d in events.events if k == "QUEEN_PRIORITY"}
    assert "EXPLORE" in seen  # nobody knows any food at the start
    assert "DEFEND" in seen  # predators arrive from tick 20
    assert 0.0 <= sim.priority_compliance() <= 1.0


def test_queen_defend_recruits_soldiers_from_ants_at_the_nest() -> None:
    sim = Simulation(make_config(**ALL_ON))
    nest = sim.world.nest_cells()
    for i, ant in enumerate(sim.colony.workers):  # everyone home, empty-handed
        ant.x, ant.y = nest[i % len(nest)]
        ant.memory = (1, 1)  # someone knows food: not EXPLORE
    sim.pack.last_seen_tick = sim.tick  # a predator was just seen
    before = sim.colony.role_counts()["SOLDIER"]
    sim._queen_decides()
    target = round(sim.colony.living_count() * sim.cfg.queen.defend_soldier_ratio)
    assert sim.priority == "DEFEND"
    assert before < target
    assert sim.colony.role_counts()["SOLDIER"] == target


def test_queen_conserve_lowers_the_bar_for_going_home() -> None:
    sim = Simulation(make_config(**ALL_ON))
    for ant in sim.colony.workers:
        ant.memory = (1, 1)
    for ant in sim.colony.workers[:5]:
        sim.colony.kill(ant, "test")  # five deaths since the last check
    sim._queen_decides()
    assert sim.priority == "CONSERVE"
    assert sim.return_override == sim.cfg.queen.conserve_return_ratio


def test_priority_ticks_account_for_every_tick_run() -> None:
    sim = Simulation(make_config(**ALL_ON))
    sim.run(300)
    assert sum(sim.priority_ticks.values()) == sim.tick  # may end early if the colony falls


def test_scout_messages_carry_the_scout_radius() -> None:
    events = ListEventSink(capacity=100_000)
    cfg = make_config(
        signals={"enabled": True}, roles={"scout_ratio": 0.3, "scout_signal_radius": 20}
    )
    sim = Simulation(cfg, events=events)
    scouts = {a.id for a in sim.colony.workers if a.role is Role.SCOUT}
    sim.run(400)
    sent = [d for _, k, d in events.events if k == "SIGNAL_SENT" and d["sender"] in scouts]
    assert sent, "expected a scout to announce food"
    assert all(d["kind"] == "FOOD_FOUND" for d in sent)


def test_v1_1_snapshot_is_rejected_with_a_hint() -> None:
    state = Simulation(make_config()).to_state()
    state["format"] = 2
    with pytest.raises(ValueError, match=r"v1\.1\.0"):
        Simulation.from_state(state)


# ===================================== calls persist until done (review, v1.2.0)


def _quiet_society(**extra: Any) -> Simulation:
    """All features on but predators held back, so nothing interrupts a scripted errand."""
    sections: dict[str, Any] = {k: dict(v) for k, v in ALL_ON.items()}
    sections["danger"] = {"enabled": True, "first_spawn": 100_000}
    sections["queen"] = {"enabled": True, "decision_interval": 100_000}
    sections.update(extra)
    return Simulation(make_config(**sections))


def test_a_soldier_walks_all_the_way_to_a_call() -> None:
    """Review finding 1: an answered call used to last one tick (one step)."""
    sim = _quiet_society()
    soldier = next(a for a in sim.colony.workers if a.role is Role.SOLDIER)
    target = (soldier.x + 7, soldier.y)
    assert sim.world.is_walkable(*target)
    call = Message(1, MessageKind.NEED_HELP, target, (0, 0), sent_tick=0)
    sim._act([(soldier, Decision(Action.MOVE_TO, Task.FIGHTING, goal=target, heeded=call))])
    assert soldier.call_target == target
    for _ in range(30):
        if soldier.call_target is None:
            break
        sim.step()
    assert soldier.call_target is None  # arrived and closed the errand
    assert abs(soldier.x - target[0]) + abs(soldier.y - target[1]) <= 1


def test_a_warned_worker_keeps_going_home_until_it_arrives() -> None:
    sim = _quiet_society(roles={"scout_ratio": 0.0, "soldier_ratio": 0.0})
    worker = sim.colony.workers[0]
    worker.x, worker.y = 2, 2
    warning = Message(9, MessageKind.DANGER, (3, 3), (3, 3), sent_tick=0)
    sim._act([(worker, Decision(Action.MOVE_TO, Task.RETURNING, goal=worker.home, heeded=warning))])
    assert worker.call_kind == int(MessageKind.DANGER)
    for _ in range(60):
        if sim.world.is_nest(worker.x, worker.y):
            break
        sim.step()
        assert worker.task is Task.RETURNING or sim.world.is_nest(worker.x, worker.y)
    assert sim.world.is_nest(worker.x, worker.y)
    assert worker.call_kind is None


def test_a_recalled_worker_goes_home_and_rests() -> None:
    sim = _quiet_society(roles={"scout_ratio": 0.0, "soldier_ratio": 0.0})
    worker = sim.colony.workers[0]
    worker.x, worker.y = 3, 3
    worker.energy = 60.0
    recall = Message(0, MessageKind.RETURN_HOME, None, (15, 15), sent_tick=0, radius=999)
    sim._act([(worker, Decision(Action.MOVE_TO, Task.RETURNING, goal=worker.home, heeded=recall))])
    rested = False
    for _ in range(80):
        sim.step()
        if worker.task is Task.RESTING:
            rested = True
            break
    assert rested
    assert worker.call_kind is None


def test_a_tired_soldier_drops_its_call() -> None:
    d = POLICY.decide(
        _obs(
            role=Role.SOLDIER,
            energy_ratio=0.1,
            call_kind=MessageKind.NEED_HELP,
            call_target=(30, 30),
        )
    )
    assert d.goal == (15, 15) and d.clear_call


def test_soldier_keeps_answering_an_earlier_call_without_a_new_message() -> None:
    d = POLICY.decide(
        _obs(
            role=Role.SOLDIER, x=15, y=15, call_kind=MessageKind.PROTECT_QUEEN, call_target=(22, 15)
        )
    )
    assert d.action is Action.MOVE_TO and d.goal == (22, 15) and d.task is Task.FIGHTING


def test_queen_ignores_stale_scout_memories_when_choosing_explore() -> None:
    """Review finding 2: scouts never forget, which used to block EXPLORE forever."""
    sim = Simulation(make_config(**ALL_ON))
    for ant in sim.colony.workers:
        ant.memory = (1, 1) if ant.role is Role.SCOUT else None
    sim._queen_decides()
    assert sim.priority == "EXPLORE"
