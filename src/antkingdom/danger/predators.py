"""The predator pack (ADR 0013).

Order inside one tick (the engine's PREDATORS phase, after ACT):

    1. spawn   on the spawn schedule, at a random walkable edge cell
    2. move    chase the nearest ant within chase_radius, else wander; every
               sprint_interval ticks, a second step (ADR 0013 rev 4)
    3. kill    an ant sharing a predator's cell dies (lowest id first, one per predator)
    4. leave   a predator that has caught satiety_kills ants is full and leaves;
               one that has caught nothing for give_up_ticks gives up and leaves
               (ADR 0013 rev 2: without it, a predator could besiege the nest forever)

Rules that keep the experiment clean:
- Predators never step onto nest tiles: the nest is a safe burrow.
- Every predator draws exactly two random numbers per move, chasing or not,
  so the random stream's position does not depend on where ants happen to be.
- Nothing here runs, and nothing is drawn, while danger is disabled.
"""

from __future__ import annotations

from typing import Any

from numpy.random import Generator

from antkingdom.config.models import DangerConfig
from antkingdom.entities.ant import Ant, Cell
from antkingdom.entities.predator import Predator
from antkingdom.pathfinding.astar import NEIGHBOURS
from antkingdom.world.grid import World


class PredatorPack:
    """Owns every predator in one simulation."""

    def __init__(self, cfg: DangerConfig, world: World) -> None:
        """Bind to a world. No predators exist until the first spawn."""
        self.cfg = cfg
        self.world = world
        self.predators: list[Predator] = []
        self.next_id = 1
        self.killed_total = 0  # predators killed by soldiers
        self.left_total = 0  # predators that left: gave up or full
        self.full_total = 0  # of those, the ones that left because they were full
        self.last_seen_tick: int | None = None  # last tick any ant saw a predator
        self._edges = self._edge_cells()

    # ------------------------------------------------------------- queries

    def alive(self) -> list[Predator]:
        """Living predators in id order."""
        return [p for p in self.predators if p.alive]

    def positions(self) -> list[tuple[int, Cell]]:
        """(id, cell) of every living predator."""
        return [(p.id, (p.x, p.y)) for p in self.predators if p.alive]

    def adjacent_to(self, x: int, y: int) -> Predator | None:
        """A living predator on or next to (x, y): lowest id wins."""
        for p in self.predators:
            if p.alive and abs(p.x - x) + abs(p.y - y) <= 1:
                return p
        return None

    def _walkable(self, x: int, y: int) -> bool:
        return self.world.is_walkable(x, y) and not self.world.is_nest(x, y)

    def _edge_cells(self) -> list[Cell]:
        w, h = self.world.width, self.world.height
        cells = {(x, 0) for x in range(w)} | {(x, h - 1) for x in range(w)}
        cells |= {(0, y) for y in range(h)} | {(w - 1, y) for y in range(h)}
        return sorted((c for c in cells if self._walkable(*c)), key=lambda c: (c[1], c[0]))

    # ----------------------------------------------------------- the phase

    def spawn_if_due(self, tick: int, gen: Generator) -> Predator | None:
        """Spawn one predator if the schedule says so and there is room."""
        cfg = self.cfg
        if tick < cfg.first_spawn or (tick - cfg.first_spawn) % cfg.spawn_interval:
            return None
        if len(self.alive()) >= cfg.max_predators or not self._edges:
            return None
        x, y = self._edges[int(gen.integers(len(self._edges)))]
        predator = Predator(id=self.next_id, x=x, y=y, health=cfg.predator_health)
        if cfg.handling_ticks:
            predator.busy = 1  # rev 6: the spawn tick is spent entering the map
        self.next_id += 1
        self.predators.append(predator)
        return predator

    def move(self, ants: list[Ant], gen: Generator, tick: int = 0) -> None:
        """Every living predator steps: chase if prey is near, else wander.

        On sprint ticks (every sprint_interval ticks) each takes two steps. Which
        ticks sprint depends on the tick alone, and every step draws exactly two
        numbers, so within a tick the draws never depend on where ants are (how
        many predators are alive does: kills, satiety and give-up remove them).

        With the rev 3-5 model on (flee_avoid or sprints), a predator standing on
        catchable prey holds its ground for the rest of the tick (rev 5): before,
        a sprint's second step walked off the ant the first step had reached.
        """
        radius = self.cfg.chase_radius
        sprint = self.cfg.sprint_interval
        steps = 2 if sprint and tick % sprint == 0 else 1
        hold = self.cfg.flee_avoid or bool(sprint)
        for p in self.predators:
            if not p.alive:
                continue
            for _ in range(steps):
                self._step(p, ants, radius, gen, hold)

    def _step(self, p: Predator, ants: list[Ant], radius: int, gen: Generator, hold: bool) -> None:
        keep_roll, turn_roll = gen.random(), gen.random()  # always two draws
        if p.busy:
            return  # eating or just arrived (rev 6)
        if hold and any(
            a.alive and (a.x, a.y) == (p.x, p.y) and not self.world.is_nest(a.x, a.y) for a in ants
        ):
            return  # already on prey: stay and catch it
        prey = self._nearest_prey(p, ants, radius)
        target = self._chase_step(p, prey) if prey is not None else None
        if target is None:
            target = self._wander_step(p, keep_roll, turn_roll)
        if target is not None:
            p.dx, p.dy = target[0] - p.x, target[1] - p.y
            p.x, p.y = target

    def _nearest_prey(self, p: Predator, ants: list[Ant], radius: int) -> Ant | None:
        best: tuple[int, int] | None = None
        prey: Ant | None = None
        for ant in ants:
            if not ant.alive or self.world.is_nest(ant.x, ant.y):
                continue
            if max(abs(ant.x - p.x), abs(ant.y - p.y)) > radius:
                continue
            key = (abs(ant.x - p.x) + abs(ant.y - p.y), ant.id)
            if best is None or key < best:
                best, prey = key, ant
        return prey

    def _chase_step(self, p: Predator, prey: Ant) -> Cell | None:
        """The neighbour that most reduces distance to the prey; None if none does."""
        best_distance = abs(prey.x - p.x) + abs(prey.y - p.y)
        best: Cell | None = None
        for dx, dy in NEIGHBOURS:
            nx, ny = p.x + dx, p.y + dy
            if not self._walkable(nx, ny):
                continue
            distance = abs(prey.x - nx) + abs(prey.y - ny)
            if distance < best_distance:
                best_distance, best = distance, (nx, ny)
        return best

    def _wander_step(self, p: Predator, keep_roll: float, turn_roll: float) -> Cell | None:
        forward = (p.x + p.dx, p.y + p.dy)
        if keep_roll < 0.8 and self._walkable(*forward):
            return forward
        options = [
            (p.x + dx, p.y + dy) for dx, dy in NEIGHBOURS if self._walkable(p.x + dx, p.y + dy)
        ]
        if not options:
            return None
        return options[min(int(turn_roll * len(options)), len(options) - 1)]

    def victims(self, ants: list[Ant]) -> list[tuple[Predator, Ant]]:
        """Which ant each predator catches this tick (lowest id on its cell)."""
        caught: list[tuple[Predator, Ant]] = []
        taken: set[int] = set()
        for p in self.predators:
            if not p.alive or p.busy:
                continue
            for ant in ants:  # id order
                if ant.alive and ant.id not in taken and (ant.x, ant.y) == (p.x, p.y):
                    caught.append((p, ant))
                    taken.add(ant.id)
                    p.kills += 1
                    p.idle_ticks = 0
                    if self.cfg.handling_ticks:
                        # Busy for the next handling_ticks ticks (tick_busy runs at the
                        # start of each PREDATORS phase, so +1 covers this one).
                        p.busy = self.cfg.handling_ticks + 1
                    break
        return caught

    def tick_busy(self) -> None:
        """Start of the PREDATORS phase: one tick less of eating or entering."""
        for p in self.predators:
            if p.alive and p.busy:
                p.busy -= 1

    def sate(self) -> list[Predator]:
        """Predators that have caught satiety_kills ants are full and leave.

        Run after kills, before give_up. No random numbers. Nothing when satiety_kills is 0.
        """
        full = self.cfg.satiety_kills
        if not full:
            return []
        gone = [p for p in self.predators if p.alive and p.kills >= full]
        for p in gone:
            p.alive = False
            p.left = True
            self.left_total += 1
            self.full_total += 1
        return gone

    def give_up(self) -> list[Predator]:
        """Age every predator's hunt by one tick; those idle for give_up_ticks leave.

        Uses no random numbers. Does nothing when give_up_ticks is 0 (v1.2.0).
        """
        limit = self.cfg.give_up_ticks
        if not limit:
            return []
        gone: list[Predator] = []
        for p in self.predators:
            if not p.alive:
                continue
            p.idle_ticks += 1
            if p.idle_ticks >= limit:
                p.alive = False
                p.left = True
                self.left_total += 1
                gone.append(p)
        return gone

    def wound(self, p: Predator, damage: float) -> bool:
        """Apply soldier damage. Returns True if this blow killed it."""
        if not p.alive:
            return False
        p.health -= damage
        if p.health <= 0:
            p.alive = False
            self.killed_total += 1
            return True
        return False

    # ------------------------------------------------------------ identity

    def fingerprint(self) -> bytes:
        """Everything about the pack that affects the future."""
        parts = [f"next:{self.next_id};killed:{self.killed_total};seen:{self.last_seen_tick}"]
        parts += [
            f"{p.id}|{p.x},{p.y}|{p.health!r}|{p.dx},{p.dy}|{p.alive}|{p.kills}"
            for p in self.predators
        ]
        if self.cfg.give_up_ticks:  # rev 2 state; absent when off so v1.2.0 hashes hold
            parts.append(f"left:{self.left_total}")
            parts += [f"{p.id}|idle:{p.idle_ticks}|left:{p.left}" for p in self.predators]
        if self.cfg.handling_ticks:  # rev 6 state, likewise only when used
            parts += [f"{p.id}|busy:{p.busy}" for p in self.predators]
        if self.cfg.satiety_kills:  # rev 4 state, likewise only when used
            parts.append(f"full:{self.full_total};left:{self.left_total}")
            parts += [f"{p.id}|left:{p.left}" for p in self.predators]
        return "\n".join(parts).encode()

    def to_dict(self) -> dict[str, Any]:
        """Snapshot form."""
        return {
            "predators": [p.to_dict() for p in self.predators],
            "next_id": self.next_id,
            "killed_total": self.killed_total,
            "left_total": self.left_total,
            "full_total": self.full_total,
            "last_seen_tick": self.last_seen_tick,
        }

    def load_dict(self, data: dict[str, Any]) -> None:
        """Restore from to_dict."""
        self.predators = [Predator.from_dict(item) for item in data["predators"]]
        self.next_id = data["next_id"]
        self.killed_total = data["killed_total"]
        self.left_total = data.get("left_total", 0)  # absent in v1.2.0 snapshots
        self.full_total = data.get("full_total", 0)  # absent before rev 4
        self.last_seen_tick = data["last_seen_tick"]
