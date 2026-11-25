"""PILOT for the v1.2.2 society re-run — calibrates predator lethality. EXPLORATORY.

Why: in v1.2.0 the predators were so lethal that 160-196 of 200 ants died in every
condition and "deaths by predation" hit a ceiling (REPORT section 16). Before a new
pre-registration, this pilot tries a few predator settings on seeds that the real
experiment will NOT use (101-105), and picks one where:

    * most colonies survive to tick 10,000 (survival is not decided by luck alone), and
    * enough ants still die that differences in predation can be measured.

Nothing here is a finding. Seeds 1-10 are never touched by this script.

Usage:
    uv run python scripts/pilot_society.py                    # full grid, ~15 min
    uv run python scripts/pilot_society.py --from-csv         # re-analyse saved runs

Writes runs/pilot/runs.csv and runs/pilot/summary.md.
"""

from __future__ import annotations

import argparse
import csv
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise
from pathlib import Path
from typing import Any

from experiment_society import BASE, CONDITIONS  # same conditions as the real experiment

from antkingdom.config import SimulationConfig, load_config
from antkingdom.core.engine import Simulation
from antkingdom.core.protocols import ListEventSink
from antkingdom.metrics import MemoryMetricSink
from antkingdom.stats import mean_sd

PILOT_SEEDS = (101, 102, 103, 104, 105)  # disjoint from the experiment's seeds 1-10
PILOT_CONDITIONS = (
    "E1_soldier0.0",
    "E1_soldier0.1",
    "E1_soldier0.2",
    "E2_queen_off",
    "E2_queen_on",
)

# Round 1 (results/pilot-summary.md): max_predators x chase_radius, give_up_ticks = 0
#   -> the nest siege; every setting froze by tick ~2,000 (ADR 0013 rev 2).
# Round 2 (results/pilot2-summary.md): give_up_ticks {100, 300} x max_predators {1, 2, 3}
#   -> siege gone, but 180-199 of 200 ants die: pressure lasts all run with no births.
# Round 3 (results/pilot3-summary.md): 1 predator, give-up 100, spawn {600,1000,1500} x
#   chase {6,4} -> chose s600c4 for R2. The independent review then found the
#   "entrance massacre": fleeing ants ran home through a predator at the door
#   (78-94% of deaths within 1 cell of the nest). R2 was set aside unread.
# Round 4 (results/pilot4-summary.md): flee_avoid on -> equal-speed predators can barely
#   catch workers (3-5 deaths without soldiers); 2/3/5 predators identical.
# Round 5 (results/pilot5-summary.md): sprint {2,4} x satiety {5,10,20} -> every
#   predator fills up: deaths = visits x satiety whatever the colony does.
# Round 6 (results/pilot6-summary.md): chose sp16g50 for R3. The independent review of
#   R3 then found a sprint overshoot and single-file deaths of stacked ants; R3 was
#   sealed unread and both were fixed (ADR 0013 rev 5).
# Round 7 (results/pilot7-summary.md): sp16g50 kept for R4. The R4 review found a
#   freeze bug (rev 5c) and chain kills of stacked ants; R4 sealed unread.
# Round 8: rev 6 - no stale-spot avoidance, handling time after a kill, a spawn tick
#   spent entering. Handling slows killing, so re-calibrate.
_R8 = {
    "flee_avoid": True,
    "spawn_interval": 300,
    "max_predators": 2,
    "chase_radius": 6,
    "satiety_kills": 10,
    "give_up_ticks": 50,
}
SETTINGS: dict[str, dict[str, Any]] = {
    "sp16h2": {**_R8, "sprint_interval": 16, "handling_ticks": 2},
    "sp16h4": {**_R8, "sprint_interval": 16, "handling_ticks": 4},
    "sp8h2": {**_R8, "sprint_interval": 8, "handling_ticks": 2},
    "sp8h4": {**_R8, "sprint_interval": 8, "handling_ticks": 4},
}


def build(condition: str, setting: str, seed: int) -> SimulationConfig:
    """Experiment condition + candidate predator setting."""
    data = load_config(BASE).model_dump()
    data["seed"] = seed
    for section, values in CONDITIONS[condition].items():
        data[section].update(values)
    data["danger"].update(SETTINGS[setting])
    data["metrics"]["sample_interval"] = 10
    return SimulationConfig.model_validate(data)


