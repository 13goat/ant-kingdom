"""The simulation clock: the only thing in the project that advances time.

One tick is six fixed phases and the order never changes:

    1. SENSE    every agent reads the world            (read-only)
    2. DECIDE   policies produce Decisions             (nothing mutates)
    3. ACT      decisions are applied in id order      (the only mutation point)
    4. WORLD    world-level updates
    5. COLLECT  metrics and events
    6. tick += 1

Phases 1-4 are empty in M1.1 — there is nothing alive yet. They exist now so
that later milestones add code *inside* an established structure rather than
rearranging the structure itself.
"""

from __future__ import annotations

import hashlib

from antkingdom.config.models import SimulationConfig
from antkingdom.core.protocols import (
    EventSink,
    MetricSink,
    NullEventSink,
    NullMetricSink,
)
from antkingdom.core.rng import RandomSource
from antkingdom.world import World, generate_world

# Speed is a display concern only: it never affects simulation results.
MIN_SPEED = 0.25
MAX_SPEED = 64.0


class Simulation:
    """Owns the world state, the clock, and the one random source.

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
    ) -> None:
        """Build a simulation from a validated config.

        Args:
            cfg: the experiment definition. Frozen; never mutated.
            metrics: where samples go. Defaults to a null sink.
            events: where events go. Defaults to a null sink.
        """
        self.cfg = cfg
        self.rng = RandomSource(cfg.seed)
        self.metrics: MetricSink = metrics or NullMetricSink()
        self.events: EventSink = events or NullEventSink()

        # The world is built from the same RNG stream, so the seed fixes the map too.
        self.world: World = generate_world(cfg.world, self.rng.gen)
        self._food_at_start = self.world.food_total()

        self._tick = 0
        self._paused = False
        self._speed = 1.0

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

    # -------------------------------------------------------------- control

    def pause(self) -> None:
        """Stop run() from advancing. Idempotent."""
        self._paused = True

    def resume(self) -> None:
        """Allow run() to advance again. Idempotent."""
        self._paused = False

    def toggle_pause(self) -> None:
        """Flip the paused flag (bound to Space in M1.7)."""
        self._paused = not self._paused

    def faster(self) -> None:
        """Double the display speed, clamped to MAX_SPEED."""
        self._speed = min(self._speed * 2.0, MAX_SPEED)

    def slower(self) -> None:
        """Halve the display speed, clamped to MIN_SPEED."""
        self._speed = max(self._speed / 2.0, MIN_SPEED)

    # ----------------------------------------------------------------- time

    def step(self) -> None:
        """Advance exactly one tick.

        Runs even while paused: single-stepping is how you debug a frozen
        simulation, so it must ignore the pause flag by design.
        """
        self._sense()
        self._decide()
        self._act()
        self._world_update()
        self._collect()
        if self.cfg.engine.check_invariants:
            self.check_invariants()
        self._tick += 1

    def run(self, ticks: int) -> int:
        """Advance up to `ticks` ticks, stopping early if paused.

        Args:
            ticks: maximum number of ticks to advance. Must be >= 0.

        Returns:
            How many ticks actually ran. Zero when paused.

        Raises:
            ValueError: if ticks is negative.
        """
        if ticks < 0:
            raise ValueError(f"ticks must be >= 0, got {ticks}")

        executed = 0
        for _ in range(ticks):
            if self._paused:
                break
            self.step()
            executed += 1
        return executed

    # --------------------------------------------------------------- phases

    def _sense(self) -> None:
        """Phase 1. Empty until M1.3."""
        return None

    def _decide(self) -> None:
        """Phase 2. Empty until M1.5."""
        return None

    def _act(self) -> None:
        """Phase 3. Empty until M1.3."""
        return None

    def _world_update(self) -> None:
        """Phase 4. Empty until food regrowth or pheromones exist."""
        return None

    def _collect(self) -> None:
        """Phase 5: hand one sample to the metric sink."""
        self.metrics.record(
            self._tick,
            {"tick": float(self._tick), "food_in_world": float(self.world.food_total())},
        )

    # ----------------------------------------------------------- invariants

    def check_invariants(self) -> None:
        """Assert the laws that must hold at every tick. Raises on violation.

        Food conservation: food in the world + carried + stored is constant.
        Nothing carries or stores food until M1.3/M1.5, so for now the world
        total alone must never change. Those terms join this sum when they exist.
        """
        total = self.world.food_total()
        if total != self._food_at_start:
            raise AssertionError(
                f"tick {self._tick}: food not conserved — "
                f"expected {self._food_at_start}, got {total}"
            )

    # ------------------------------------------------------------- identity

    def state_hash(self) -> str:
        """Reduce the entire simulation state to one short digest.

        Two runs with the same seed must produce the same sequence of hashes;
        the first tick where they differ is where the bug lives.
        Covers tick, seed, RNG position and the world (M1.2); ants join in M1.3.

        Returns:
            A 16-character hex digest.
        """
        digest = hashlib.blake2b(digest_size=8)
        digest.update(f"tick:{self._tick}".encode())
        digest.update(f"seed:{self.cfg.seed}".encode())
        # TODO(M1.6): replace str(dict) with explicit field extraction
        digest.update(str(self.rng.get_state()).encode())
        digest.update(b"world:" + self.world.fingerprint())
        return digest.hexdigest()
