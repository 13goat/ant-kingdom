"""The learned brain's action set: nine high-level options (ADR 0025).

A learned policy does not choose engine Actions directly. It chooses one of the
options below; `compile_option` turns that choice into the same `Decision` the
rule-based policy would have built for it, with the same bookkeeping (memory,
announcing, trail cool-down, the task the ant moves into).

    Observation ─encode─▶ features ─network─▶ scores ─mask, pick─▶ Option ─compile─▶ Decision

Two properties are tested, because the experiment's meaning rests on them:

1. **Nothing is lost.** Every decision the rules make in world E1 is one option,
   compiled back exactly. Running the rules *through* the options reproduces the
   rule-based run bit for bit (`RulesThroughOptions` in `learning/policy.py`).
   So the action set can express the baseline, and a learned policy that loses
   has lost on its choices, not on its vocabulary.
2. **Nothing is added.** An option is legal only where the rules could do the
   same thing (`legal_mask`), so a learned policy cannot rest in the field or
   deposit away from the nest. The engine also refuses those (ADR 0025).

Only workers in world E1 are covered: no predators, no queen, no scouts or
soldiers. `check_supported` refuses anything else.

Pure functions only: no randomness, no state.
"""

from __future__ import annotations

from enum import IntEnum

import numpy as np

from antkingdom.behavior.decision import Action, Decision, MemoryOp, Observation
from antkingdom.behavior.policy import RuleBasedPolicy
from antkingdom.communication.messages import Message
from antkingdom.config.models import SimulationConfig
from antkingdom.entities.ant import Task


class Option(IntEnum):
    """What a learned worker can choose to do this tick."""

    EXPLORE = 0  # one wandering step
    TO_FOOD = 1  # walk towards the food in sight (and remember it)
    TO_MEMORY = 2  # walk towards the remembered food
    TO_TIP = 3  # walk towards food another ant announced (and remember it)
    FOLLOW_TRAIL = 4  # step uphill on the pheromone
    COLLECT = 5  # pick up the food underfoot
    GO_HOME = 6  # walk towards the nest
    DEPOSIT = 7  # put carried food into the store (on the nest only)
    REST = 8  # recover energy (on the nest only)


N_OPTIONS = len(Option)
OPTION_NAMES = tuple(o.name for o in Option)


def check_supported(cfg: SimulationConfig) -> None:
    """Refuse worlds the option set does not cover.

    Raises:
        ValueError: if predators, the queen, scouts or soldiers are switched on.
    """
    problems = []
    if cfg.danger.enabled:
        problems.append("danger.enabled")
    if cfg.queen.enabled:
        problems.append("queen.enabled")
    if cfg.roles.scout_ratio > 0:
        problems.append("roles.scout_ratio > 0")
    if cfg.roles.soldier_ratio > 0:
        problems.append("roles.soldier_ratio > 0")
    if problems:
        raise ValueError(
            "the learned brain covers workers in world E1 only (ADR 0025); switch off: "
            + ", ".join(problems)
        )


