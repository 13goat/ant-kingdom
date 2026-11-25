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
from antkingdom.metrics import MemoryMetricSink
from antkingdom.stats import mean_sd

PILOT_SEEDS = (101, 102, 103, 104, 105)  # disjoint from the experiment's seeds 1-10
PILOT_CONDITIONS = ("E1_soldier0.0", "E1_soldier0.2", "E2_queen_off", "E2_queen_on")

# Round 1 (results/pilot-summary.md): max_predators x chase_radius, give_up_ticks = 0
#   -> the nest siege; every setting froze by tick ~2,000 (ADR 0013 rev 2).
# Round 2 (results/pilot2-summary.md): give_up_ticks {100, 300} x max_predators {1, 2, 3}
#   -> siege gone, but 180-199 of 200 ants die: pressure lasts all run with no births.
# Round 3: one predator at a time, leaving after 100 idle ticks; vary how often one
#   comes (spawn_interval) and how far it chases.
SETTINGS: dict[str, dict[str, Any]] = {
    "s600c6": {"max_predators": 1, "give_up_ticks": 100, "spawn_interval": 600},
    "s1000c6": {"max_predators": 1, "give_up_ticks": 100, "spawn_interval": 1000},
    "s1500c6": {"max_predators": 1, "give_up_ticks": 100, "spawn_interval": 1500},
    "s600c4": {"max_predators": 1, "give_up_ticks": 100, "spawn_interval": 600, "chase_radius": 4},
    "s1000c4": {
        "max_predators": 1,
        "give_up_ticks": 100,
        "spawn_interval": 1000,
        "chase_radius": 4,
    },
    "s1500c4": {
        "max_predators": 1,
        "give_up_ticks": 100,
        "spawn_interval": 1500,
        "chase_radius": 4,
    },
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
    sim = Simulation(build(condition, setting, seed), metrics=sink)
    total = sim.world.food_total()
    sim.run(ticks)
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
        "food_at_5k": food_5k,
        "last_predation_tick": float(last_death),
        "pred_per_1k_ticks": 1000 * pred / survived if survived else math.nan,
        "pred_per_100k_ant_ticks": 1e5 * pred / ant_ticks if ant_ticks else math.nan,
    }


def analyse(rows: list[dict]) -> str:
    """One line per (setting, condition): survival, food and predation rates."""
    lines = [
        "# Pilot round 3 — predator calibration with give-up (EXPLORATORY, seeds 101-105)",
        "",
        "Target: most colonies alive at 10,000 ticks, predation deaths well above zero and",
        "well below the population (no floor, no ceiling).",
        "",
        "| setting | condition | alive@10k | food collected | pred. deaths | starv. deaths |"
        " ants at end | pred/1k ticks | pred/100k ant-ticks | food@5k | last kill tick | left |",
        "|---|---|:-:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for setting in SETTINGS:
        for condition in PILOT_CONDITIONS:
            picked = [r for r in rows if r["setting"] == setting and r["condition"] == condition]
            if not picked:
                continue
            alive = sum(1 for r in picked if not r["collapsed"])

            def ms(metric: str, picked: list[dict] = picked) -> str:
                m, sd, _ = mean_sd([float(r[metric]) for r in picked])
                return f"{m:,.1f} ± {sd:,.1f}"

            lines.append(
                f"| {setting} | {condition} | {alive}/{len(picked)} | {ms('food_collected')} | "
                f"{ms('deaths_predation')} | {ms('deaths_starvation')} | {ms('population_end')} | "
                f"{ms('pred_per_1k_ticks')} | {ms('pred_per_100k_ant_ticks')} | "
                f"{ms('food_at_5k')} | {ms('last_predation_tick')} | {ms('predators_left')} |"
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
    parser.add_argument("--out", default="runs/pilot3")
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
