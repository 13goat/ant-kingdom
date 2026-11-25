"""Typed, validated, immutable configuration models.

Every tunable number in the simulation is declared here exactly once.
Nothing in the codebase may hardcode a value that belongs in this file.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Base(BaseModel):
    """Shared behaviour for every config model

    frozen=True         -- a config can never be mutated after loading, so a run
                           cannot silently change its own parameters halfway through.
    extra="forbid"      -- an unknown key in the TOML is an error, not a shrug.
                           This is what turns a typo ("widht") into an immediate,
                           named failure instead of a value that is silently ignored.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")


class WorldConfig(_Base):
    """Size and contents of the grid world."""

    width: int = Field(default=100, ge=8, le=4096)
    height: int = Field(default=100, ge=8, le=4096)
    # Capped below the percolation threshold (~0.41 on a 4-connected grid):
    # above it the map shatters into islands and experiments stop meaning
    # anything. At 0.35 every measured seed kept >= 88% of floor reachable.
    # See docs/decisions/0003-obstacle-density-cap.md.
    obstacle_density: float = Field(default=0.08, ge=0.0, le=0.35)
    food_cluster_count: int = Field(default=5, ge=1, le=1000)
    food_per_cluster: int = Field(default=40, ge=1, le=100_000)
    nest_position: tuple[int, int] = (50, 50)

    @model_validator(mode="after")
    def _nest_must_be_inside_the_world(self) -> WorldConfig:
        """Reject a nest placed outside the grid."""
        x, y = self.nest_position
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError(
                f"nest_position {self.nest_position} is outside "
                f"the {self.width}x{self.height} world"
            )
        return self