class OptionSet:
    """Masks and compiles options for one simulation's config."""

    def __init__(self, cfg: SimulationConfig) -> None:
        """Bind to the thresholds the bookkeeping needs.

        Args:
            cfg: the simulation config. Must be world E1 (see `check_supported`).
        """
        check_supported(cfg)
        self._capacity = cfg.colony.carry_capacity
        self._trail_threshold = cfg.pheromone.follow_threshold if cfg.pheromone.enabled else 0.0

    # ---------------------------------------------------------------- legal

    def legal(self, obs: Observation) -> np.ndarray:
        """Which options are allowed for this observation (bool, length N_OPTIONS).

        EXPLORE is always legal, so the mask is never empty.
        """
        here = (obs.x, obs.y)
        mask = np.zeros(N_OPTIONS, dtype=bool)
        mask[Option.EXPLORE] = True
        mask[Option.TO_FOOD] = obs.visible_food is not None and obs.visible_food != here
        mask[Option.TO_MEMORY] = obs.memory is not None and obs.memory != here
        mask[Option.TO_TIP] = self.tip(obs) is not None
        mask[Option.FOLLOW_TRAIL] = obs.trail_step is not None
        mask[Option.COLLECT] = obs.food_here > 0 and obs.carrying < self._capacity
        mask[Option.GO_HOME] = not obs.at_nest
        mask[Option.DEPOSIT] = obs.carrying > 0 and obs.at_nest
        # Resting with a full tank changes nothing, so a greedy brain that picks it once
        # picks it forever (the observation never changes). The rules never do it
        # (rules 2 and 3 both need energy below 100%). ADR 0025 rev 1, found in M4.2 step 1.
        mask[Option.REST] = obs.at_nest and obs.energy_ratio < 1.0
        return mask

    @staticmethod
    def tip(obs: Observation) -> Message | None:
        """The FOOD_FOUND message the rules would heed (nearest food first)."""
        tip = RuleBasedPolicy._best_tip(obs)  # one definition of the heeded tip
        return tip if tip is not None and tip.payload is not None else None

    # -------------------------------------------------------------- compile

    def compile(self, obs: Observation, option: Option) -> Decision:
        """The Decision the rules would build for this choice.

        Raises:
            ValueError: if the option is not legal for this observation.
        """
        if not self.legal(obs)[option]:
            raise ValueError(f"option {option.name} is not legal here: {obs.to_dict()}")
        here = (obs.x, obs.y)
        if option is Option.EXPLORE:
            # Rule 8: standing on a remembered spot that turned out empty -> forget it.
            forget = obs.memory == here and obs.food_here == 0
            # Rule 12: on top of a trail with no food -> ignore trail for a while.
            # The rules reach rule 12 only with no memory, so the cool-down needs that too.
            peak = (
                obs.memory is None
                and obs.trail_here is not None
                and obs.trail_step is None
                and obs.trail_here >= self._trail_threshold > 0.0
            )
            return Decision(
                Action.EXPLORE,
                Task.EXPLORING,
                memory_op=MemoryOp.FORGET if forget else MemoryOp.KEEP,
                start_cooldown=peak,
            )
        if option is Option.TO_FOOD:
            assert obs.visible_food is not None
            return Decision(
                Action.MOVE_TO,
                Task.GOING_TO_FOOD,
                goal=obs.visible_food,
                memory_op=MemoryOp.SET,
                memory=obs.visible_food,
                announce=obs.memory is None,
            )
        if option is Option.TO_MEMORY:
            return Decision(Action.MOVE_TO, Task.GOING_TO_FOOD, goal=obs.memory)
        if option is Option.TO_TIP:
            tip = self.tip(obs)
            assert tip is not None and tip.payload is not None
            return Decision(
                Action.MOVE_TO,
                Task.GOING_TO_FOOD,
                goal=tip.payload,
                memory_op=MemoryOp.SET,
                memory=tip.payload,
                heeded=tip,
            )
        if option is Option.FOLLOW_TRAIL:
            return Decision(Action.FOLLOW_TRAIL, Task.EXPLORING, goal=obs.trail_step)
        if option is Option.COLLECT:
            fills_up = obs.carrying + min(obs.food_here, self._capacity - obs.carrying)
            return Decision(
                Action.COLLECT,
                Task.RETURNING if fills_up >= self._capacity else Task.GOING_TO_FOOD,
                memory_op=MemoryOp.SET,
                memory=here,
                announce=obs.memory is None,
            )
        if option is Option.GO_HOME:
            return Decision(Action.MOVE_TO, Task.RETURNING, goal=obs.home)
        if option is Option.DEPOSIT:
            # The rules move into RESTING here when energy is low, as a plan for the
            # next tick. A learned policy makes that choice next tick itself.
            return Decision(Action.DEPOSIT, Task.EXPLORING)
        return Decision(Action.REST, Task.RESTING)

    # ---------------------------------------------------------------- label

    @staticmethod
    def label(obs: Observation, decision: Decision) -> Option:
        """Which option a rule-based decision is. Used for imitation and the parity test.

        Raises:
            ValueError: for decisions outside world E1 (soldiers, danger, the queen).
        """
        action = decision.action
        if action is Action.EXPLORE:
            return Option.EXPLORE
        if action is Action.FOLLOW_TRAIL:
            return Option.FOLLOW_TRAIL
        if action is Action.COLLECT:
            return Option.COLLECT
        if action is Action.DEPOSIT:
            return Option.DEPOSIT
        if action is Action.REST:
            return Option.REST
        if action is Action.MOVE_TO:
            if decision.heeded is not None:
                return Option.TO_TIP
            if decision.memory_op is MemoryOp.SET:
                return Option.TO_FOOD
            # By task, not by goal: a memory equal to home must still be TO_MEMORY.
            if decision.task is Task.RETURNING and decision.goal == obs.home:
                return Option.GO_HOME
            if decision.task is Task.GOING_TO_FOOD and decision.goal == obs.memory:
                return Option.TO_MEMORY
        raise ValueError(f"no option for decision {decision} (outside world E1?)")
