"""The rule-based policy: one test per rule, in priority order.

The policy is a pure function, so these tests need no world and no engine —
they hand it an Observation and check the Decision.
"""

from __future__ import annotations

from typing import Any

from antkingdom.behavior import Action, MemoryOp, Observation, RuleBasedPolicy
from antkingdom.config import ColonyConfig
from antkingdom.entities import Task

HOME = (15, 15)


def _obs(**overrides: Any) -> Observation:
    """A healthy, empty-handed explorer standing on plain floor, unless overridden."""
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
        "home": HOME,
    }
    base.update(overrides)
    return Observation(**base)


def _policy(**cfg: Any) -> RuleBasedPolicy:
    return RuleBasedPolicy(ColonyConfig(**cfg))


# ------------------------------------------------------- rule 1: deposit


def test_carrying_on_nest_deposits_then_heads_out() -> None:
    d = _policy().decide(_obs(carrying=1, at_nest=True))
    assert d.action is Action.DEPOSIT
    assert d.task is Task.EXPLORING


def test_carrying_on_nest_with_low_energy_deposits_then_rests() -> None:
    d = _policy().decide(_obs(carrying=1, at_nest=True, energy_ratio=0.1))
    assert d.action is Action.DEPOSIT
    assert d.task is Task.RESTING


# ---------------------------------------------------------- rule 2: rest


def test_resting_ant_keeps_resting_until_full() -> None:
    d = _policy().decide(_obs(task=Task.RESTING, at_nest=True, energy_ratio=0.8))
    assert d.action is Action.REST
    assert d.task is Task.RESTING


def test_fully_rested_ant_goes_back_to_work() -> None:
    d = _policy().decide(_obs(task=Task.RESTING, at_nest=True, energy_ratio=1.0))
    assert d.action is Action.EXPLORE
    assert d.task is Task.EXPLORING


# ---------------------------------------------------- rule 3: low energy


def test_low_energy_away_from_home_returns() -> None:
    d = _policy().decide(_obs(energy_ratio=0.2))
    assert d.action is Action.MOVE_TO
    assert d.goal == HOME
    assert d.task is Task.RETURNING


def test_low_energy_at_home_rests() -> None:
    d = _policy().decide(_obs(energy_ratio=0.2, at_nest=True))
    assert d.action is Action.REST
    assert d.task is Task.RESTING


def test_low_energy_beats_visible_food() -> None:
    """Priority check: survival outranks foraging."""
    d = _policy().decide(_obs(energy_ratio=0.2, visible_food=(6, 5), food_here=3))
    assert d.action is Action.MOVE_TO
    assert d.goal == HOME


def test_exactly_at_threshold_is_not_low() -> None:
    d = _policy(return_energy_ratio=0.3).decide(_obs(energy_ratio=0.3))
    assert d.action is Action.EXPLORE


# ------------------------------------------------------ rule 4: full load


def test_full_load_goes_home_even_past_food() -> None:
    d = _policy().decide(_obs(carrying=1, food_here=5))
    assert d.action is Action.MOVE_TO
    assert d.goal == HOME
    assert d.task is Task.RETURNING


# -------------------------------------------------------- rule 5: collect


def test_food_underfoot_is_collected_and_remembered() -> None:
    d = _policy().decide(_obs(food_here=4))
    assert d.action is Action.COLLECT
    assert d.memory_op is MemoryOp.SET
    assert d.memory == (5, 5)
    assert d.task is Task.RETURNING  # capacity 1: one pickup fills it


def test_larger_capacity_keeps_collecting_until_full() -> None:
    policy = _policy(carry_capacity=3)
    assert policy.decide(_obs(food_here=1)).task is Task.GOING_TO_FOOD  # 1 of 3
    assert policy.decide(_obs(food_here=5)).task is Task.RETURNING  # will fill up


# -------------------------------------------- rule 6: partial load, no food


def test_partial_load_with_nothing_in_sight_goes_home() -> None:
    d = _policy(carry_capacity=3).decide(_obs(carrying=1))
    assert d.action is Action.MOVE_TO
    assert d.goal == HOME


# --------------------------------------------------- rule 7: visible food


def test_visible_food_becomes_the_goal_and_the_memory() -> None:
    d = _policy().decide(_obs(visible_food=(8, 6)))
    assert d.action is Action.MOVE_TO
    assert d.goal == (8, 6)
    assert d.memory_op is MemoryOp.SET
    assert d.memory == (8, 6)
    assert d.task is Task.GOING_TO_FOOD


def test_visible_food_beats_older_memory() -> None:
    d = _policy().decide(_obs(visible_food=(8, 6), memory=(25, 25)))
    assert d.goal == (8, 6)


# ------------------------------------------------- rules 8 and 9: memory


def test_remembered_food_is_the_goal_when_nothing_is_visible() -> None:
    d = _policy().decide(_obs(memory=(25, 25)))
    assert d.action is Action.MOVE_TO
    assert d.goal == (25, 25)
    assert d.memory_op is MemoryOp.KEEP


def test_arriving_at_an_empty_remembered_spot_forgets_it() -> None:
    """The classic deadlock: without this rule the ant stands there forever."""
    d = _policy().decide(_obs(memory=(5, 5)))
    assert d.action is Action.EXPLORE
    assert d.memory_op is MemoryOp.FORGET
    assert d.task is Task.EXPLORING


# ------------------------------------------------------- rule 10: explore


def test_knowing_nothing_means_exploring() -> None:
    d = _policy().decide(_obs())
    assert d.action is Action.EXPLORE
    assert d.task is Task.EXPLORING


# ------------------------------------------------------------- explaining


def test_reasons_are_given_only_when_asked() -> None:
    policy = _policy()
    obs = _obs(energy_ratio=0.2)
    assert policy.decide(obs).reasons == ()
    reasons = policy.decide(obs, explain=True).reasons
    assert any("energy 20%" in r for r in reasons)
    assert any("nest" in r for r in reasons)


def test_explaining_never_changes_the_decision() -> None:
    policy = _policy(carry_capacity=2)
    cases = [
        _obs(),
        _obs(carrying=1, at_nest=True),
        _obs(energy_ratio=0.1),
        _obs(food_here=2),
        _obs(visible_food=(7, 7)),
        _obs(memory=(5, 5)),
        _obs(memory=(9, 9)),
        _obs(carrying=1),
        _obs(carrying=2),
        _obs(task=Task.RESTING, at_nest=True, energy_ratio=0.5),
    ]
    for obs in cases:
        quiet, loud = policy.decide(obs), policy.decide(obs, explain=True)
        assert (quiet.action, quiet.task, quiet.goal, quiet.memory_op, quiet.memory) == (
            loud.action,
            loud.task,
            loud.goal,
            loud.memory_op,
            loud.memory,
        )
        assert loud.reasons