class ColonyConfig(_Base):
    """Population limits, the per-ant energy economy, and how ants navigate."""

    initial_workers: int = Field(default=200, ge=1, le=100_000)
    max_population: int = Field(default=500, ge=1, le=100_000)

    # --- energy: spent by moving, restored by resting on a nest tile
    energy_max: float = Field(default=100.0, gt=0.0)
    energy_per_move: float = Field(default=0.15, ge=0.0)
    energy_rest_gain: float = Field(default=2.0, gt=0.0)
    return_energy_ratio: float = Field(default=0.30, ge=0.0, le=1.0)

    # --- health: only drains while energy is zero; death at zero health
    health_max: float = Field(default=100.0, gt=0.0)
    starvation_damage: float = Field(default=1.0, ge=0.0)
    rest_health_gain: float = Field(default=0.5, ge=0.0)

    carry_capacity: int = Field(default=1, ge=1, le=100)
    perception_radius: int = Field(default=5, ge=1, le=64)

    # --- navigation
    # "greedy" is the measurable baseline; "astar" is the real pathfinder.
    pathfinding: Literal["astar", "greedy"] = "astar"
    path_cache_size: int = Field(default=4096, ge=0, le=1_000_000)
    # Chance per step that an exploring ant keeps its current heading.
    explore_persistence: float = Field(default=0.85, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _initial_workers_must_fit(self) -> ColonyConfig:
        """A colony cannot start above its own hard cap."""
        if self.initial_workers > self.max_population:
            raise ValueError(
                f"initial_workers ({self.initial_workers}) exceeds "
                f"max_population ({self.max_population})"
            )
        return self


class PheromoneConfig(_Base):
    """Food-trail pheromone (stigmergy). See docs/decisions/0008-pheromone-model.md.

    Ants carrying food refresh the trail on every step home. The strength laid
    fades with distance from the food, so the trail forms a gradient that points
    *towards* food. Exploring ants climb that gradient. Trail evaporates every tick.
    A cell keeps the strongest recent deposit; deposits never add up.
    """

    enabled: bool = False
    deposit: float = Field(default=1.0, gt=0.0)  # laid at the food cell
    trail_length: int = Field(default=40, ge=1)  # steps over which the deposit fades to 0
    evaporation: float = Field(default=0.02, ge=0.0, le=1.0)  # fraction lost per tick
    follow_threshold: float = Field(default=0.05, gt=0.0)  # weaker trail is ignored
    cooldown: int = Field(default=20, ge=0)  # ticks to ignore trail after a dead end


class SignalsConfig(_Base):
    """Direct local messages between ants. See docs/decisions/0009-messages.md."""

    enabled: bool = False
    radius: int = Field(default=6, ge=1, le=64)  # Chebyshev distance a message carries


class RolesConfig(_Base):
    """Worker specialisation. See docs/decisions/0012-roles.md.

    Ratios of 0 mean every ant is a plain worker, exactly as in v1.1.0.
    Roles are dealt by ant id (no randomness).
    """

    scout_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    soldier_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    scout_perception_radius: int = Field(default=8, ge=1, le=64)
    scout_signal_radius: int = Field(default=15, ge=1, le=4096)
    patrol_radius: int = Field(default=8, ge=1, le=4096)

    @model_validator(mode="after")
    def _ratios_must_leave_room_for_workers(self) -> RolesConfig:
        """Scouts and soldiers together cannot exceed the whole colony."""
        if self.scout_ratio + self.soldier_ratio > 1.0:
            raise ValueError(
                f"scout_ratio ({self.scout_ratio}) + soldier_ratio ({self.soldier_ratio}) "
                "exceeds 1.0"
            )
        return self


class DangerConfig(_Base):
    """Predators. See docs/decisions/0013-predators.md."""

    enabled: bool = False
    first_spawn: int = Field(default=500, ge=0)
    spawn_interval: int = Field(default=300, ge=1)
    max_predators: int = Field(default=3, ge=0, le=1000)
    predator_health: float = Field(default=30.0, gt=0.0)
    soldier_damage: float = Field(default=5.0, ge=0.0)
    chase_radius: int = Field(default=6, ge=0, le=4096)
    alarm_cooldown: int = Field(default=30, ge=0)  # ticks between one ant's DANGER calls
    avoid_radius: int = Field(default=8, ge=0, le=4096)  # heed DANGER this close to the threat
    # A predator that catches nothing for this many ticks leaves the map (ADR 0013 rev 2).
    # 0 = never: the v1.2.0 behaviour, kept so v1.2.0 runs reproduce bit for bit.
    give_up_ticks: int = Field(default=0, ge=0)
    # Fleeing ants never step within one cell of the threat they flee (ADR 0013 rev 3).
    # False = v1.2.0: they run straight home, even past a predator at the door.
    flee_avoid: bool = False
    # Every this many ticks each predator takes one extra step: speed 1 + 1/N (ADR 0013 rev 4).
    # 0 = never: predators as fast as ants, as before.
    sprint_interval: int = Field(default=0, ge=0)
    # A predator that has caught this many ants is full and leaves (ADR 0013 rev 4).
    # 0 = never full.
    satiety_kills: int = Field(default=0, ge=0)
    # After a kill a predator eats for this many ticks: no moving, no catching. With it on,
    # a predator also spends its spawn tick entering the map (ADR 0013 rev 6). 0 = off.
    handling_ticks: int = Field(default=0, ge=0)
    # A soldier two steps from a predator holds its ground and lets it come, so it strikes
    # first instead of stepping in and being caught before its blow (ADR 0013 rev 7).
    soldier_hold: bool = False


class QueenConfig(_Base):
    """Colony priorities. See docs/decisions/0014-queen.md."""

    enabled: bool = False
    decision_interval: int = Field(default=50, ge=1)
    defend_window: int = Field(default=100, ge=0)
    guard_radius: int = Field(default=10, ge=0, le=4096)
    conserve_deaths: int = Field(default=5, ge=1)
    conserve_energy_ratio: float = Field(default=0.4, ge=0.0, le=1.0)
    conserve_return_ratio: float = Field(default=0.5, ge=0.0, le=1.0)
    explore_scout_ratio: float = Field(default=0.25, ge=0.0, le=1.0)
    defend_soldier_ratio: float = Field(default=0.3, ge=0.0, le=1.0)


class EngineConfig(_Base):
    """How time advances."""

    max_ticks: int = Field(default=10_000, ge=1)
    target_tps: float = Field(default=60.0, ge=0.0)  # 0.0 == unlimited
    check_invariants: bool = False


class MetricsConfig(_Base):
    """How often aggregated metrics are sampled."""

    sample_interval: int = Field(default=50, ge=1)


class RenderConfig(_Base):
    """Window layout. Never affects simulation results."""

    cell_size: int = Field(default=7, ge=2, le=32)
    panel_width: int = Field(default=300, ge=200, le=800)
    legend_width: int = Field(default=230, ge=0, le=600)  # 0 hides the colour legend column
    fps: int = Field(default=60, ge=1, le=240)


class SimulationConfig(_Base):
    """The root object. One instance == one fully described simulation."""

    seed: int = Field(default=42, ge=0)
    world: WorldConfig = WorldConfig()
    colony: ColonyConfig = ColonyConfig()
    pheromone: PheromoneConfig = PheromoneConfig()
    signals: SignalsConfig = SignalsConfig()
    roles: RolesConfig = RolesConfig()
    danger: DangerConfig = DangerConfig()
    queen: QueenConfig = QueenConfig()
    engine: EngineConfig = EngineConfig()
    metrics: MetricsConfig = MetricsConfig()
    render: RenderConfig = RenderConfig()
