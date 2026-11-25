"""The pygame-ce viewer: draws the simulation and turns keys into engine calls.

Frame rate and tick rate are independent. Each frame, an accumulator adds
`target_tps * speed * seconds_since_last_frame` ticks and runs the whole ticks
it has saved up, then draws once. Because it is driven by measured wall time,
a frame that draws slowly does not slow the simulation's rate. A stall longer
than MAX_FRAME_SECONDS is capped, so the simulation never tries to "catch up"
thousands of ticks in one frame after, say, the window was dragged.

Keys:
    Space        pause / resume
    Right arrow  advance one tick (works while paused)
    + / -        double / halve speed
    S / L        save / load a snapshot
    P            show / hide the pheromone trail overlay
    H            show / hide the colour legend
    Esc          quit
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pygame

from antkingdom.core.engine import Simulation
from antkingdom.entities import Ant, Role, Task
from antkingdom.eventlog import FanOutEventSink
from antkingdom.persistence import load_snapshot, save_snapshot
from antkingdom.world import TileType

# --------------------------------------------------------------- palette
FLOOR = (34, 30, 26)
WALL = (92, 88, 82)
NEST = (88, 58, 110)
FOOD_LOW = np.array([40, 70, 35], dtype=np.float32)
FOOD_HIGH = np.array([120, 220, 90], dtype=np.float32)
QUEEN = (235, 90, 200)
TASK_COLOURS: dict[Task, tuple[int, int, int]] = {
    Task.EXPLORING: (215, 215, 210),
    Task.GOING_TO_FOOD: (110, 200, 230),
    Task.RETURNING: (215, 215, 210),
    Task.RESTING: (110, 130, 230),
}
CARRYING = (255, 190, 40)  # any ant with food is drawn in this colour, larger
HIGHLIGHT = (255, 240, 80)  # yellow frame: red is reserved for combat
SCOUT_COLOUR = (200, 140, 255)
SOLDIER_COLOUR = (235, 60, 60)
PREDATOR_FILL = (25, 10, 10)
PREDATOR_EDGE = (255, 60, 60)
PANEL_BG = (22, 20, 17)
TEXT = (230, 226, 218)
MUTED = (150, 144, 134)
ACCENT = (224, 139, 77)
SWATCH_EDGE = (110, 104, 94)

TRAIL = np.array([70, 150, 255], dtype=np.float32)  # pheromone overlay tint

MAX_FRAME_SECONDS = 0.25
# ASCII only: the default pygame font has no arrow glyphs.
KEY_HELP = ("Space pause   Right step   +/- speed", "S save  L load  P trail  H legend  Esc")


@dataclass(frozen=True)
class LegendItem:
    """One row of the colour legend.

    shape: how the swatch is drawn — "cell" (a map tile), "ramp" (a gradient
    from `colour` to `colour_to`), "small" / "big" (an ant), "frame" (outline),
    "queen" (a larger square).
    """

    label: str
    colour: tuple[int, int, int]
    shape: str = "cell"
    colour_to: tuple[int, int, int] | None = None


def _rgb(array: np.ndarray) -> tuple[int, int, int]:
    return (int(array[0]), int(array[1]), int(array[2]))


# The single source of truth for what every colour means. tests/test_viewer.py
# checks that every colour the map and ants are drawn with appears here.
LEGEND: tuple[tuple[str, tuple[LegendItem, ...]], ...] = (
    (
        "Map",
        (
            LegendItem("floor", FLOOR),
            LegendItem("wall", WALL),
            LegendItem("nest", NEST),
            LegendItem("food (brighter = more)", _rgb(FOOD_LOW), "ramp", _rgb(FOOD_HIGH)),
            LegendItem("pheromone trail", FLOOR, "ramp", _rgb(TRAIL)),
            LegendItem("  (brighter = nearer food)", PANEL_BG, "none"),
        ),
    ),
    (
        "Ants",
        (
            LegendItem("queen", QUEEN, "queen"),
            LegendItem("exploring / going home", TASK_COLOURS[Task.EXPLORING], "small"),
            LegendItem("going to food", TASK_COLOURS[Task.GOING_TO_FOOD], "small"),
            LegendItem("resting", TASK_COLOURS[Task.RESTING], "small"),
            LegendItem("carrying food", CARRYING, "big"),
            LegendItem("scout", SCOUT_COLOUR, "small"),
            LegendItem("soldier", SOLDIER_COLOUR, "small"),
            LegendItem("ant being explained", HIGHLIGHT, "frame"),
        ),
    ),
    (
        "Danger",
        (LegendItem("predator", PREDATOR_FILL, "predator", PREDATOR_EDGE),),
    ),
)


class _PanelLog:
    """Keeps the most recent notable events and decisions for the side panel."""

    def __init__(self) -> None:
        self.events: deque[str] = deque(maxlen=7)
        self.decisions: dict[int, dict[str, Any]] = {}

    def emit(self, tick: int, kind: str, data: dict[str, Any]) -> None:
        if kind == "DECISION":
            self.decisions[data["ant"]] = {"tick": tick, **data}
            return
        text = _describe(kind, data)
        if text is not None:
            self.events.appendleft(f"{tick:>6}  {text}")


def _describe(kind: str, data: dict[str, Any]) -> str | None:
    """A short panel line for the events worth showing; None for the rest."""
    if kind == "SIGNAL_ACTED":
        # Short enough for the panel: "ant 174 heard 129 -> (72, 92)"
        goal = tuple(data["goal"]) if data["goal"] else data["kind"]
        return f"ant {data['receiver']} heard {data['sender']} -> {goal}"
    if kind == "FOOD_SOURCE_DISCOVERED":
        return f"source {data['source']} found by ant {data['ant']}"
    if kind == "ANT_DIED":
        return f"ant {data['ant']} died ({data['cause']})"
    if kind == "PREDATOR_SPAWNED":
        return f"predator {data['predator']} appeared"
    if kind == "PREDATOR_KILLED":
        return f"predator {data['predator']} killed by ant {data['by']}"
    if kind == "PREDATOR_LEFT":
        if data.get("reason") == "full":
            return f"predator {data['predator']} is full ({data['kills']} caught) and left"
        return f"predator {data['predator']} gave up and left"
    if kind == "QUEEN_PRIORITY" and data["changed"]:
        return f"queen: {data['priority']}"
    if kind == "COLONY_COLLAPSED":
        return f"COLONY COLLAPSED: {data['reason']}"
    return None


class Viewer:
    """Owns the window and drives a Simulation in real time."""

    def __init__(
        self,
        sim: Simulation,
        save_path: Path,
        max_frames: int = 0,
        screenshot: Path | None = None,
    ) -> None:
        """Create the window.

        Args:
            sim: the simulation to show.
            save_path: file used by the S and L keys.
            max_frames: stop after this many frames (0 = run until closed). For smoke tests.
            screenshot: if set, save the last frame to this PNG before closing.
        """
        self.screenshot = screenshot
        self.save_path = save_path
        self.max_frames = max_frames
        self.message = "ready"
        self._panel_log = _PanelLog()
        self._accumulator = 0.0
        self._tick_times: deque[tuple[float, int]] = deque(maxlen=120)
        self.show_trail = True
        self.show_legend = True

        pygame.init()
        pygame.display.set_caption("Ant Kingdom AI Sandbox")
        self._attach(sim)
        self.font = pygame.font.Font(None, 20)
        self.font_big = pygame.font.Font(None, 26)
        self.clock = pygame.time.Clock()

    # ------------------------------------------------------------ set-up

    def _attach(self, sim: Simulation) -> None:
        """Start showing `sim` (also used after loading a snapshot)."""
        self.sim = sim
        sim.events = FanOutEventSink(sim.events, self._panel_log)
        cfg = sim.cfg.render
        self.cell = cfg.cell_size
        self.map_w = sim.world.width * self.cell
        self.map_h = sim.world.height * self.cell
        self.panel_w = cfg.panel_width
        self.legend_w = cfg.legend_width
        size = (self.map_w + self.panel_w + self.legend_w, max(self.map_h, 560))
        if pygame.display.get_surface() is None or pygame.display.get_surface().get_size() != size:
            self.screen = pygame.display.set_mode(size)
        else:
            self.screen = pygame.display.get_surface()
        self.explained = list(sim.explained_ants)
        self._tick_times.clear()
        self._accumulator = 0.0

    # --------------------------------------------------------------- loop

    def run(self) -> None:
        """Run until the window is closed, Esc is pressed, or max_frames is reached."""
        fps = self.sim.cfg.render.fps
        frames = 0
        running = True
        seconds = 1.0 / fps
        while running:
            running = self._handle_events()
            self._advance(min(seconds, MAX_FRAME_SECONDS), fps)
            self._draw()
            pygame.display.flip()
            seconds = self.clock.tick(fps) / 1000.0
            frames += 1
            if self.max_frames and frames >= self.max_frames:
                running = False
        if self.screenshot is not None:
            self.screenshot.parent.mkdir(parents=True, exist_ok=True)
            pygame.image.save(self.screen, str(self.screenshot))
        pygame.quit()

    def _handle_events(self) -> bool:
        """Process input. Returns False when the user wants to quit."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type != pygame.KEYDOWN:
                continue
            key = event.key
            if key == pygame.K_ESCAPE:
                return False
            if key == pygame.K_SPACE:
                self.sim.toggle_pause()
                self.message = "paused" if self.sim.paused else "running"
            elif key == pygame.K_RIGHT:
                self.sim.step()
                self._record_ticks(1)
                self.message = f"stepped to tick {self.sim.tick}"
            elif key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.sim.faster()
                self.message = f"speed x{self.sim.speed:g}"
            elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.sim.slower()
                self.message = f"speed x{self.sim.speed:g}"
            elif key == pygame.K_s:
                self._save()
            elif key == pygame.K_h:
                self.show_legend = not self.show_legend
                self.message = f"legend {'on' if self.show_legend else 'off'}"
            elif key == pygame.K_p:
                self.show_trail = not self.show_trail
                self.message = f"trail overlay {'on' if self.show_trail else 'off'}"
            elif key == pygame.K_l:
                self._load()
        return True

    def _advance(self, seconds: float, fps: int) -> None:
        """Run however many whole ticks `seconds` of wall time has earned."""
        sim = self.sim
        if sim.paused or sim.finished:
            self._accumulator = 0.0
            return
        target = sim.cfg.engine.target_tps
        if target <= 0:
            # "unlimited": run in bursts that still leave time to draw.
            budget_end = time.perf_counter() + 0.6 / fps
            ran = 0
            while time.perf_counter() < budget_end and not sim.finished:
                sim.step()
                ran += 1
            self._record_ticks(ran)
            return
        self._accumulator += target * sim.speed * seconds
        whole = int(self._accumulator)
        if whole:
            self._accumulator -= whole
            self._record_ticks(sim.run(whole))

    def _record_ticks(self, count: int) -> None:
        if count:
            self._tick_times.append((time.perf_counter(), count))

    def _measured_tps(self) -> float:
        """Ticks per second over roughly the last second of wall time."""
        if not self._tick_times:
            return 0.0
        now = time.perf_counter()
        recent = [(t, n) for t, n in self._tick_times if now - t <= 1.0]
        if len(recent) < 2:
            return 0.0
        # Ticks recorded at the first timestamp happened before the span began.
        span = now - recent[0][0]
        return sum(n for _, n in recent[1:]) / span if span > 0 else 0.0

    # -------------------------------------------------------- persistence

    def _save(self) -> None:
        try:
            path = save_snapshot(self.sim, self.save_path)
            self.message = f"saved tick {self.sim.tick} -> {path.name}"
        except OSError as exc:
            self.message = f"save failed: {exc}"

    def _load(self) -> None:
        try:
            sim = load_snapshot(
                self.save_path, metrics=self.sim.metrics, explain_ants=self.explained
            )
        except (OSError, ValueError) as exc:
            self.message = f"load failed: {exc}"
            return
        speed, paused = self.sim.speed, self.sim.paused
        self._attach(sim)
        while sim.speed < speed:
            sim.faster()
        while sim.speed > speed:
            sim.slower()
        if paused:
            sim.pause()
        self.message = f"loaded tick {sim.tick} from {self.save_path.name}"

    # ------------------------------------------------------------ drawing

    def _draw(self) -> None:
        self.screen.fill(PANEL_BG)
        self._draw_map()
        self._draw_ants()
        self._draw_panel()
        if self.show_legend and self.legend_w:
            self._draw_legend()

    def _draw_legend(self) -> None:
        """The colour key, in its own column to the right of the panel."""
        screen = self.screen
        x0 = self.map_w + self.panel_w
        pygame.draw.line(screen, (60, 55, 48), (x0, 0), (x0, screen.get_height()), 1)
        x = x0 + 12
        y = 14
        screen.blit(self.font_big.render("Legend", True, ACCENT), (x, y))
        y += 30
        for title, items in LEGEND:
            screen.blit(self.font.render(title, True, TEXT), (x, y))
            y += 20
            for item in items:
                self._swatch(item, x, y + 2)
                screen.blit(self.font.render(item.label, True, MUTED), (x + 24, y))
                y += 19
            y += 10

    def _swatch(self, item: LegendItem, x: int, y: int) -> None:
        """Draw one legend swatch the way that thing looks on the map."""
        screen, size = self.screen, 14
        if item.shape == "none":
            return
        if item.shape == "cell":
            pygame.draw.rect(screen, item.colour, (x, y, size, size))
        elif item.shape == "ramp" and item.colour_to is not None:
            for i in range(size):
                t = i / (size - 1)
                colour = tuple(
                    int(a + (b - a) * t) for a, b in zip(item.colour, item.colour_to, strict=True)
                )
                pygame.draw.line(screen, colour, (x + i, y), (x + i, y + size - 1))
        elif item.shape == "small":
            pygame.draw.rect(screen, FLOOR, (x, y, size, size))
            pygame.draw.rect(screen, item.colour, (x + 4, y + 4, 6, 6))
        elif item.shape == "big":
            pygame.draw.rect(screen, FLOOR, (x, y, size, size))
            pygame.draw.rect(screen, item.colour, (x + 2, y + 2, 10, 10))
        elif item.shape == "frame":
            pygame.draw.rect(screen, FLOOR, (x, y, size, size))
            pygame.draw.rect(screen, item.colour, (x, y, size, size), 2)
        elif item.shape == "queen":
            pygame.draw.rect(screen, NEST, (x, y, size, size))
            pygame.draw.rect(screen, item.colour, (x + 2, y + 2, 10, 10))
        elif item.shape == "predator" and item.colour_to is not None:
            pygame.draw.rect(screen, item.colour, (x, y, size, size))
            pygame.draw.rect(screen, item.colour_to, (x, y, size, size), 2)
        if item.shape != "frame":
            # thin outline so dark swatches (floor) stay visible on the dark panel
            pygame.draw.rect(screen, SWATCH_EDGE, (x - 1, y - 1, size + 2, size + 2), 1)

    def _draw_map(self) -> None:
        """Terrain and food in one vectorised pass, scaled up to cell size."""
        world = self.sim.world
        rgb = np.empty((world.height, world.width, 3), dtype=np.uint8)
        rgb[:] = FLOOR
        rgb[world.terrain == TileType.OBSTACLE] = WALL
        rgb[world.terrain == TileType.NEST] = NEST
        food = world.food
        has_food = food > 0
        if has_food.any():
            level = np.clip(food[has_food] / 20.0, 0.0, 1.0)[:, None]
            rgb[has_food] = (FOOD_LOW + (FOOD_HIGH - FOOD_LOW) * level).astype(np.uint8)
        if self.show_trail and self.sim.cfg.pheromone.enabled:
            # Blend towards blue by trail strength; full tint at the deposit level.
            strength = np.clip(world.trail / self.sim.cfg.pheromone.deposit, 0.0, 1.0)[..., None]
            blended = rgb.astype(np.float32) * (1.0 - 0.7 * strength) + TRAIL * 0.7 * strength
            rgb = blended.astype(np.uint8)
        # surfarray expects [x, y], our arrays are [y, x] (ADR 0001)
        surface = pygame.surfarray.make_surface(rgb.swapaxes(0, 1))
        self.screen.blit(pygame.transform.scale(surface, (self.map_w, self.map_h)), (0, 0))

    def _draw_ants(self) -> None:
        c = self.cell
        draw = pygame.draw.rect
        screen = self.screen
        small = max(2, c - 3)
        big = max(3, c - 1)
        for ant in self.sim.colony.workers:
            if not ant.alive:
                continue
            if ant.carrying:
                size, colour = big, CARRYING
            elif ant.role is Role.SCOUT:
                size, colour = small, SCOUT_COLOUR
            elif ant.role is Role.SOLDIER:
                size, colour = small, SOLDIER_COLOUR
            else:
                # .get: an ant whose role the queen just changed can carry its old task for a
                # frame (e.g. a former soldier still GUARDING); never crash the viewer on it.
                size, colour = small, TASK_COLOURS.get(ant.task, TASK_COLOURS[Task.EXPLORING])
            off = (c - size) // 2
            draw(screen, colour, (ant.x * c + off, ant.y * c + off, size, size))
        for ant_id in self.explained:
            ant = self._ant(ant_id)
            if ant is not None and ant.alive:
                pygame.draw.rect(screen, HIGHLIGHT, (ant.x * c - 2, ant.y * c - 2, c + 4, c + 4), 2)
        queen = self.sim.colony.queen
        if queen is not None and queen.alive:
            draw(screen, QUEEN, (queen.x * c - 1, queen.y * c - 1, c + 2, c + 2))
        for _, (px, py) in self.sim.pack.positions():
            rect = (px * c - 2, py * c - 2, c + 4, c + 4)
            draw(screen, PREDATOR_FILL, rect)
            pygame.draw.rect(screen, PREDATOR_EDGE, rect, 2)

    def _ant(self, ant_id: int) -> Ant | None:
        workers = self.sim.colony.workers
        index = ant_id - 1
        return workers[index] if 0 <= index < len(workers) else None

    def _draw_panel(self) -> None:
        sim = self.sim
        colony = sim.colony
        x0 = self.map_w + 14
        y = 12

        def line(text: str, colour: tuple[int, int, int] = TEXT, big: bool = False) -> None:
            nonlocal y
            font = self.font_big if big else self.font
            self.screen.blit(font.render(text, True, colour), (x0, y))
            y += 24 if big else 18

        line("Ant Kingdom", ACCENT, big=True)
        state = "COLLAPSED" if sim.finished else ("PAUSED" if sim.paused else "running")
        line(f"{state} · speed x{sim.speed:g} · {sim.cfg.colony.pathfinding}", MUTED)
        y += 6
        line(f"Tick            {sim.tick:>8}")
        line(f"Population      {colony.population():>8}")
        line(f"Stored food     {colony.stored:>8}")
        line(f"Food in world   {sim.world.food_total():>8}")
        line(f"Deaths          {colony.deaths_total():>8}")
        line(f"TPS             {self._measured_tps():>8.0f}")
        line(f"Avg trip ticks  {colony.average_trip_ticks():>8.1f}")
        line(f"Sources found   {len(sim.discoveries):>4}/{len(sim.world.food_sources)}")
        if sim.cfg.pheromone.enabled:
            line(f"Trail total     {sim.world.trail_total():>8.1f}")
        if sim.cfg.signals.enabled:
            line(f"Signals  sent {sim.bus.sent_total:>5} acted {sim.signals_acted:>5}")
        if sim.cfg.danger.enabled:
            line(
                f"Predators {len(sim.pack.alive()):>2} alive {sim.pack.killed_total:>3} "
                f"killed {sim.pack.left_total:>3} left",
                PREDATOR_EDGE,
            )
        if sim.cfg.queen.enabled:
            line(f"Queen priority  {sim.priority:>8}", QUEEN)
        if sim.cfg.roles.scout_ratio or sim.cfg.roles.soldier_ratio or sim.cfg.queen.enabled:
            roles = colony.role_counts()
            line(f"Roles  W {roles['WORKER']}  Sc {roles['SCOUT']}  So {roles['SOLDIER']}", MUTED)
        y += 8
        line("Active tasks", ACCENT)
        for name, count in colony.task_counts().items():
            line(f"  {name.lower():<14}{count:>6}", MUTED)
        line(f"  carrying food {colony.carried_total():>6}", CARRYING)
        y += 8

        if self.explained:
            ant_id = self.explained[0]
            line(f"Ant {ant_id} — why", HIGHLIGHT)
            record = self._panel_log.decisions.get(ant_id)
            if record is None:
                line("  (no decision yet)", MUTED)
            else:
                line(f"  t{record['tick']} {record['action']} -> {record['next_task']}", TEXT)
                for reason in record["reasons"][:4]:
                    line(f"  · {reason[:40]}", MUTED)
            y += 8

        line("Events", ACCENT)
        # Stop before the key help at the bottom; the panel grows as features turn on.
        floor = self.screen.get_height() - 70
        for entry in list(self._panel_log.events)[:6]:
            if y + 18 > floor:
                break
            line(f" {entry[:44]}", MUTED)

        bottom = self.screen.get_height()
        for offset, text in ((60, KEY_HELP[0]), (42, KEY_HELP[1])):
            self.screen.blit(self.font.render(text, True, MUTED), (x0, bottom - offset))
        self.screen.blit(self.font.render(self.message[:44], True, ACCENT), (x0, bottom - 22))