def run_one(job: tuple[str, str, int, int]) -> dict[str, Any]:
    """One simulation, with the candidate outcome measures."""
    condition, setting, seed, ticks = job
    sink = MemoryMetricSink()
    events = ListEventSink(capacity=10**7)
    sim = Simulation(build(condition, setting, seed), metrics=sink, events=events)
    total = sim.world.food_total()
    sim.run(ticks)
    # massacre diagnostics (round 4): where deaths happen, and how concentrated they are
    kills = [d for _, k, d in events.events if k == "ANT_DIED" and d["cause"] == "predation"]
    nest = sim.world.nest_cells()
    near_nest = sum(
        1 for d in kills if any(max(abs(d["at"][0] - x), abs(d["at"][1] - y)) <= 1 for x, y in nest)
    )
    sprint = sim.cfg.danger.sprint_interval
    roles = {a.id: a.role.name for a in sim.colony.workers}
    per_predator: dict[int, int] = {}
    for d in kills:
        per_predator[d["predator"]] = per_predator.get(d["predator"], 0) + 1
    final = sim.sample()
    # ant-ticks: area under the population curve (samples every 10 ticks)
    samples = sink.samples
    ant_ticks = 0.0
    for (t0, s0), (t1, _) in pairwise(samples):
        ant_ticks += s0["population"] * (t1 - t0)
    if samples:
        ant_ticks += samples[-1][1]["population"] * max(0, sim.tick - samples[-1][0])
    survived = float(sim.tick)
    # siege diagnostics: is the colony still foraging / still being hunted late in the run?
    food_5k = next((s["food_collected"] for t, s in samples if t >= 5000), math.nan)
    last_death = max(
        (
            t
            for (t, s), (_, prev) in zip(samples[1:], samples, strict=False)
            if s["deaths_predation"] > prev["deaths_predation"]
        ),
        default=0.0,
    )
    pred = final["deaths_predation"]
    return {
        "setting": setting,
        "condition": condition,
        "seed": seed,
        "ticks_survived": survived,
        "collapsed": 1.0 if sim.finished_reason else 0.0,
        "food_total": total,
        "food_collected": final["food_collected"],
        "deaths_predation": pred,
        "deaths_starvation": final["deaths_starvation"],
        "population_end": final["population"],
        "predators_killed": final["predators_killed"],
        "predators_left": final["predators_left"],
        "predators_full": final["predators_full"],
        "full_share": final["predators_full"] / final["predators_left"]
        if final["predators_left"]
        else math.nan,
        "food_at_5k": food_5k,
        "last_predation_tick": float(last_death),
        "pred_per_1k_ticks": 1000 * pred / survived if survived else math.nan,
        "pred_per_100k_ant_ticks": 1e5 * pred / ant_ticks if ant_ticks else math.nan,
        "near_nest_share": near_nest / len(kills) if kills else math.nan,
        "top_predator_share": max(per_predator.values()) / len(kills) if kills else math.nan,
        "sprint_tick_share": sum(
            1
            for t, k, d in events.events
            if k == "ANT_DIED" and d["cause"] == "predation" and sprint and t % sprint == 0
        )
        / len(kills)
        if kills
        else math.nan,
        "soldier_share": sum(1 for d in kills if roles[d["ant"]] == "SOLDIER") / len(kills)
        if kills
        else math.nan,
        "ticks_to_half_food": next(
            (float(t) for t, s in samples if s["food_collected"] >= total / 2), math.nan
        ),
    }


def analyse(rows: list[dict]) -> str:
    """One line per (setting, condition): survival, food and predation rates."""
    lines = [
        "# Pilot round 8 — calibration with handling time (rev 6) (EXPLORATORY, seeds 101-105)",
        "",
        "Target: most colonies alive at 10,000 ticks, predation deaths well above zero and",
        "well below the population (no floor, no ceiling).",
        "",
        "| setting | condition | alive@10k | food collected | pred. deaths | starv. deaths |"
        " pred/100k ant-ticks | half-food tick | near-nest share | top-predator share |"
        " sprint-tick share | soldier share | left | left full |",
        "|---|---|:-:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for setting in SETTINGS:
        for condition in PILOT_CONDITIONS:
            picked = [r for r in rows if r["setting"] == setting and r["condition"] == condition]
            if not picked:
                continue
            alive = sum(1 for r in picked if not r["collapsed"])

            def ms(metric: str, picked: list[dict] = picked) -> str:
                m, sd, _ = mean_sd([float(r[metric]) for r in picked])
                return f"{m:,.2f} ± {sd:,.2f}" if abs(m) < 1 else f"{m:,.1f} ± {sd:,.1f}"

            lines.append(
                f"| {setting} | {condition} | {alive}/{len(picked)} | {ms('food_collected')} | "
                f"{ms('deaths_predation')} | {ms('deaths_starvation')} | "
                f"{ms('pred_per_100k_ant_ticks')} | {ms('ticks_to_half_food')} | "
                f"{ms('near_nest_share')} | {ms('top_predator_share')} | "
                f"{ms('sprint_tick_share')} | {ms('soldier_share')} | "
                f"{ms('predators_left')} | {ms('full_share')} |"
            )
    lines += ["", "Settings:", ""]
    lines += [f"- `{k}`: {v}" for k, v in SETTINGS.items()]
    return "\n".join(lines) + "\n"


def load_rows(path: Path) -> list[dict]:
    """Read runs.csv back with numbers converted."""
    with path.open(encoding="utf-8") as fh:
        return [
            {k: (v if k in {"setting", "condition"} else float(v)) for k, v in row.items()}
            for row in csv.DictReader(fh)
        ]


def main() -> None:
    """Run (or reload) the pilot grid."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--out", default="runs/pilot8")
    parser.add_argument("--settings", nargs="*", default=list(SETTINGS))
    parser.add_argument("--from-csv", action="store_true")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.from_csv:
        rows = load_rows(out / "runs.csv")
    else:
        jobs = [
            (c, s, seed, args.ticks)
            for s in args.settings
            for c in PILOT_CONDITIONS
            for seed in PILOT_SEEDS
        ]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            rows = list(pool.map(run_one, jobs))
        with (out / "runs.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    text = analyse(rows)
    (out / "summary.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
