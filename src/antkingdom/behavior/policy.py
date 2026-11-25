"""Rule-based brains: a fixed priority list per role, evaluated top to bottom.

The first rule whose condition holds wins. Reading order *is* priority order.

WORKER (Phase 1 rules 1-9, Phase 2 rules 10-13, v1.2.0 danger rules D1-D3):

    1. carrying food and standing on the nest      -> DEPOSIT
   D1. a predator in sight, not on the nest         -> run home, raise DANGER
       (D1 and D2 name the threat in `avoid`; with danger.flee_avoid the engine
        keeps the ant out of its reach on the way - ADR 0013 rev 3)
   D2. DANGER heard about a spot nearby             -> run home
   D3. the queen called RETURN_HOME                 -> go home (rest when there)
    2. resting and not yet recovered               -> REST
    3. low on energy                               -> REST if home, else go home
    4. carrying a full load                        -> go home
    5. food on this cell                           -> COLLECT (and remember it)
    6. carrying a partial load, nothing in sight   -> go home
    7. food in sight                               -> go to it (and remember it)
    8. arrived at a remembered spot that is empty  -> forget it, explore
    9. remembers food somewhere                    -> go there
   10. a nearby ant announced food (signals)        -> adopt it as memory, go there
   11. pheromone rises on a neighbouring cell       -> step uphill
   12. standing on a trail peak with no food        -> ignore trail for a while, explore
   13. otherwise                                   -> explore

SCOUT and SOLDIER: see `_scout` and `_soldier` below (ADR 0012).

Every rule beyond Phase 1 fires only when its sense is switched on. With all of
Phase 2 off, the observation carries no trail, no inbox, no predator and the
WORKER role, and the policy makes exactly the Phase 1 decisions.

Announcing: rules 5 and 7 mark `announce=True` only when the ant knew of no
food at all and found some with its own senses (ADR 0009).

These policies are pure: same Observation in, same Decision out, every time.
"""

from __future__ import annotations

from dataclasses import replace

from antkingdom.behavior.decision import Action, Decision, MemoryOp, Observation
from antkingdom.communication.messages import Message, MessageKind
from antkingdom.config.models import ColonyConfig, DangerConfig, PheromoneConfig, RolesConfig
from antkingdom.entities.ant import Role, Task

# Actions that move the ant (and so can carry it into a predator's reach).
_MOVES = frozenset({Action.MOVE_TO, Action.EXPLORE, Action.FOLLOW_TRAIL})

# Messages a soldier answers by going to the payload cell.
SOLDIER_CALLS = (MessageKind.PROTECT_QUEEN, MessageKind.NEED_HELP, MessageKind.DANGER)


