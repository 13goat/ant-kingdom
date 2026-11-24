"""The rule-based worker brain: a fixed priority list, evaluated top to bottom.

The first rule whose condition holds wins. Reading order *is* priority order:

    1. carrying food and standing on the nest      -> DEPOSIT
    2. resting and not yet recovered               -> REST
    3. low on energy                               -> REST if home, else go home
    4. carrying a full load                        -> go home
    5. food on this cell                           -> COLLECT (and remember it)
    6. carrying a partial load, nothing in sight   -> go home
    7. food in sight                               -> go to it (and remember it)
    8. arrived at a remembered spot that is empty  -> forget it, explore
    9. remembers food somewhere                    -> go there
   10. otherwise                                   -> explore

This policy is pure: same Observation in, same Decision out, every time.
"""

from __future__ import annotations

from antkingdom.behavior.decision import Action, Decision, MemoryOp, Observation
from antkingdom.config.models import ColonyConfig
from antkingdom.entities.ant import Task


class RuleBasedPolicy:
    """Deterministic priority rules for worker ants. The Phase 1 baseline brain."""

    def __init__(self, cfg: ColonyConfig) -> None:
        """Capture the thresholds the rules compare against."""
        self._return_ratio = cfg.return_energy_ratio
        self._capacity = cfg.carry_capacity

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        """Pick this tick's action for one worker.

        Args:
            obs: what the ant perceives.
            explain: when True, attach human-readable reasons to the decision.
        """
        low_energy = obs.energy_ratio < self._return_ratio
        here = (obs.x, obs.y)

        # 1. deliver
        if obs.carrying > 0 and obs.at_nest:
            return Decision(
                Action.DEPOSIT,
                Task.RESTING if low_energy else Task.EXPLORING,
                reasons=(
                    (
                        f"carrying {obs.carrying} food",
                        "standing on the nest",
                        f"energy {obs.energy_ratio:.0%} -> "
                        + ("will rest next" if low_energy else "will head out again"),
                    )
                    if explain
                    else ()
                ),
            )

        # 2. keep resting until recovered
        if obs.task is Task.RESTING and obs.at_nest and obs.energy_ratio < 1.0:
            return Decision(
                Action.REST,
                Task.RESTING,
                reasons=(
                    (
                        "resting on the nest",
                        f"energy {obs.energy_ratio:.0%} < 100%",
                    )
                    if explain
                    else ()
                ),
            )

        # 3. low energy overrides foraging
        if low_energy:
            why = f"energy {obs.energy_ratio:.0%} < return threshold {self._return_ratio:.0%}"
            if obs.at_nest:
                return Decision(
                    Action.REST,
                    Task.RESTING,
                    reasons=(
                        (
                            why,
                            "already home",
                        )
                        if explain
                        else ()
                    ),
                )
            return Decision(
                Action.MOVE_TO,
                Task.RETURNING,
                goal=obs.home,
                reasons=(
                    (
                        why,
                        f"nest is at {obs.home}",
                    )
                    if explain
                    else ()
                ),
            )

        # 4. full load: go home
        if obs.carrying >= self._capacity:
            return Decision(
                Action.MOVE_TO,
                Task.RETURNING,
                goal=obs.home,
                reasons=(
                    (
                        f"carrying {obs.carrying}/{self._capacity} (full)",
                        f"nest is at {obs.home}",
                    )
                    if explain
                    else ()
                ),
            )

        # 5. food underfoot
        if obs.food_here > 0:
            fills_up = obs.carrying + min(obs.food_here, self._capacity - obs.carrying)
            return Decision(
                Action.COLLECT,
                Task.RETURNING if fills_up >= self._capacity else Task.GOING_TO_FOOD,
                memory_op=MemoryOp.SET,
                memory=here,
                reasons=(
                    (
                        f"{obs.food_here} food on this cell",
                        f"carrying {obs.carrying}/{self._capacity}",
                        "remembering this location",
                    )
                    if explain
                    else ()
                ),
            )

        # 6. partial load and nothing more in sight
        if obs.carrying > 0 and obs.visible_food is None:
            return Decision(
                Action.MOVE_TO,
                Task.RETURNING,
                goal=obs.home,
                reasons=(
                    (
                        f"carrying {obs.carrying} (partial)",
                        "no more food in sight",
                    )
                    if explain
                    else ()
                ),
            )

        # 7. food in sight
        if obs.visible_food is not None:
            return Decision(
                Action.MOVE_TO,
                Task.GOING_TO_FOOD,
                goal=obs.visible_food,
                memory_op=MemoryOp.SET,
                memory=obs.visible_food,
                reasons=((f"food visible at {obs.visible_food}",) if explain else ()),
            )

        if obs.memory is not None:
            # 8. the remembered spot turned out to be empty
            if obs.memory == here:
                return Decision(
                    Action.EXPLORE,
                    Task.EXPLORING,
                    memory_op=MemoryOp.FORGET,
                    reasons=(
                        (
                            f"arrived at remembered food {obs.memory}",
                            "nothing here and nothing in sight",
                            "forgetting this location",
                        )
                        if explain
                        else ()
                    ),
                )
            # 9. head for remembered food
            return Decision(
                Action.MOVE_TO,
                Task.GOING_TO_FOOD,
                goal=obs.memory,
                reasons=(
                    (
                        f"remembers food at {obs.memory}",
                        "no food in sight",
                    )
                    if explain
                    else ()
                ),
            )

        # 10. nothing known: wander
        return Decision(
            Action.EXPLORE,
            Task.EXPLORING,
            reasons=(
                (
                    "no food in sight",
                    "no remembered food location",
                )
                if explain
                else ()
            ),
        )
