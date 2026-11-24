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
from antkingdom.config.models import SimulationConfig
from antkingdom.core.protocols import (
    EventSink,
    MetricSink,
    NullEventSink,
    NullMetricSink,
)
from antkingdom.core.rng import RandomSource
from antkingdom.entities import Ant, Colony, Task
from antkingdom.world import World, generate_world

# Speed is a display concern only: it never affects simulation results.
MIN_SPEED = 0.25
MAX_SPEED = 64.0

STATE_FORMAT = 1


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

        if state is None:
            # World first, then ants: both draw from the same stream, so the
            # seed fixes the map and the starting headings together.
            self.world: World = generate_world(cfg.world, self.rng.gen)
            self.colony = Colony(cfg.colony, self.world)
            self.colony.spawn_initial(self.rng.gen)
            self._food_at_start = self.world.food_total()
        else:
            self._restore(state)

        self.perception = Perception(self.world, cfg.colony)
        self.policy: Policy = policy or RuleBasedPolicy(cfg.colony)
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
        """Phase 1: every living worker observes the same, unchanged world."""
        observe = self.perception.observe
        return [(ant, observe(ant)) for ant in self.colony.workers if ant.alive]

    def _decide(self, observed: list[tuple[Ant, Observation]]) -> list[tuple[Ant, Decision]]:
        """Phase 2: the policy chooses. Explained ants also get a log entry."""
        decide = self.policy.decide
        if not self._explain:
            return [(ant, decide(obs)) for ant, obs in observed]

        decided: list[tuple[Ant, Decision]] = []
        for ant, obs in observed:
            if ant.id in self._explain:
                decision = decide(obs, explain=True)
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
            else:
                decision = decide(obs)
            decided.append((ant, decision))
        return decided

    def _act(self, decided: list[tuple[Ant, Decision]]) -> None:
        """Phase 3: apply decisions in id order. The only place the world changes."""
        colony = self.colony
        navigator = self.navigator
        gen = self.rng.gen
        tick = self._tick
        emit = self.events.emit

        for ant, decision in decided:
            action = decision.action
            task = decision.task

            if action is Action.MOVE_TO:
                assert decision.goal is not None
                target = navigator.step_towards(ant, decision.goal, gen)
                if target is not None:
                    colony.move(ant, *target)
            elif action is Action.EXPLORE:
                target = navigator.explore_step(ant, gen)
                if target is not None:
                    colony.move(ant, *target)
            elif action is Action.COLLECT:
                if colony.collect(ant) == 0:
                    # Another ant emptied this cell earlier in the same tick.
                    task = Task.EXPLORING
            elif action is Action.DEPOSIT:
                amount = colony.deposit(ant, tick)
                emit(tick, "FOOD_DEPOSITED", {"ant": ant.id, "amount": amount})
            elif action is Action.REST:
                colony.rest(ant)

            if decision.memory_op is MemoryOp.SET:
                if ant.memory is None:
                    emit(tick, "FOOD_FOUND", {"ant": ant.id, "at": list(decision.memory or ())})
                ant.memory = decision.memory
            elif decision.memory_op is MemoryOp.FORGET:
                ant.memory = None

            if ant.task is Task.RESTING and task is not Task.RESTING:
                ant.trip_start = tick  # a fresh trip begins when rest ends
            ant.task = task

    def _world_update(self) -> None:
        """Phase 4: ageing, starvation, and the conditions that end the run."""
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
        for cause, count in sorted(colony.deaths.items()):
            sample[f"deaths_{cause}"] = float(count)
        return sample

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
            raise ValueError(
                f"unsupported snapshot format {state.get('format')!r}; expected {STATE_FORMAT}"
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

        self.rng.set_state(state["rng"])
        self._tick = state["tick"]
        self._food_at_start = state["food_at_start"]
        self.finished_reason = state["finished_reason"]
