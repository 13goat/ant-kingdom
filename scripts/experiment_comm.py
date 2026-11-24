"""Phase 2 experiment (v1.1.0): does sharing information speed up foraging?

Conditions: none (= Phase 1) · pheromone · signal · both
Crossed with perception radius {2, 5} and seeds 1..5 -> 40 runs by default.

Usage:
    uv run python scripts/experiment_comm.py                 # full grid, ~5 min on 5 cores
    uv run python scripts/experiment_comm.py --seeds 2 --ticks 2000 --out runs/comm_quick

Writes <out>/runs.csv (one row per run) and <out>/summary.md (tables + hypothesis verdicts).

Analysis is *paired*: every condition runs on the same five maps, so each map is
compared with itself. That removes map-to-map variation — which Phase 1 showed is
large — from the comparison.

Hypotheses (docs/Learn/Spec/PHASE2.md section 4.4):
    H1  sharing information lowers ticks_to_half_food
    H2  the benefit is larger when perception is short (radius 2 vs 5)
    H3  pheromone lowers exploration coverage at tick 1,000 (over-exploitation)
    H4  signals perform close to pheromone (reported as found, no prior answer)
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import SimulationConfig, load_config
from antkingdom.core.engine import Simulation
from antkingdom.metrics import MemoryMetricSink

BASE = "configs/phase1_baseline.toml"
CONDITIONS = {
    "none": (False, False),
    "pheromone": (True, False),
    "signal": (False, True),
    "both": (True, True),
}
RADII = (2, 5)


def run_one(job: tuple[str, int, int, int]) -> dict[str, Any]:
    """One simulation. Runs in a worker process."""
    condition, radius, seed, ticks = job
    pheromone, signals = CONDITIONS[condition]
    data = load_config(BASE).model_dump()
    data["seed"] = seed
    data["colony"]["perception_radius"] = radius
    data["pheromone"]["enabled"] = pheromone
    data["signals"]["enabled"] = signals
    data["metrics"]["sample_interval"] = 10  # finer timing; metrics never affect behaviour
    sink = MemoryMetricSink()
    sim = Simulation(SimulationConfig.model_validate(data), metrics=sink)
    total = sim.world.food_total()
    sim.run(ticks)
    final = sim.sample()

    def first_tick(predicate: Any) -> float:
        return next((float(t) for t, s in sink.samples if predicate(s)), math.nan)

    discoveries = sorted(sim.discoveries.values())
    return {
        "condition": condition,
        "radius": radius,
        "seed": seed,
        "ticks": sim.tick,
        "food_total": total,
        "food_collected": final["food_collected"],
        "ticks_to_half_food": first_tick(lambda s: s["food_collected"] >= total / 2),
        "ticks_to_all_food": first_tick(lambda s: s["food_collected"] >= total),
        "avg_trip_ticks": final["avg_trip_ticks"],
        "deaths": final["deaths_total"],
        "coverage_at_1000": first_tick_value(sink, 1000, "exploration_coverage"),
        "sources_found": len(discoveries),
        "mean_discovery_tick": statistics.fmean(discoveries) if discoveries else math.nan,
        "last_discovery_tick": discoveries[-1] if discoveries else math.nan,
        "trail_follow_steps": final["trail_follow_steps"],
        "pheromone_efficiency": final["pheromone_efficiency"],
        "signals_sent": final["signals_sent"],
        "signals_acted": final["signals_acted"],
        "communication_success": final["communication_success"],
        "state_hash": sim.state_hash(),
    }


def first_tick_value(sink: MemoryMetricSink, tick: int, key: str) -> float:
    """The metric value recorded at `tick` (NaN if the run ended earlier)."""
    return next((s[key] for t, s in sink.samples if t == tick), math.nan)


def fmt(values: list[float], digits: int = 0) -> str:
    """mean ± sd, ignoring NaN; notes how many runs had a value."""
    clean = [v for v in values if not math.isnan(v)]
    if not clean:
        return "—"
    mean = statistics.fmean(clean)
    sd = statistics.stdev(clean) if len(clean) > 1 else 0.0
    note = "" if len(clean) == len(values) else f" ({len(clean)}/{len(values)})"
    return f"{mean:,.{digits}f} ± {sd:,.{digits}f}{note}"


def paired(rows: list[dict], radius: int, condition: str, metric: str) -> list[float]:
    """Per-seed difference (condition - none) on the same map; pairs with a NaN are dropped."""
    by_seed = {(r["condition"], r["seed"]): r[metric] for r in rows if r["radius"] == radius}
    seeds = sorted({r["seed"] for r in rows})
    diffs = [by_seed[(condition, s)] - by_seed[("none", s)] for s in seeds]
    return [d for d in diffs if not math.isnan(d)]


def safe_mean(values: list[float]) -> float:
    """Mean, or NaN for an empty list."""
    return statistics.fmean(values) if values else math.nan


def safe_sd(values: list[float]) -> float:
    """Sample standard deviation, or 0 for fewer than two values."""
    return statistics.stdev(values) if len(values) > 1 else 0.0


def main() -> None:
    """Run the grid in parallel, then write the CSV and the markdown summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--out", default="runs/comm")
    args = parser.parse_args()

    jobs = [
        (c, r, s, args.ticks) for r in RADII for c in CONDITIONS for s in range(1, args.seeds + 1)
    ]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(run_one, jobs))
    for row in rows:
        print(
            f"r={row['radius']} {row['condition']:<9} seed {row['seed']}: "
            f"half {row['ticks_to_half_food']:>6.0f}  trip {row['avg_trip_ticks']:6.1f}  "
            f"cov@1000 {row['coverage_at_1000']:.2f}  acted {row['signals_acted']:.0f}",
            flush=True,
        )

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "runs.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    seeds = args.seeds
    lines = [
        "# Phase 2 communication experiment",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · base `{BASE}` · seeds 1-{seeds} · "
        f"{args.ticks:,} ticks · metrics every 10 ticks",
        "",
    ]
    metrics = (
        ("ticks_to_half_food", 0),
        ("ticks_to_all_food", 0),
        ("avg_trip_ticks", 1),
        ("mean_discovery_tick", 0),
        ("coverage_at_1000", 3),
        ("deaths", 1),
        ("signals_acted", 0),
        ("trail_follow_steps", 0),
    )
    for radius in RADII:
        lines += [
            f"## Perception radius {radius} — mean ± sd over {seeds} seeds",
            "",
            "| metric | " + " | ".join(CONDITIONS) + " |",
            "|---|" + "---:|" * len(CONDITIONS),
        ]
        for metric, digits in metrics:
            cells = [
                fmt(
                    [r[metric] for r in rows if r["radius"] == radius and r["condition"] == c],
                    digits,
                )
                for c in CONDITIONS
            ]
            lines.append(f"| {metric} | " + " | ".join(cells) + " |")
        lines += [
            "",
            f"**Paired change vs none (same map), ticks_to_half_food, radius {radius}:**",
            "",
            "| condition | mean change | sd | seeds faster |",
            "|---|---:|---:|---:|",
        ]
        for c in ("pheromone", "signal", "both"):
            diffs = paired(rows, radius, c, "ticks_to_half_food")
            faster = sum(d < 0 for d in diffs)
            lines.append(
                f"| {c} | {safe_mean(diffs):+,.0f} | {safe_sd(diffs):,.0f} | "
                f"{faster}/{len(diffs)} |"
            )
        lines.append("")

    # ---- hypothesis verdicts (mechanical; interpretation goes in REPORT.md)
    def mean_paired(radius: int, cond: str, metric: str) -> float:
        return safe_mean(paired(rows, radius, cond, metric))

    def all_faster(radius: int, cond: str) -> bool:
        diffs = paired(rows, radius, cond, "ticks_to_half_food")
        return bool(diffs) and all(d < 0 for d in diffs)

    h1 = {
        r: {
            c: (mean_paired(r, c, "ticks_to_half_food"), all_faster(r, c))
            for c in ("pheromone", "signal", "both")
        }
        for r in RADII
    }
    lines += ["## Hypotheses", "", "| | verdict | evidence |", "|---|---|---|"]
    h1_ok = any(ok for r in RADII for _, ok in h1[r].values())
    lines.append(
        f"| H1 sharing lowers time-to-half | {'supported' if h1_ok else 'not supported'} | "
        + "; ".join(
            f"r{r} {c} {d:+.0f} ({'all seeds faster' if ok else 'mixed'})"
            for r in RADII
            for c, (d, ok) in h1[r].items()
        )
        + " |"
    )
    gain2 = -min(h1[2][c][0] for c in h1[2])
    gain5 = -min(h1[5][c][0] for c in h1[5])
    lines.append(
        f"| H2 bigger benefit at radius 2 | {'supported' if gain2 > gain5 else 'not supported'} | "
        f"best gain r2 {gain2:.0f} ticks vs r5 {gain5:.0f} ticks |"
    )
    cov = {r: mean_paired(r, "pheromone", "coverage_at_1000") for r in RADII}
    lines.append(
        f"| H3 pheromone lowers coverage@1000 | "
        f"{'supported' if all(v < 0 for v in cov.values()) else 'not supported'} | "
        + "; ".join(f"r{r} {v:+.3f}" for r, v in cov.items())
        + " |"
    )
    lines.append(
        "| H4 signal close to pheromone | see tables | "
        + "; ".join(
            f"r{r} pheromone {h1[r]['pheromone'][0]:+.0f} vs signal {h1[r]['signal'][0]:+.0f}"
            for r in RADII
        )
        + " |"
    )
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
