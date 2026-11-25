"""AUDIT of the predator model: classify every predation death, look for artifacts.

Why: three pre-registered runs (R2, R3, R4) were sealed unread because an independent
review found mechanism artifacts only after the run. From R5 on, the model must pass
this audit on seeds the experiment does not use (101+) BEFORE pre-registration
(ADR 0013 rev 6). Each line of the report is a known failure mode; the gate is that
none of them carries a meaningful share of deaths.

For every predation death it records, from the state at the START of the tick:
    near_nest     within 2 cells (Chebyshev) of the nest centre     (entrance massacre)
    stacked       the victim began the tick on its killer's cell    (stacked survivors)
    chain         the same predator also killed on the tick before  (eaten in single file)
    after_meal    the killer's previous kill was handling_ticks+1 ticks before (first
                  tick after eating)                                 (gate review R5, #5)
    closing_in    a soldier that began two steps from its killer, killed on an ordinary
                  tick                                               (gate review R5, #1)
    spawn_tick    the killer appeared this tick                     (unseen arrival)
    sprint_tick   the kill fell on a sprint tick
    unseen        the killer was beyond the victim's sight at tick start (scouts see farther)
    soldier       the victim was a soldier
and for the colony:
    frozen        longest run of ticks an awake, off-nest ant (any role) did not move
    frozen_ants   ants that stood still >= 300 ticks while awake and off the nest

Usage:
    uv run python scripts/audit_predation.py --config R5         # seeds 101-110
    uv run python scripts/audit_predation.py --config R5 --seeds 101 102 --ticks 3000
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))

from experiment_society_r4 import BASE, CONDITIONS

from antkingdom.config import SimulationConfig, load_config
from antkingdom.core.engine import Simulation
from antkingdom.core.protocols import ListEventSink
from antkingdom.entities import Role, Task

CONFIGS: dict[str, dict[str, Any]] = {
    # the candidate for R5 is filled in after pilot round 8
    "R5": {
        "enabled": True,
        "first_spawn": 500,
        "spawn_interval": 300,
        "max_predators": 2,
        "give_up_ticks": 50,
        "flee_avoid": True,
        "sprint_interval": 16,
        "satiety_kills": 10,
        "handling_ticks": 2,
        "soldier_hold": True,
        "chase_radius": 6,
        "predator_health": 30.0,
        "soldier_damage": 5.0,
        "alarm_cooldown": 30,
        "avoid_radius": 8,
    },
}
FLAGS = (
    "near_nest",
    "stacked",
    "chain",
    "after_meal",
    "closing_in",
    "spawn_tick",
    "sprint_tick",
    "unseen",
    "soldier",
)


def build(config: str, condition: str, seed: int) -> SimulationConfig:
    data = load_config(BASE).model_dump()
    data["seed"] = seed
    data["danger"].update(CONFIGS[config])
    for section, values in CONDITIONS[condition].items():
        data[section].update(values)
    return SimulationConfig.model_validate(data)


def audit_one(job: tuple[str, str, int, int]) -> dict[str, Any]:
    config, condition, seed, ticks = job
    events = ListEventSink(capacity=10**7)
    sim = Simulation(build(config, condition, seed), events=events)
    sight = sim.cfg.colony.perception_radius
    scout_sight = sim.cfg.roles.scout_perception_radius
    meal = sim.cfg.danger.handling_ticks + 1
    sprint = sim.cfg.danger.sprint_interval
    hx, hy = sim.colony.queen.x, sim.colony.queen.y
    counts = dict.fromkeys(FLAGS, 0)
    deaths = 0
    last_kill: dict[int, int] = {}
    spawned_at: dict[int, int] = {}
    still: dict[int, int] = {}
    longest = 0
    frozen_ants: set[int] = set()
    seen = 0
    while sim.tick < ticks and not sim.finished_reason:
        tick = sim.tick
        ants = {a.id: (a.x, a.y) for a in sim.colony.workers if a.alive}
        roles = {a.id: a.role for a in sim.colony.workers if a.alive}
        preds = dict(sim.pack.positions())
        sim.step()
        new = events.events[seen:]
        seen = len(events.events)
        for _, kind, data in new:
            if kind == "PREDATOR_SPAWNED":
                spawned_at[data["predator"]] = tick
        for _, kind, data in new:
            if kind != "ANT_DIED" or data["cause"] != "predation":
                continue
            deaths += 1
            killer, victim = data["predator"], data["ant"]
            vx, vy = ants[victim]
            k = preds.get(killer)
            seen_from = scout_sight if roles[victim] is Role.SCOUT else sight
            sprint_now = bool(sprint) and tick % sprint == 0
            flags = {
                "near_nest": max(abs(vx - hx), abs(vy - hy)) <= 2,
                "stacked": k == (vx, vy),
                "chain": last_kill.get(killer) == tick - 1,
                "after_meal": sim.cfg.danger.handling_ticks > 0
                and last_kill.get(killer) == tick - meal,
                "closing_in": roles[victim] is Role.SOLDIER
                and k is not None
                and abs(vx - k[0]) + abs(vy - k[1]) == 2
                and not sprint_now,
                "spawn_tick": spawned_at.get(killer) == tick,
                "sprint_tick": sprint_now,
                "unseen": k is None or max(abs(vx - k[0]), abs(vy - k[1])) > seen_from,
                "soldier": roles[victim] is Role.SOLDIER,
            }
            for name, hit in flags.items():
                counts[name] += hit
            last_kill[killer] = tick
        for a in sim.colony.workers:
            if not a.alive:
                continue
            awake = a.task is not Task.RESTING and not sim.world.is_nest(a.x, a.y)
            if awake and ants.get(a.id) == (a.x, a.y):
                still[a.id] = still.get(a.id, 0) + 1
                longest = max(longest, still[a.id])
                if still[a.id] >= 300:
                    frozen_ants.add(a.id)
            else:
                still[a.id] = 0
    return {
        "condition": condition,
        "seed": seed,
        "deaths": deaths,
        **counts,
        "frozen": longest,
        "frozen_ants": len(frozen_ants),
        "predators_left": sim.pack.left_total,
        "predators_full": sim.pack.full_total,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default="R5", choices=list(CONFIGS))
    parser.add_argument("--seeds", type=int, nargs="*", default=list(range(101, 111)))
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--out", default="runs/audit")
    args = parser.parse_args()
    if any(s <= 10 for s in args.seeds):
        raise SystemExit("seeds 1-10 belong to the experiment: audit on 101+ only")
    jobs = [(args.config, c, s, args.ticks) for c in CONDITIONS for s in args.seeds]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(audit_one, jobs))
    lines = [
        f"# Predation audit — config {args.config}, seeds {args.seeds[0]}-{args.seeds[-1]}, "
        f"{args.ticks:,} ticks",
        "",
        f"Settings: {CONFIGS[args.config]}",
        "",
        "Share of predation deaths with each flag (summed over seeds); frozen = longest run of",
        "ticks an awake, off-nest, non-soldier ant stood still (max over seeds).",
        "",
        "| condition | deaths | " + " | ".join(FLAGS) + " | frozen (max) | frozen ants >=300 |",
        "|---|---:|" + "---:|" * len(FLAGS) + "---:|---:|",
    ]
    for c in CONDITIONS:
        picked = [r for r in rows if r["condition"] == c]
        total = sum(r["deaths"] for r in picked)
        shares = [f"{sum(r[f] for r in picked) / total:.0%}" if total else "—" for f in FLAGS]
        lines.append(
            f"| {c} | {total} | " + " | ".join(shares) + f" | {max(r['frozen'] for r in picked)}"
            f" | {sum(r['frozen_ants'] for r in picked)} |"
        )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    text = "\n".join(lines) + "\n"
    (out / f"audit-{args.config}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
