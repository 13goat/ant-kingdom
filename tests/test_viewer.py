"""Viewer smoke tests, run without a real display (SDL dummy driver).

These check that the window opens, draws, and that every key binding reaches
the engine. Visual correctness is checked by a person — see TEST_REPORT.md.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from helpers import make_config

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from antkingdom.core.engine import Simulation  # noqa: E402
from antkingdom.render.viewer import Viewer  # noqa: E402


def _key(key: int) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))


def _viewer(tmp_path: Path, frames: int, **sim_kwargs: object) -> Viewer:
    sim = Simulation(make_config(engine={"check_invariants": False}), **sim_kwargs)  # type: ignore[arg-type]
    return Viewer(
        sim, save_path=tmp_path / "quick.json", max_frames=frames, screenshot=tmp_path / "shot.png"
    )


def test_viewer_runs_draws_and_advances_time(tmp_path: Path) -> None:
    viewer = _viewer(tmp_path, frames=30, explain_ants=[3])
    viewer.run()
    assert viewer.sim.tick > 0  # 60 TPS at 60 FPS: about one tick per frame
    assert (tmp_path / "shot.png").stat().st_size > 1000


def test_space_pauses_and_right_arrow_steps(tmp_path: Path) -> None:
    viewer = _viewer(tmp_path, frames=5)
    _key(pygame.K_SPACE)
    _key(pygame.K_RIGHT)
    _key(pygame.K_RIGHT)
    viewer.run()
    assert viewer.sim.paused
    assert viewer.sim.tick == 2  # only the two manual steps, nothing while paused


def test_plus_and_minus_change_speed(tmp_path: Path) -> None:
    viewer = _viewer(tmp_path, frames=2)
    _key(pygame.K_SPACE)  # pause so speed is the only thing that changes
    _key(pygame.K_PLUS)
    _key(pygame.K_PLUS)
    _key(pygame.K_MINUS)
    viewer.run()
    assert viewer.sim.speed == 2.0


def test_s_saves_and_l_restores(tmp_path: Path) -> None:
    viewer = _viewer(tmp_path, frames=3)
    _key(pygame.K_SPACE)
    for _ in range(10):
        _key(pygame.K_RIGHT)
    _key(pygame.K_s)
    for _ in range(5):
        _key(pygame.K_RIGHT)
    _key(pygame.K_l)
    viewer.run()
    assert (tmp_path / "quick.json").is_file()
    assert viewer.sim.tick == 10  # back to the saved tick
    assert viewer.sim.paused  # pause state survives a load


def test_escape_quits_immediately(tmp_path: Path) -> None:
    viewer = _viewer(tmp_path, frames=1000)
    _key(pygame.K_ESCAPE)
    viewer.run()
    assert viewer.sim.tick <= 1


def test_load_without_a_save_reports_instead_of_crashing(tmp_path: Path) -> None:
    viewer = _viewer(tmp_path, frames=2)
    _key(pygame.K_l)
    viewer.run()
    assert "load failed" in viewer.message


def test_tick_rate_follows_wall_time_not_frame_count(tmp_path: Path) -> None:
    """Review finding 6: slow frames used to slow the simulation down."""
    viewer = _viewer(tmp_path, frames=1)
    start = viewer.sim.tick
    viewer._advance(0.5, fps=60)  # one slow half-second frame at target 60 TPS
    assert viewer.sim.tick - start == 30
    pygame.quit()


def test_p_toggles_the_trail_overlay(tmp_path: Path) -> None:
    sim = Simulation(make_config(pheromone={"enabled": True}, engine={"check_invariants": False}))
    viewer = Viewer(sim, save_path=tmp_path / "q.json", max_frames=40)
    assert viewer.show_trail
    _key(pygame.K_p)
    viewer.run()
    assert not viewer.show_trail
    assert sim.world.trail_total() >= 0.0


def test_every_drawn_colour_is_explained_in_the_legend() -> None:
    """The legend must never drift from what is actually drawn."""
    from antkingdom.render import viewer as v

    legend = {item.colour for _, items in v.LEGEND for item in items}
    legend |= {item.colour_to for _, items in v.LEGEND for item in items if item.colour_to}
    drawn = {v.FLOOR, v.WALL, v.NEST, v.QUEEN, v.CARRYING, v.HIGHLIGHT}
    drawn |= {v.SCOUT_COLOUR, v.SOLDIER_COLOUR, v.PREDATOR_FILL, v.PREDATOR_EDGE}
    drawn |= set(v.TASK_COLOURS.values())
    drawn |= {v._rgb(v.FOOD_HIGH), v._rgb(v.TRAIL)}
    assert drawn <= legend, f"colours drawn but not in the legend: {drawn - legend}"


def test_h_toggles_the_legend(tmp_path: Path) -> None:
    viewer = _viewer(tmp_path, frames=3)
    assert viewer.show_legend
    _key(pygame.K_h)
    viewer.run()
    assert not viewer.show_legend


def test_any_role_with_any_task_can_be_drawn(tmp_path: Path) -> None:
    """Regression: a worker the queen had just converted from soldier kept task GUARDING,
    and the viewer crashed with KeyError (reported by the owner, v1.2.0)."""
    from antkingdom.entities import Role, Task

    viewer = _viewer(tmp_path, frames=1)
    ants = viewer.sim.colony.workers
    combos = [
        (role, task)
        for role in (Role.WORKER, Role.SCOUT, Role.SOLDIER)
        for task in Task
        if task is not Task.DEAD
    ]
    for ant, (role, task) in zip(ants, combos, strict=False):
        ant.role, ant.task = role, task
    viewer._draw()  # must not raise
    pygame.quit()
