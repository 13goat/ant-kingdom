"""The simulation clock: the only thing in the project that advances time.

One tick is six fixed phases and the order never changes:

    1. SENSE    every worker reads the world            (read-only)
    2. DECIDE   the policy turns observations into decisions (nothing mutates)
    3. ACT      decisions are applied in ant-id order    (the only mutation point)
    4. WORLD    ageing, starvation, deaths, end conditions
    5. tick += 1
    6. COLLECT  metrics, labelled with the new tick

A metric row labelled `tick=k` always describes the state after k completed
ticks — the same meaning `Simulation.tick` has everywhere else. (An earlier
version collected before the increment, so row k held the state after k+1
ticks; the independent review caught it. See WORKLOG 2026-11-24.)

Splitting SENSE/DECIDE from ACT is "double buffering": every ant decides from
the same snapshot of the world, so no ant gains an edge from being processed
first. Conflicts that remain (two ants reaching for the last unit of food) are
resolved in ACT by id order — see docs/decisions/0005.
"""

from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Iterable
from typing import Any

import numpy as np

from antkingdom.behavior import (
    Action,
    Decision,
    MemoryOp,
    Navigator,
    Observation,
    Perception,
    Policy,
    RuleBasedPolicy,
)
from antkingdom.communication import MessageBus, MessageKind
from antkingdom.config.models import SimulationConfig
from antkingdom.core.protocols import (
    EventSink,
    MetricSink,
    NullEventSink,
    NullMetricSink,
)
from antkingdom.core.rng import RandomSource
from antkingdom.danger import PredatorPack
from antkingdom.entities import Ant, Colony, Role, Task, rebalance_roles
from antkingdom.entities.ant import Cell
from antkingdom.world import World, generate_world
from antkingdom.world.generator import CLUSTER_RADIUS

# 4-way moves in the navigator's order (ADR 0004); used by fleeing ants.
_STEPS: tuple[Cell, ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))
_MOVES = frozenset({Action.MOVE_TO, Action.EXPLORE, Action.FOLLOW_TRAIL})

# Speed is a display concern only: it never affects simulation results.
MIN_SPEED = 0.25
MAX_SPEED = 64.0

# 3: v1.2.0 (predators, queen, roles, alarm cooldowns). 2 was v1.1.0, 1 was v1.0.0.
STATE_FORMAT = 3

PRIORITY_CODES = {"GATHER": 1, "EXPLORE": 2, "DEFEND": 3, "CONSERVE": 4}

# Messages that start an errand the ant keeps until it arrives (ADR 0013 rev 1).
CALL_KINDS = (
    MessageKind.DANGER,
    MessageKind.NEED_HELP,
    MessageKind.PROTECT_QUEEN,
    MessageKind.RETURN_HOME,
)