class RuleBasedPolicy:
    """Deterministic priority rules for worker ants. The Phase 1 baseline brain."""

    def __init__(
        self,
        cfg: ColonyConfig,
        pheromone: PheromoneConfig | None = None,
        roles: RolesConfig | None = None,
        danger: DangerConfig | None = None,
    ) -> None:
        """Capture the thresholds the rules compare against."""
        self._return_ratio = cfg.return_energy_ratio
        self._capacity = cfg.carry_capacity
        self._trail_threshold = pheromone.follow_threshold if pheromone is not None else 0.0
        roles = roles or RolesConfig()
        self._scout_radius = roles.scout_perception_radius
        self._patrol_radius = roles.patrol_radius
        self._avoid_radius = danger.avoid_radius if danger is not None else 0
        self._soldier_hold = danger.soldier_hold if danger is not None else False

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        """Pick this tick's action for one ant.

        Args:
            obs: what the ant perceives.
            explain: when True, attach human-readable reasons to the decision.
        """
        if obs.role is Role.SOLDIER:
            return self._soldier(obs, explain)
        decision = (
            self._scout(obs, explain) if obs.role is Role.SCOUT else self._worker(obs, explain)
        )
        # Any move made with a predator in sight names it as the threat - also an
        # ant leaving the nest (ADR 0013 rev 3). Only danger.flee_avoid makes the
        # engine act on it, so with it off this changes nothing.
        if obs.predator is not None and decision.avoid is None and decision.action in _MOVES:
            decision = replace(decision, avoid=obs.predator)
        return decision

    # ================================================================ worker

    def _worker(self, obs: Observation, explain: bool) -> Decision:
        """The forager: Phase 1 rules plus communication and danger."""
        threshold = self._return_ratio if obs.return_ratio is None else obs.return_ratio
        low_energy = obs.energy_ratio < threshold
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

        # D1-D3. danger and recall
        safety = self._safety(obs, explain)
        if safety is not None:
            return safety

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
            why = f"energy {obs.energy_ratio:.0%} < return threshold {threshold:.0%}"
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
                announce=obs.memory is None,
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
                announce=obs.memory is None,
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

        #         # 10. someone nearby announced food
        tip = self._best_tip(obs)
        if tip is not None and tip.payload is not None:
            return Decision(
                Action.MOVE_TO,
                Task.GOING_TO_FOOD,
                goal=tip.payload,
                memory_op=MemoryOp.SET,
                memory=tip.payload,
                heeded=tip,
                reasons=(
                    (
                        f"ant {tip.sender} announced food at {tip.payload}",
                        "no food in sight and nothing remembered",
                        "adopting it as memory",
                    )
                    if explain
                    else ()
                ),
            )

        # 11. the trail rises next door: climb towards the food that laid it
        if obs.trail_step is not None:
            return Decision(
                Action.FOLLOW_TRAIL,
                Task.EXPLORING,
                goal=obs.trail_step,
                reasons=(
                    (
                        f"pheromone {obs.trail_here or 0.0:.2f} here, stronger at {obs.trail_step}",
                        "no food in sight and nothing remembered",
                    )
                    if explain
                    else ()
                ),
            )

        # 12. top of a trail with no food: it is stale, stop sniffing for a while
        if obs.trail_here is not None and obs.trail_here >= self._trail_threshold > 0.0:
            return Decision(
                Action.EXPLORE,
                Task.EXPLORING,
                start_cooldown=True,
                reasons=(
                    (
                        f"at the top of a trail ({obs.trail_here:.2f}) but no food here",
                        "trail is stale: ignoring trail for a while",
                    )
                    if explain
                    else ()
                ),
            )

        # 13. nothing known: wander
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

    @staticmethod
    def _best_tip(obs: Observation) -> Message | None:
        """The most useful FOOD_FOUND message: nearest food, then lowest (y, x), then sender.

        Tips pointing at the ant's own cell are skipped — if there were food here,
        rule 5 would already have fired, so such a tip is stale.
        """
        here = (obs.x, obs.y)
        best: Message | None = None
        best_key: tuple[int, int, int, int] | None = None
        for message in obs.inbox:
            if message.kind is not MessageKind.FOOD_FOUND or message.payload is None:
                continue
            if message.payload == here:
                continue
            px, py = message.payload
            key = (abs(px - obs.x) + abs(py - obs.y), py, px, message.sender)
            if best_key is None or key < best_key:
                best, best_key = message, key
        return best

    # ================================================= shared: danger, recall

    def _safety(self, obs: Observation, explain: bool) -> Decision | None:
        """Rules D1-D3, shared by workers and scouts. None when nothing applies.

        A heeded DANGER or RETURN_HOME becomes the ant's call (kept by the engine)
        and keeps steering it home on later ticks until it arrives; the engine
        clears it on arrival (ADR 0013 revision 1).
        """
        if obs.at_nest:
            recall = self._first(obs, (MessageKind.RETURN_HOME,))
            recalled = recall is not None or obs.call_kind is MessageKind.RETURN_HOME
            if recalled and obs.energy_ratio < 1.0:
                return Decision(
                    Action.REST,
                    Task.RESTING,
                    heeded=recall,
                    reasons=(("the queen called everyone home", "resting") if explain else ()),
                )
            return None

        # D1. a predator in sight: run, and warn the others
        if obs.predator is not None:
            return Decision(
                Action.MOVE_TO,
                Task.RETURNING,
                goal=obs.home,
                alarm=obs.predator,
                avoid=obs.predator,
                reasons=(
                    (f"predator in sight at {obs.predator}", "running home, raising DANGER")
                    if explain
                    else ()
                ),
            )

        # D2. a warning about a threat close by
        warning = self._nearest_call(obs, (MessageKind.DANGER,), self._avoid_radius)
        if warning is not None:
            return Decision(
                Action.MOVE_TO,
                Task.RETURNING,
                goal=obs.home,
                heeded=warning,
                avoid=warning.payload,
                reasons=(
                    (
                        f"ant {warning.sender} warned of a predator at {warning.payload}",
                        "going home",
                    )
                    if explain
                    else ()
                ),
            )

        # D2b. still on the way home from an earlier warning
        if obs.call_kind is MessageKind.DANGER:
            return Decision(
                Action.MOVE_TO,
                Task.RETURNING,
                goal=obs.home,
                # No `avoid` here (ADR 0013 rev 6): the warned-of spot is stale by now, and
                # keeping clear of it froze ants whose way home passed it. A predator the
                # ant can actually see still names itself through `decide`.
                reasons=(("still heading home after a DANGER warning",) if explain else ()),
            )

        # D3. recalled by the queen (now, or earlier and not yet home)
        recall = self._first(obs, (MessageKind.RETURN_HOME,))
        if recall is not None or obs.call_kind is MessageKind.RETURN_HOME:
            return Decision(
                Action.MOVE_TO,
                Task.RETURNING,
                goal=obs.home,
                heeded=recall,
                reasons=(("the queen called everyone home",) if explain else ()),
            )
        return None

    @staticmethod
    def _first(obs: Observation, kinds: tuple[MessageKind, ...]) -> Message | None:
        """The first message of the given kinds in the inbox."""
        return next((m for m in obs.inbox if m.kind in kinds), None)

    @staticmethod
    def _nearest_call(
        obs: Observation, kinds: tuple[MessageKind, ...], within: int | None = None
    ) -> Message | None:
        """The message of these kinds whose payload is nearest; ties (y, x), then sender."""
        best: Message | None = None
        best_key: tuple[int, int, int, int] | None = None
        for message in obs.inbox:
            if message.kind not in kinds or message.payload is None:
                continue
            px, py = message.payload
            distance = abs(px - obs.x) + abs(py - obs.y)
            if within is not None and max(abs(px - obs.x), abs(py - obs.y)) > within:
                continue
            key = (distance, py, px, message.sender)
            if best_key is None or key < best_key:
                best, best_key = message, key
        return best

    def _tired(self, obs: Observation, explain: bool) -> Decision | None:
        """Rest / low-energy rules shared by scouts and soldiers."""
        threshold = self._return_ratio if obs.return_ratio is None else obs.return_ratio
        if obs.task is Task.RESTING and obs.at_nest and obs.energy_ratio < 1.0:
            return Decision(
                Action.REST, Task.RESTING, reasons=(("resting on the nest",) if explain else ())
            )
        if obs.energy_ratio < threshold:
            why = f"energy {obs.energy_ratio:.0%} < return threshold {threshold:.0%}"
            if obs.at_nest:
                return Decision(Action.REST, Task.RESTING, reasons=((why,) if explain else ()))
            return Decision(
                Action.MOVE_TO,
                Task.RETURNING,
                goal=obs.home,
                reasons=((why, "going home") if explain else ()),
            )
        return None

    # ================================================================= scout

    def _scout(self, obs: Observation, explain: bool) -> Decision:
        """Explore, announce new food far and wide, never carry (ADR 0012)."""
        safety = self._safety(obs, explain)
        if safety is not None:
            return safety
        tired = self._tired(obs, explain)
        if tired is not None:
            return tired
        food = obs.visible_food
        if food is not None and (
            obs.memory is None
            or abs(food[0] - obs.memory[0]) + abs(food[1] - obs.memory[1]) > self._scout_radius
        ):
            return Decision(
                Action.EXPLORE,
                Task.EXPLORING,
                memory_op=MemoryOp.SET,
                memory=food,
                announce=True,
                reasons=(
                    (f"scout sees new food at {food}", "announcing it, then exploring on")
                    if explain
                    else ()
                ),
            )
        return Decision(
            Action.EXPLORE,
            Task.EXPLORING,
            reasons=(("scouting",) if explain else ()),
        )

    # =============================================================== soldier

    def _soldier(self, obs: Observation, explain: bool) -> Decision:
        """Guard the nest, answer calls, fight predators (ADR 0012)."""
        tired = self._tired(obs, explain)
        if tired is not None:
            # A tired soldier abandons any call it was answering.
            return replace(tired, clear_call=obs.call_kind is not None)

        if obs.predator is not None:
            px, py = obs.predator
            if abs(px - obs.x) + abs(py - obs.y) <= 1:
                return Decision(
                    Action.ATTACK,
                    Task.FIGHTING,
                    goal=obs.predator,
                    call_for_help=obs.predator,
                    reasons=(
                        (f"predator adjacent at {obs.predator}", "attacking, calling for help")
                        if explain
                        else ()
                    ),
                )
            if self._soldier_hold and abs(px - obs.x) + abs(py - obs.y) == 2:
                # rev 7: stepping next to it now would let it move onto this soldier
                # before the soldier's first blow; wait and let it come.
                return Decision(
                    Action.ATTACK,  # strikes nothing this tick: holds its ground
                    Task.FIGHTING,
                    goal=obs.predator,
                    reasons=(
                        (f"predator two steps away at {obs.predator}", "holding, ready to strike")
                        if explain
                        else ()
                    ),
                )
            return Decision(
                Action.MOVE_TO,
                Task.FIGHTING,
                goal=obs.predator,
                reasons=((f"predator in sight at {obs.predator}", "closing in") if explain else ()),
            )

        call = self._nearest_call(obs, SOLDIER_CALLS)
        if call is not None and call.payload is not None and call.payload != (obs.x, obs.y):
            return Decision(
                Action.MOVE_TO,
                Task.FIGHTING,
                goal=call.payload,
                heeded=call,
                reasons=(
                    (f"{call.kind.name} from ant {call.sender} at {call.payload}", "responding")
                    if explain
                    else ()
                ),
            )

        # Still on the way to an earlier call: keep going until there.
        if obs.call_kind in SOLDIER_CALLS and obs.call_target is not None:
            tx, ty = obs.call_target
            if abs(tx - obs.x) + abs(ty - obs.y) > 1:
                return Decision(
                    Action.MOVE_TO,
                    Task.FIGHTING,
                    goal=obs.call_target,
                    reasons=(
                        (f"still answering {obs.call_kind.name} at {obs.call_target}",)
                        if explain
                        else ()
                    ),
                )

        home = obs.home
        if max(abs(obs.x - home[0]), abs(obs.y - home[1])) > self._patrol_radius:
            return Decision(
                Action.MOVE_TO,
                Task.GUARDING,
                goal=home,
                reasons=(
                    (f"more than {self._patrol_radius} cells from the nest", "returning to patrol")
                    if explain
                    else ()
                ),
            )
        return Decision(Action.EXPLORE, Task.GUARDING, reasons=(("patrolling",) if explain else ()))
