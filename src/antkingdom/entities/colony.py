"""The colony: its ants, its food store, and every rule that changes an ant.

Behaviour code *decides*; this class *applies*. Keeping all mutation here means
there is exactly one place to look when an ant's state is wrong, and one place
to change when storage moves from objects to NumPy arrays in a later phase.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.random import Generator

from antkingdom.config.models import ColonyConfig
from antkingdom.entities.ant import Ant, Cell, Role, Task
from antkingdom.entities.roles import deal_roles
from antkingdom.world.grid import World

_HEADINGS: tuple[Cell, ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Colony:
    """One queen, her workers, and the shared food store."""

    def __init__(self, cfg: ColonyConfig, world: World) -> None:
        """Create an empty colony bound to a world. Call `spawn_initial` next."""
        self.cfg = cfg
        self.world = world
        self.queen: Ant | None = None
        self.workers: list[Ant] = []  # always in id order; dead ants stay listed
        self.stored = 0
        self.collected_total = 0
        self.deaths: dict[str, int] = {}
        self.trips_completed = 0
        self.trip_ticks_total = 0
        # Cells any ant has ever stood on — the colony's exploration coverage.
        self.visited = np.zeros(world.terrain.shape, dtype=bool)

    # ------------------------------------------------------------ creation

    def spawn_initial(
        self, gen: Generator, scout_ratio: float = 0.0, soldier_ratio: float = 0.0
    ) -> None:
        """Create the queen and the configured number of workers on the nest.

        Workers are dealt round-robin across the nest tiles and given a random
        initial heading, so they fan out instead of marching in one line.
        Roles are then dealt by id (no random draws), so the random stream is
        identical whatever the role ratios are.
        """
        cfg = self.cfg
        home = self.world.nest_position
        self.queen = Ant(
            id=0,
            role=Role.QUEEN,
            x=home[0],
            y=home[1],
            home=home,
            energy=cfg.energy_max,
            health=cfg.health_max,
            task=Task.RESTING,
        )
        cells = self.world.nest_cells()
        headings = gen.integers(len(_HEADINGS), size=cfg.initial_workers)
        for i in range(cfg.initial_workers):
            x, y = cells[i % len(cells)]
            dx, dy = _HEADINGS[int(headings[i])]
            self.workers.append(
                Ant(
                    id=i + 1,
                    role=Role.WORKER,
                    x=x,
                    y=y,
                    home=home,
                    energy=cfg.energy_max,
                    health=cfg.health_max,
                    dx=dx,
                    dy=dy,
                )
            )
            self.visited[y, x] = True
        if scout_ratio or soldier_ratio:
            deal_roles(self.workers, scout_ratio, soldier_ratio)

    # ------------------------------------------------------------- actions

    def move(self, ant: Ant, x: int, y: int) -> None:
        """Step an ant onto an adjacent walkable cell and charge the energy cost.

        Raises:
            ValueError: if the target is not walkable or not adjacent. The
                engine should never ask for that, so this is a bug detector.
        """
        dx, dy = x - ant.x, y - ant.y
        if abs(dx) + abs(dy) != 1:
            raise ValueError(f"ant {ant.id}: ({ant.x},{ant.y}) -> ({x},{y}) is not one step")
        if not self.world.is_walkable(x, y):
            raise ValueError(f"ant {ant.id}: ({x},{y}) is not walkable")
        ant.x, ant.y = x, y
        ant.dx, ant.dy = dx, dy
        ant.energy = max(0.0, ant.energy - self.cfg.energy_per_move)
        self.visited[y, x] = True

    def collect(self, ant: Ant) -> int:
        """Pick up food from the ant's cell, up to its free carrying capacity.

        Returns:
            Units actually picked up — zero if another ant emptied the cell
            earlier this tick.
        """
        room = self.cfg.carry_capacity - ant.carrying
        taken = self.world.take_food(ant.x, ant.y, room)
        ant.carrying += taken
        if taken:
            ant.trail_steps = 0  # the pheromone gradient is measured from here
        return taken

    def count_trail_step(self, ant: Ant) -> int:
        """One more step away from the food this ant is carrying. Returns the count."""
        ant.trail_steps += 1
        return ant.trail_steps

    def start_trail_cooldown(self, ant: Ant, ticks: int) -> None:
        """Make the ant ignore trail for `ticks` ticks (it just hit a dead end)."""
        ant.trail_cooldown = ticks

    def start_alarm_cooldown(self, ant: Ant, ticks: int) -> None:
        """Stop the ant raising DANGER again for `ticks` ticks."""
        ant.alarm_cooldown = ticks

    def tick_alarm_cooldowns(self) -> None:
        """Count every living worker's alarm cooldown down by one."""
        for ant in self.workers:
            if ant.alive and ant.alarm_cooldown > 0:
                ant.alarm_cooldown -= 1

    def role_counts(self) -> dict[str, int]:
        """Living workers by role."""
        counts = {Role.WORKER.name: 0, Role.SCOUT.name: 0, Role.SOLDIER.name: 0}
        for ant in self.workers:
            if ant.alive:
                counts[ant.role.name] += 1
        return counts

    def tick_trail_cooldowns(self) -> None:
        """Count every living worker's trail cooldown down by one."""
        for ant in self.workers:
            if ant.alive and ant.trail_cooldown > 0:
                ant.trail_cooldown -= 1

    def deposit(self, ant: Ant, tick: int) -> int:
        """Move everything the ant carries into the store and close its trip."""
        amount = ant.carrying
        if amount:
            self.stored += amount
            self.collected_total += amount
            self.trips_completed += 1
            self.trip_ticks_total += tick - ant.trip_start
            ant.carrying = 0
        ant.trip_start = tick
        return amount

    def rest(self, ant: Ant) -> None:
        """Recover energy and health for one tick. Only meaningful on the nest."""
        cfg = self.cfg
        ant.energy = min(cfg.energy_max, ant.energy + cfg.energy_rest_gain)
        ant.health = min(cfg.health_max, ant.health + cfg.rest_health_gain)

    def kill(self, ant: Ant, cause: str) -> None:
        """Mark an ant dead. Anything it carried falls onto its cell."""
        if not ant.alive:
            return
        if ant.carrying:
            self.world.add_food(ant.x, ant.y, ant.carrying)
            ant.carrying = 0
        ant.alive = False
        ant.task = Task.DEAD
        ant.death_cause = cause
        ant.path = None
        ant.path_goal = None
        self.deaths[cause] = self.deaths.get(cause, 0) + 1

    def end_of_tick(self) -> list[Ant]:
        """Age every living worker and apply starvation. Returns ants that died."""
        died: list[Ant] = []
        damage = self.cfg.starvation_damage
        for ant in self.workers:
            if not ant.alive:
                continue
            ant.age += 1
            if ant.energy <= 0.0:
                ant.health -= damage
                if ant.health <= 0.0:
                    self.kill(ant, "starvation")
                    died.append(ant)
        return died

    # ---------------------------------------------------------- statistics

    def living_count(self) -> int:
        """Number of workers still alive."""
        return sum(1 for ant in self.workers if ant.alive)

    def living_workers(self) -> list[Ant]:
        """Workers still alive, in id order."""
        return [ant for ant in self.workers if ant.alive]

    def population(self) -> int:
        """Living workers plus a living queen."""
        queen = 1 if self.queen is not None and self.queen.alive else 0
        return queen + sum(1 for ant in self.workers if ant.alive)

    def carried_total(self) -> int:
        """Food currently on ants' backs."""
        return sum(ant.carrying for ant in self.workers)

    def deaths_total(self) -> int:
        """All deaths so far, any cause."""
        return sum(self.deaths.values())

    def task_counts(self) -> dict[str, int]:
        """How many living workers are in each task state."""
        counts = {task.name: 0 for task in Task if task is not Task.DEAD}
        for ant in self.workers:
            if ant.alive:
                counts[ant.task.name] += 1
        return counts

    def average_energy(self) -> float:
        """Mean energy of living workers; zero when none are left."""
        energies = [ant.energy for ant in self.workers if ant.alive]
        return sum(energies) / len(energies) if energies else 0.0

    def average_trip_ticks(self) -> float:
        """Mean ticks per completed food delivery; zero before the first one."""
        return self.trip_ticks_total / self.trips_completed if self.trips_completed else 0.0

    # ------------------------------------------------------------ identity

    def fingerprint(self) -> bytes:
        """Every bit of colony state that affects the future, in a fixed order."""
        parts = [
            f"stored:{self.stored};collected:{self.collected_total};"
            f"trips:{self.trips_completed};tripticks:{self.trip_ticks_total};"
            f"deaths:{sorted(self.deaths.items())}"
        ]
        ants = [self.queen, *self.workers] if self.queen is not None else self.workers
        for a in ants:
            parts.append(
                f"{a.id}|{a.x},{a.y}|{a.energy!r}|{a.health!r}|{int(a.task)}|{a.age}|"
                f"{a.carrying}|{a.dx},{a.dy}|{a.memory}|"
                f"{a.path[0] if a.path else None}|{a.path_goal}|{a.path_index}|"
                f"{a.detour}|{a.trip_start}|{a.alive}"
            )
        return "\n".join(parts).encode() + self.visited.tobytes()

    def to_dict(self) -> dict[str, Any]:
        """Serialise for snapshots (visited mask is handled by the caller)."""
        return {
            "queen": self.queen.to_dict() if self.queen is not None else None,
            "workers": [ant.to_dict() for ant in self.workers],
            "stored": self.stored,
            "collected_total": self.collected_total,
            "deaths": dict(self.deaths),
            "trips_completed": self.trips_completed,
            "trip_ticks_total": self.trip_ticks_total,
        }

    def load_dict(self, data: dict[str, Any]) -> None:
        """Restore the state written by to_dict."""
        self.queen = Ant.from_dict(data["queen"]) if data["queen"] is not None else None
        self.workers = [Ant.from_dict(item) for item in data["workers"]]
        self.stored = data["stored"]
        self.collected_total = data["collected_total"]
        self.deaths = dict(data["deaths"])
        self.trips_completed = data["trips_completed"]
        self.trip_ticks_total = data["trip_ticks_total"]