class Simulation:
    """Owns the world, the colony, the clock, and the one random source.

    The engine never reads a wall clock. The only unit of time inside the
    simulation is the tick; real seconds exist solely for the renderer and
    the TPS counter.
    """

    def __init__(
        self,
        cfg: SimulationConfig,
        *,
        metrics: MetricSink | None = None,
        events: EventSink | None = None,
        policy: Policy | None = None,
        explain_ants: Iterable[int] = (),
        state: dict[str, Any] | None = None,
    ) -> None:
        """Build a simulation from a validated config.

        Args:
            cfg: the experiment definition. Frozen; never mutated.
            metrics: where samples go. Defaults to a null sink.
            events: where events go. Defaults to a null sink.
            policy: the workers' brain. Defaults to the rule-based policy.
            explain_ants: ids of ants whose every decision is logged with reasons.
            state: a dict from `to_state()`; when given, the simulation resumes
                from it instead of generating a fresh world.
        """
        self.cfg = cfg
        self.rng = RandomSource(cfg.seed)
        self.metrics: MetricSink = metrics or NullMetricSink()
        self.events: EventSink = events or NullEventSink()
        self._explain = frozenset(explain_ants)

        self._tick = 0
        self._paused = False
        self._speed = 1.0
        self.finished_reason: str | None = None

        # Phase 2 machinery. It always exists, but does nothing (and draws no
        # random numbers) while its feature is switched off — see ADR 0010.
        self._smell = cfg.pheromone.enabled
        self._talk = cfg.signals.enabled
        self.bus = MessageBus(cfg.signals.radius)
        self.trail_follow_steps = 0
        self.trail_deposited = 0.0
        self.signals_acted = 0
        # food source index -> tick it was first found by an ant's own senses
        self.discoveries: dict[int, int] = {}

        # v1.2.0 machinery: roles, predators, queen. Same rule as above.
        self._roles_on = (
            cfg.roles.scout_ratio > 0 or cfg.roles.soldier_ratio > 0 or cfg.queen.enabled
        )
        self._danger = cfg.danger.enabled
        self._flee_avoid = cfg.danger.enabled and cfg.danger.flee_avoid
        self._queen = cfg.queen.enabled
        self.alarms_sent = 0
        self.priority = "GATHER"  # the queen's current priority
        self.priority_ticks: dict[str, int] = {}
        self.return_override: float | None = None  # set by CONSERVE
        self._deaths_at_check = 0

        if state is None:
            # World first, then ants: both draw from the same stream, so the
            # seed fixes the map and the starting headings together.
            self.world: World = generate_world(cfg.world, self.rng.gen)
            self.colony = Colony(cfg.colony, self.world)
            self.colony.spawn_initial(self.rng.gen, cfg.roles.scout_ratio, cfg.roles.soldier_ratio)
            self.pack = PredatorPack(cfg.danger, self.world)
            self._food_at_start = self.world.food_total()
        else:
            self._restore(state)

        self.perception = Perception(self.world, cfg.colony, cfg.pheromone, cfg.roles)
        self.policy: Policy = policy or RuleBasedPolicy(
            cfg.colony, cfg.pheromone, cfg.roles, cfg.danger
        )
        self.navigator = Navigator(self.world, cfg.colony)
        self._reachable_cells = max(
            1, int(self.world.reachable_from(*self.world.nest_position).sum())
        )
        if state is None:
            self._collect()  # the starting state is row 0; a resumed run already has it

    # ---------------------------------------------------------------- state

    @property
    def tick(self) -> int:
        """How many ticks have completed."""
        return self._tick

    @property
    def paused(self) -> bool:
        """Whether run() currently refuses to advance."""
        return self._paused

    @property
    def speed(self) -> float:
        """Display speed multiplier. Never affects results."""
        return self._speed

    @property
    def explained_ants(self) -> tuple[int, ...]:
        """Ids of ants whose decisions are logged with reasons, sorted."""
        return tuple(sorted(self._explain))

    @property
    def finished(self) -> bool:
        """True once the colony has collapsed; time no longer advances."""
        return self.finished_reason is not None

    # -------------------------------------------------------------- control

    def pause(self) -> None:
        """Stop run() from advancing. Idempotent."""
        self._paused = True

    def resume(self) -> None:
        """Allow run() to advance again. Idempotent."""
        self._paused = False

    def toggle_pause(self) -> None:
        """Flip the paused flag (bound to Space in the viewer)."""
        self._paused = not self._paused

    def faster(self) -> None:
        """Double the display speed, clamped to MAX_SPEED."""
        self._speed = min(self._speed * 2.0, MAX_SPEED)

    def slower(self) -> None:
        """Halve the display speed, clamped to MIN_SPEED."""
        self._speed = max(self._speed / 2.0, MIN_SPEED)

    # ----------------------------------------------------------------- time

    def step(self) -> None:
        """Advance exactly one tick. Does nothing once the colony has collapsed.

        Runs even while paused: single-stepping is how you debug a frozen
        simulation, so it must ignore the pause flag by design.
        """
        if self.finished:
            return
        observed = self._sense()
        decided = self._decide(observed)
        self._act(decided)
        if self._danger:
            self._predators()
        self._world_update()
        self._tick += 1
        self._collect()
        if self.cfg.engine.check_invariants:
            self.check_invariants()

    def run(self, ticks: int) -> int:
        """Advance up to `ticks` ticks, stopping early if paused or finished.

        Args:
            ticks: maximum number of ticks to advance. Must be >= 0.

        Returns:
            How many ticks actually ran.

        Raises:
            ValueError: if ticks is negative.
        """
        if ticks < 0:
            raise ValueError(f"ticks must be >= 0, got {ticks}")

        executed = 0
        for _ in range(ticks):
            if self._paused or self.finished:
                break
            self.step()
            executed += 1
        return executed

    # --------------------------------------------------------------- phases

    def _sense(self) -> list[tuple[Ant, Observation]]:
        """Phase 1: every living worker observes the same, unchanged world.

        With signals on, last tick's messages are delivered first, so every
        ant's inbox reflects one consistent snapshot of positions.
        """
        observe = self.perception.observe
        if not self._talk and not self._danger and self.return_override is None:
            return [(ant, observe(ant)) for ant in self.colony.workers if ant.alive]

        if self._talk:
            inbox, deliveries = self.bus.deliver(self.colony.workers)
        else:
            inbox, deliveries = {}, []
        for delivery in deliveries:
            message = delivery.message
            self.events.emit(
                self._tick,
                "SIGNAL_SENT",
                {
                    "sender": message.sender,
                    "kind": message.kind.name,
                    "payload": list(message.payload) if message.payload else None,
                    "origin": list(message.origin),
                    "sent_tick": message.sent_tick,
                    "receivers": list(delivery.receivers),
                },
            )
        predators = tuple(cell for _, cell in self.pack.positions()) if self._danger else ()
        observed = [
            (ant, observe(ant, inbox.get(ant.id, ()), predators, self.return_override))
            for ant in self.colony.workers
            if ant.alive
        ]
        if predators and any(obs.predator is not None for _, obs in observed):
            self.pack.last_seen_tick = self._tick
        return observed

    def _decide(self, observed: list[tuple[Ant, Observation]]) -> list[tuple[Ant, Decision]]:
        """Phase 2: the policy chooses. Explained ants also get a log entry."""
        # A policy may decide for the whole colony at once (Phase 4: one forward pass
        # of a network per tick). It must give the same decisions as `decide`.
        decide_batch = getattr(self.policy, "decide_batch", None)
        if decide_batch is not None:
            batch = decide_batch([obs for _, obs in observed])
            decided = [(ant, d) for (ant, _), d in zip(observed, batch, strict=True)]
            # Explained ants: a policy that can describe an applied decision does so
            # (a sampling brain must not draw again). Otherwise a pure policy decides
            # again with reasons; it gives the same choice, so watching changes nothing.
            if self._explain:
                describe = getattr(self.policy, "explain", None)
                for (ant, obs), (_, d) in zip(observed, decided, strict=True):
                    if ant.id in self._explain:
                        logged = describe(obs, d) if describe else self.policy.decide(obs, True)
                        self._log_decision(ant, obs, logged)
            return decided

        decide = self.policy.decide
        if not self._explain:
            return [(ant, decide(obs)) for ant, obs in observed]

        decided = []
        for ant, obs in observed:
            if ant.id in self._explain:
                decision = decide(obs, explain=True)
                self._log_decision(ant, obs, decision)
            else:
                decision = decide(obs)
            decided.append((ant, decision))
        return decided

    def _log_decision(self, ant: Ant, obs: Observation, decision: Decision) -> None:
        """One DECISION event: what the ant saw, what it chose, and why."""
        self.events.emit(
            self._tick,
            "DECISION",
            {
                "ant": ant.id,
                "perceived": obs.to_dict(),
                "action": decision.action.name,
                "goal": list(decision.goal) if decision.goal else None,
                "next_task": decision.task.name,
                "reasons": list(decision.reasons),
            },
        )

    def _act(self, decided: list[tuple[Ant, Decision]]) -> None:
        """Phase 3: apply decisions in id order. The only place the world changes."""
        colony = self.colony
        navigator = self.navigator
        gen = self.rng.gen
        tick = self._tick
        emit = self.events.emit
        smell, talk = self._smell, self._talk
        if smell:
            colony.tick_trail_cooldowns()
        if self._danger:
            colony.tick_alarm_cooldowns()

        for ant, decision in decided:
            action = decision.action
            task = decision.task
            target = None

            if action is Action.MOVE_TO:
                assert decision.goal is not None
                target = navigator.step_towards(ant, decision.goal, gen)
            elif action is Action.EXPLORE:
                target = navigator.explore_step(ant, gen)
            elif action is Action.FOLLOW_TRAIL:
                assert decision.goal is not None
                target = decision.goal
                self.trail_follow_steps += 1
            # Drawn above exactly as without it, so the random stream is unchanged.
            if decision.avoid is not None and self._flee_avoid and action in _MOVES:
                goal = decision.goal if action is Action.MOVE_TO else None
                target = self._keep_clear(ant, target, decision.avoid, goal)
            elif action is Action.COLLECT:
                if colony.collect(ant) == 0:
                    # Another ant emptied this cell earlier in the same tick.
                    task = Task.EXPLORING
                elif smell:
                    self._lay_trail(ant, self.cfg.pheromone.deposit)
            elif action is Action.DEPOSIT:
                self._require_nest(ant, action)
                amount = colony.deposit(ant, tick)
                emit(tick, "FOOD_DEPOSITED", {"ant": ant.id, "amount": amount})
            elif action is Action.REST:
                self._require_nest(ant, action)
                colony.rest(ant)
            elif action is Action.ATTACK:
                self._attack(ant)

            if target is not None:
                colony.move(ant, *target)
                if smell and ant.carrying:
                    steps = colony.count_trail_step(ant)
                    pher = self.cfg.pheromone
                    self._lay_trail(ant, pher.deposit * (1.0 - steps / pher.trail_length))

            if decision.memory_op is MemoryOp.SET:
                # FOOD_FOUND means "found with its own senses"; adopting a tip is
                # logged as SIGNAL_ACTED instead (review finding: it used to be both).
                if ant.memory is None and decision.heeded is None:
                    emit(tick, "FOOD_FOUND", {"ant": ant.id, "at": list(decision.memory or ())})
                if decision.heeded is None and decision.memory is not None:
                    self._note_discovery(ant, decision.memory)
                ant.memory = decision.memory
            elif decision.memory_op is MemoryOp.FORGET:
                ant.memory = None

            if smell and decision.start_cooldown:
                colony.start_trail_cooldown(ant, self.cfg.pheromone.cooldown)
            if talk and decision.announce and decision.memory is not None:
                reach = self.cfg.roles.scout_signal_radius if ant.role is Role.SCOUT else None
                self.bus.send(ant, MessageKind.FOOD_FOUND, decision.memory, tick, reach)
            if (decision.alarm or decision.call_for_help) and ant.alarm_cooldown == 0:
                self._raise_alarm(ant, decision, tick)
            if decision.heeded is not None:
                self.signals_acted += 1
                heard = decision.heeded
                emit(
                    tick,
                    "SIGNAL_ACTED",
                    {
                        "receiver": ant.id,
                        "sender": heard.sender,
                        "kind": heard.kind.name,
                        "sent_tick": heard.sent_tick,
                        "action": action.name,
                        "goal": list(decision.goal) if decision.goal else None,
                    },
                )

            if ant.task is Task.RESTING and task is not Task.RESTING:
                ant.trip_start = tick  # a fresh trip begins when rest ends
            ant.task = task
            if self._danger or self._queen:
                self._track_call(ant, decision)

    def _require_nest(self, ant: Ant, action: Action) -> None:
        """REST and DEPOSIT happen on the nest only (ADR 0025).

        The rules never ask otherwise, so this changes no earlier run. A learned
        policy might: resting in the field or depositing anywhere would be a hole
        in the world's physics, not a better strategy.

        Raises:
            ValueError: if the ant is not on a nest tile.
        """
        if not self.world.is_nest(ant.x, ant.y):
            where = (ant.x, ant.y)
            raise ValueError(f"ant {ant.id} asked to {action.name} off the nest at {where}")

    def _track_call(self, ant: Ant, decision: Decision) -> None:
        """Keep the errand a heeded call started, and close it when it is done.

        A message lives for one tick, but answering it takes many: a soldier must
        walk to the spot, a recalled worker must reach the nest. The call is
        stored on the ant and the policy keeps following it (ADR 0013 rev 1).
        """
        heard = decision.heeded
        if heard is not None and heard.kind in CALL_KINDS and decision.goal is not None:
            ant.call_kind, ant.call_target = int(heard.kind), decision.goal
        if decision.clear_call:
            ant.call_kind = ant.call_target = None
            return
        if ant.call_kind is None:
            return
        kind = MessageKind(ant.call_kind)
        on_nest = self.world.is_nest(ant.x, ant.y)
        if kind is MessageKind.DANGER and ant.role is not Role.SOLDIER:
            done = on_nest
        elif kind is MessageKind.RETURN_HOME:
            done = on_nest and (
                ant.task is Task.RESTING or ant.energy >= self.cfg.colony.energy_max
            )
        else:  # a soldier's errand: there when on or next to the spot
            tx, ty = ant.call_target or (ant.x, ant.y)
            done = abs(tx - ant.x) + abs(ty - ant.y) <= 1
        if done:
            ant.call_kind = ant.call_target = None

    # ------------------------------------------------------------- danger

    def _raise_alarm(self, ant: Ant, decision: Decision, tick: int) -> None:
        """DANGER (anyone who saw a predator) or NEED_HELP (a soldier in a fight)."""
        if decision.call_for_help is not None:
            kind, where = MessageKind.NEED_HELP, decision.call_for_help
        else:
            assert decision.alarm is not None
            kind, where = MessageKind.DANGER, decision.alarm
        if self._talk:
            self.bus.send(ant, kind, where, tick)
        self.colony.start_alarm_cooldown(ant, self.cfg.danger.alarm_cooldown)
        self.alarms_sent += 1
        self.events.emit(tick, "ALARM", {"ant": ant.id, "kind": kind.name, "at": list(where)})

    def _keep_clear(
        self, ant: Ant, target: Cell | None, threat: Cell, goal: Cell | None
    ) -> Cell | None:
        """A fleeing ant's step, kept out of the threat's reach (ADR 0013 rev 3).

        Safe = on the nest, or at Chebyshev distance >= 2 from the threat: on an
        ordinary tick a predator moves one 4-way step after ACT and kills only on its
        own cell, so it cannot catch an ant there. Ants do not know when predators
        sprint (rev 4): on a sprint tick a "safe" cell at Manhattan distance 2 can
        still be reached - escape is likely, not certain.

        The planned step is kept when safe. Otherwise the safe option (staying put
        included) nearest the goal wins - or, with no goal (exploring), the safe
        option farthest from the threat; with no safe option, the one farthest from
        the threat. Ties go in an order rotated by ant id (rev 5), so ants stacked on
        one cell scatter instead of fleeing in single file. No random numbers.
        """
        world = self.world
        tx, ty = threat

        def safe(c: Cell) -> bool:
            return world.is_nest(*c) or max(abs(c[0] - tx), abs(c[1] - ty)) >= 2

        if target is not None and safe(target):
            return target
        here = (ant.x, ant.y)
        turn = ant.id % len(_STEPS)
        options = [here] + [
            (ant.x + dx, ant.y + dy)
            for dx, dy in _STEPS[turn:] + _STEPS[:turn]
            if world.is_walkable(ant.x + dx, ant.y + dy)
        ]
        safe_options = [c for c in options if safe(c)]
        if safe_options and goal is not None:
            gx, gy = goal
            best = min(safe_options, key=lambda c: abs(c[0] - gx) + abs(c[1] - gy))
        else:
            best = max(safe_options or options, key=lambda c: abs(c[0] - tx) + abs(c[1] - ty))
        return None if best == here else best

    def _attack(self, ant: Ant) -> None:
        """A soldier strikes a predator on or next to its cell, if one is still there."""
        predator = self.pack.adjacent_to(ant.x, ant.y)
        if predator is None:
            return
        if self.pack.wound(predator, self.cfg.danger.soldier_damage):
            self.events.emit(
                self._tick,
                "PREDATOR_KILLED",
                {"predator": predator.id, "by": ant.id, "at": [predator.x, predator.y]},
            )

    def _predators(self) -> None:
        """PREDATORS phase (between ACT and WORLD): spawn, move, kill."""
        pack, colony, gen, tick = self.pack, self.colony, self.rng.gen, self._tick
        pack.tick_busy()
        spawned = pack.spawn_if_due(tick, gen)
        if spawned is not None:
            self.events.emit(
                tick, "PREDATOR_SPAWNED", {"predator": spawned.id, "at": [spawned.x, spawned.y]}
            )
        pack.move(colony.workers, gen, tick)
        for predator, ant in pack.victims(colony.workers):
            colony.kill(ant, "predation")
            self.events.emit(
                tick,
                "ANT_DIED",
                {
                    "ant": ant.id,
                    "cause": "predation",
                    "at": [ant.x, ant.y],
                    "age": ant.age,
                    "predator": predator.id,
                },
            )
        departures = [(p, "full") for p in pack.sate()]
        departures += [(p, "gave up") for p in pack.give_up()]
        for predator, reason in departures:
            self.events.emit(
                tick,
                "PREDATOR_LEFT",
                {
                    "predator": predator.id,
                    "at": [predator.x, predator.y],
                    "kills": predator.kills,
                    "reason": reason,
                },
            )

    # -------------------------------------------------------------- queen

    def _queen_decides(self) -> None:
        """Every decision_interval ticks the queen picks a priority (ADR 0014)."""
        q, colony, tick = self.cfg.queen, self.colony, self._tick
        deaths_now = colony.deaths_total()
        recent_deaths = deaths_now - self._deaths_at_check
        self._deaths_at_check = deaths_now
        seen = self.pack.last_seen_tick

        if self._danger and seen is not None and tick - seen <= q.defend_window:
            priority = "DEFEND"
        elif recent_deaths >= q.conserve_deaths or colony.average_energy() < (
            q.conserve_energy_ratio * self.cfg.colony.energy_max
        ):
            priority = "CONSERVE"
        elif not any(
            a.alive and a.role is Role.WORKER and a.memory is not None for a in colony.workers
        ):
            # Foragers' memories only: they forget a spot once they find it empty,
            # scouts never revisit theirs, so stale scout memories would block
            # EXPLORE forever (independent review, v1.2.0).
            priority = "EXPLORE"
        else:
            priority = "GATHER"

        changed = priority != self.priority
        self.priority = priority
        self.return_override = q.conserve_return_ratio if priority == "CONSERVE" else None

        roles = self.cfg.roles
        scout_ratio = q.explore_scout_ratio if priority == "EXPLORE" else roles.scout_ratio
        soldier_ratio = q.defend_soldier_ratio if priority == "DEFEND" else roles.soldier_ratio
        living = colony.living_count()
        targets = {
            Role.SCOUT: round(living * scout_ratio),
            Role.SOLDIER: round(living * soldier_ratio),
        }
        eligible = {
            a.id
            for a in colony.workers
            if a.alive and not a.carrying and self.world.is_nest(a.x, a.y)
        }
        changes = rebalance_roles(colony.workers, targets, eligible)

        queen = colony.queen
        if queen is not None and self._talk:
            everyone = self.world.width + self.world.height
            if changed and priority == "CONSERVE":
                self.bus.send(queen, MessageKind.RETURN_HOME, None, tick, everyone)
            if priority == "DEFEND":
                threat = self._threat_near_nest(q.guard_radius)
                if threat is not None:
                    self.bus.send(queen, MessageKind.PROTECT_QUEEN, threat, tick, everyone)
        if changed or changes:
            self.events.emit(
                tick,
                "QUEEN_PRIORITY",
                {"priority": priority, "changed": changed, "role_changes": len(changes)},
            )

    def _threat_near_nest(self, radius: int) -> tuple[int, int] | None:
        """Nearest living predator within `radius` of the nest centre (ties: lower id)."""
        nx, ny = self.world.nest_position
        best_key: tuple[int, int] | None = None
        best_cell: tuple[int, int] | None = None
        for pid, (x, y) in self.pack.positions():
            distance = max(abs(x - nx), abs(y - ny))
            if distance <= radius and (best_key is None or (distance, pid) < best_key):
                best_key, best_cell = (distance, pid), (x, y)
        return best_cell

    def _lay_trail(self, ant: Ant, amount: float) -> None:
        """Put pheromone on the ant's cell; keep a running total for efficiency metrics."""
        if amount > 0.0:
            self.trail_deposited += self.world.refresh_trail(ant.x, ant.y, amount)

    def _note_discovery(self, ant: Ant, location: tuple[int, int]) -> None:
        """Record the first tick any ant found each food source by its own senses."""
        x, y = location
        for index, (sx, sy) in enumerate(self.world.food_sources):
            if index in self.discoveries:
                continue
            if abs(x - sx) <= CLUSTER_RADIUS and abs(y - sy) <= CLUSTER_RADIUS:
                self.discoveries[index] = self._tick
                self.events.emit(
                    self._tick,
                    "FOOD_SOURCE_DISCOVERED",
                    {"source": index, "centre": [sx, sy], "ant": ant.id, "at": [x, y]},
                )
                return

    def _world_update(self) -> None:
        """Phase 4: queen, evaporation, ageing, starvation, and the end conditions."""
        if self._queen:
            self.priority_ticks[self.priority] = self.priority_ticks.get(self.priority, 0) + 1
            if self._tick % self.cfg.queen.decision_interval == 0:
                self._queen_decides()
        if self._smell:
            pher = self.cfg.pheromone
            # Anything below a tenth of the follow threshold is invisible to ants
            # anyway; clearing it stops decayed residue lingering forever.
            self.world.evaporate(pher.evaporation, pher.follow_threshold * 0.1)
        colony = self.colony
        for ant in colony.end_of_tick():
            self.events.emit(
                self._tick,
                "ANT_DIED",
                {"ant": ant.id, "cause": ant.death_cause, "at": [ant.x, ant.y], "age": ant.age},
            )

        if colony.queen is None or not colony.queen.alive:
            self._finish("queen_dead")
        elif colony.living_count() == 0:
            self._finish("no_workers_left")

    def _finish(self, reason: str) -> None:
        """Stop time and announce why."""
        if self.finished_reason is None:
            self.finished_reason = reason
            self.events.emit(self._tick, "COLONY_COLLAPSED", {"reason": reason})

    def _collect(self) -> None:
        """Phase 6: hand one sample to the metric sink, every sample_interval ticks."""
        if self._tick % self.cfg.metrics.sample_interval == 0:
            self.metrics.record(self._tick, self.sample())

    # ---------------------------------------------------------- measurement

    def sample(self) -> dict[str, float]:
        """Aggregated metrics for the current tick."""
        colony = self.colony
        sample: dict[str, float] = {
            "tick": float(self._tick),
            "population": float(colony.population()),
            "food_stored": float(colony.stored),
            "food_collected": float(colony.collected_total),
            "food_carried": float(colony.carried_total()),
            "food_in_world": float(self.world.food_total()),
            "deaths_total": float(colony.deaths_total()),
            "avg_energy": colony.average_energy(),
            "trips_completed": float(colony.trips_completed),
            "avg_trip_ticks": colony.average_trip_ticks(),
            "exploration_coverage": float(colony.visited.sum()) / self._reachable_cells,
        }
        for name, count in colony.task_counts().items():
            sample[f"task_{name.lower()}"] = float(count)
        for cause in ("starvation", "predation"):  # always present: fixed CSV columns
            sample[f"deaths_{cause}"] = float(colony.deaths.get(cause, 0))
        for cause, count in sorted(colony.deaths.items()):
            sample[f"deaths_{cause}"] = float(count)

        # Phase 2 — present in every run (zeros when a feature is off) so CSV
        # columns are identical across experimental conditions.
        delivered = self.bus.delivered_total
        sample |= {
            "sources_discovered": float(len(self.discoveries)),
            "trail_total": self.world.trail_total(),
            "trail_deposited": self.trail_deposited,
            "trail_follow_steps": float(self.trail_follow_steps),
            "pheromone_efficiency": (
                colony.collected_total / self.trail_deposited if self.trail_deposited else 0.0
            ),
            "signals_sent": float(self.bus.sent_total),
            "signals_delivered": float(delivered),
            "signals_acted": float(self.signals_acted),
            "communication_success": self.signals_acted / delivered if delivered else 0.0,
        }

        # v1.2.0 — likewise present in every run.
        roles = colony.role_counts()
        sample |= {
            "role_worker": float(roles["WORKER"]),
            "role_scout": float(roles["SCOUT"]),
            "role_soldier": float(roles["SOLDIER"]),
            "predators_alive": float(len(self.pack.alive())),
            "predators_killed": float(self.pack.killed_total),
            "predators_left": float(self.pack.left_total),
            "predators_full": float(self.pack.full_total),
            "alarms_sent": float(self.alarms_sent),
            "queen_priority": float(PRIORITY_CODES[self.priority]) if self._queen else 0.0,
            "priority_compliance": self.priority_compliance() if self._queen else 0.0,
        }
        return sample

    def priority_compliance(self) -> float:
        """Share of living ants doing what the queen's priority asks (ADR 0014)."""
        living = [a for a in self.colony.workers if a.alive]
        if not living:
            return 0.0
        guard = self.cfg.queen.guard_radius
        nx, ny = self.world.nest_position

        def complies(a: Ant) -> bool:
            if self.priority == "GATHER":
                return a.role is Role.WORKER and (a.carrying > 0 or a.task is Task.GOING_TO_FOOD)
            if self.priority == "EXPLORE":
                return a.role is Role.SCOUT or (a.role is Role.WORKER and a.task is Task.EXPLORING)
            if self.priority == "DEFEND":
                near = max(abs(a.x - nx), abs(a.y - ny)) <= guard
                return a.role is Role.SOLDIER and (a.task is Task.FIGHTING or near)
            return a.task in (Task.RESTING, Task.RETURNING)  # CONSERVE

        return sum(complies(a) for a in living) / len(living)

    # ----------------------------------------------------------- invariants

    def check_invariants(self) -> None:
        """Assert the laws that must hold at every tick. Raises on violation."""
        colony, world, cfg = self.colony, self.world, self.cfg.colony

        total = world.food_total() + colony.carried_total() + colony.stored
        if total != self._food_at_start:
            raise AssertionError(
                f"tick {self._tick}: food not conserved — "
                f"expected {self._food_at_start}, got {total} "
                f"(world {world.food_total()}, carried {colony.carried_total()}, "
                f"stored {colony.stored})"
            )

        for ant in colony.workers:
            where = f"tick {self._tick}: ant {ant.id} at ({ant.x},{ant.y})"
            if not world.is_walkable(ant.x, ant.y):
                raise AssertionError(f"{where} is standing on a non-walkable cell")
            if not 0.0 <= ant.energy <= cfg.energy_max:
                raise AssertionError(f"{where} has energy {ant.energy} out of range")
            if not 0 <= ant.carrying <= cfg.carry_capacity:
                raise AssertionError(f"{where} carries {ant.carrying}, over capacity")
            if not ant.alive and ant.carrying:
                raise AssertionError(f"{where} is dead but still carrying food")

    # ------------------------------------------------------------- identity

    def state_hash(self) -> str:
        """Reduce the entire simulation state to one short digest.

        Two runs with the same seed must produce the same sequence of hashes;
        the first tick where they differ is where the bug lives.

        Returns:
            A 16-character hex digest.
        """
        digest = hashlib.blake2b(digest_size=8)
        digest.update(f"tick:{self._tick}".encode())
        digest.update(f"seed:{self.cfg.seed}".encode())
        # The settings that shape dynamics. Without them, two runs that differ
        # only in, say, energy_per_move would share a hash at tick 0.
        # path_cache_size is excluded: it changes speed, never results.
        digest.update(b"world_cfg:" + self.cfg.world.model_dump_json().encode())
        colony_rules = self.cfg.colony.model_dump_json(exclude={"path_cache_size"})
        digest.update(b"colony_cfg:" + colony_rules.encode())
        digest.update(b"rng:" + json.dumps(self.rng.get_state(), sort_keys=True).encode())
        digest.update(b"world:" + self.world.fingerprint())
        digest.update(b"colony:" + self.colony.fingerprint())
        digest.update(f"finished:{self.finished_reason}".encode())
        # Phase 2 state joins the digest only when its feature is on, so a run
        # with every Phase 2 feature off hashes exactly like v1.0.0 (ADR 0010).
        if self._smell:
            digest.update(b"pheromone_cfg:" + self.cfg.pheromone.model_dump_json().encode())
            digest.update(b"trail:" + self.world.trail.tobytes())
            counters = ";".join(
                f"{a.id}:{a.trail_steps}:{a.trail_cooldown}" for a in self.colony.workers
            )
            digest.update(f"trailants:{counters};follow:{self.trail_follow_steps}".encode())
            digest.update(f"deposited:{self.trail_deposited!r}".encode())
        if self._talk:
            digest.update(b"signals_cfg:" + self.cfg.signals.model_dump_json().encode())
            digest.update(b"bus:" + self.bus.fingerprint())
            digest.update(f"acted:{self.signals_acted}".encode())
        # v1.2.0 state, again only when its feature is on (v1.1.0 parity).
        if self._roles_on:
            digest.update(b"roles_cfg:" + self.cfg.roles.model_dump_json().encode())
            digest.update(bytes(int(a.role) for a in self.colony.workers))
        if self._danger:
            # Later additions join the hash only when used, so runs made before
            # them (v1.2.0: give-up off; R2: flee_avoid off) keep their hashes.
            unused = {
                name
                for name, used in (
                    ("give_up_ticks", self.cfg.danger.give_up_ticks),
                    ("flee_avoid", self.cfg.danger.flee_avoid),
                    ("sprint_interval", self.cfg.danger.sprint_interval),
                    ("satiety_kills", self.cfg.danger.satiety_kills),
                    ("handling_ticks", self.cfg.danger.handling_ticks),
                    ("soldier_hold", self.cfg.danger.soldier_hold),
                )
                if not used
            }
            danger_cfg = self.cfg.danger.model_dump_json(exclude=unused or None)
            digest.update(b"danger_cfg:" + danger_cfg.encode())
            digest.update(b"pack:" + self.pack.fingerprint())
            alarms = ",".join(str(a.alarm_cooldown) for a in self.colony.workers)
            digest.update(f"alarms:{alarms};sent:{self.alarms_sent}".encode())
        if self._danger or self._queen:
            calls = ";".join(f"{a.call_kind}:{a.call_target}" for a in self.colony.workers)
            digest.update(f"calls:{calls}".encode())
        if self._queen:
            digest.update(b"queen_cfg:" + self.cfg.queen.model_dump_json().encode())
            digest.update(
                f"priority:{self.priority};override:{self.return_override};"
                f"deaths_at_check:{self._deaths_at_check};"
                f"ticks:{sorted(self.priority_ticks.items())}".encode()
            )
        return digest.hexdigest()

    # ---------------------------------------------------------- persistence

    def to_state(self) -> dict[str, Any]:
        """Everything needed to resume this exact run, as JSON-friendly data.

        The path cache is deliberately absent: A* is deterministic, so paths
        are recomputed on demand and come out identical.
        """
        world = self.world
        return {
            "format": STATE_FORMAT,
            "config": self.cfg.model_dump(mode="json"),
            "tick": self._tick,
            "rng": self.rng.get_state(),
            "finished_reason": self.finished_reason,
            "food_at_start": self._food_at_start,
            "world": {
                "shape": list(world.terrain.shape),
                "nest_position": list(world.nest_position),
                "terrain": base64.b64encode(world.terrain.tobytes()).decode("ascii"),
                "food": base64.b64encode(world.food.tobytes()).decode("ascii"),
            },
            "colony": self.colony.to_dict(),
            "visited": base64.b64encode(np.packbits(self.colony.visited).tobytes()).decode("ascii"),
            "trail": base64.b64encode(world.trail.tobytes()).decode("ascii"),
            "food_sources": [list(s) for s in world.food_sources],
            "phase2": {
                "bus": self.bus.to_dict(),
                "trail_follow_steps": self.trail_follow_steps,
                "trail_deposited": self.trail_deposited,
                "signals_acted": self.signals_acted,
                "discoveries": {str(k): v for k, v in self.discoveries.items()},
                "pack": self.pack.to_dict(),
                "alarms_sent": self.alarms_sent,
                "queen": {
                    "priority": self.priority,
                    "priority_ticks": self.priority_ticks,
                    "return_override": self.return_override,
                    "deaths_at_check": self._deaths_at_check,
                },
            },
        }

    @classmethod
    def from_state(
        cls,
        state: dict[str, Any],
        *,
        metrics: MetricSink | None = None,
        events: EventSink | None = None,
        explain_ants: Iterable[int] = (),
    ) -> Simulation:
        """Rebuild a simulation from `to_state()` output.

        Raises:
            ValueError: if the state was written by an incompatible version.
        """
        if state.get("format") != STATE_FORMAT:
            written_by = {1: "v1.0.0", 2: "v1.1.0"}.get(state.get("format"))
            hint = (
                f" (written by {written_by}; re-run to create a new snapshot)" if written_by else ""
            )
            raise ValueError(
                f"unsupported snapshot format {state.get('format')!r}; "
                f"expected {STATE_FORMAT}{hint}"
            )
        try:
            cfg = SimulationConfig(**state["config"])
            return cls(cfg, metrics=metrics, events=events, explain_ants=explain_ants, state=state)
        except (KeyError, TypeError, IndexError) as exc:
            # ValueError (including pydantic's ValidationError) already reads well.
            raise ValueError(f"malformed snapshot: missing or invalid field {exc}") from exc

    def _restore(self, state: dict[str, Any]) -> None:
        """Load world, colony, clock and random stream from a state dict."""
        shape = tuple(state["world"]["shape"])
        terrain = np.frombuffer(base64.b64decode(state["world"]["terrain"]), dtype=np.int8).reshape(
            shape
        )
        food = np.frombuffer(base64.b64decode(state["world"]["food"]), dtype=np.int32).reshape(
            shape
        )
        # frombuffer gives read-only views; the simulation needs to write.
        self.world = World(terrain.copy(), food.copy(), tuple(state["world"]["nest_position"]))
        self.colony = Colony(self.cfg.colony, self.world)
        self.colony.load_dict(state["colony"])
        cells = shape[0] * shape[1]
        visited = np.unpackbits(
            np.frombuffer(base64.b64decode(state["visited"]), dtype=np.uint8), count=cells
        )
        self.colony.visited = visited.astype(bool).reshape(shape)
        self.world.trail = (
            np.frombuffer(base64.b64decode(state["trail"]), dtype=np.float32).reshape(shape).copy()
        )
        self.world.food_sources = [(int(s[0]), int(s[1])) for s in state["food_sources"]]
        phase2 = state["phase2"]
        self.bus.load_dict(phase2["bus"])
        self.trail_follow_steps = phase2["trail_follow_steps"]
        self.trail_deposited = phase2["trail_deposited"]
        self.signals_acted = phase2["signals_acted"]
        self.discoveries = {int(k): v for k, v in phase2["discoveries"].items()}
        self.pack = PredatorPack(self.cfg.danger, self.world)
        self.pack.load_dict(phase2["pack"])
        self.alarms_sent = phase2["alarms_sent"]
        queen = phase2["queen"]
        self.priority = queen["priority"]
        self.priority_ticks = dict(queen["priority_ticks"])
        self.return_override = queen["return_override"]
        self._deaths_at_check = queen["deaths_at_check"]

        self.rng.set_state(state["rng"])
        self._tick = state["tick"]
        self._food_at_start = state["food_at_start"]
        self.finished_reason = state["finished_reason"]
