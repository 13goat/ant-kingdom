"""Phase 1 baseline experiment: A* versus greedy navigation across several seeds.

Usage:
    uv run python scripts/baseline.py                      # 5 seeds x 2 modes x 10,000 ticks
    uv run python scripts/baseline.py --seeds 3 --ticks 2000 --out runs/quick

Writes:
    <out>/runs.csv        one row per (mode, seed)
    <out>/timeseries.csv  metric samples every sample_interval ticks, all runs
    <out>/summary.md      mean ± std per mode, ready to paste into a report

Why several seeds: one seed is one map. A difference between modes on a single
map might be luck of the layout; the spread across seeds tells us how much of
the difference is real.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import time
from pathlib import Path

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import load_config
from antkingdom.core.engine import Simulation
from antkingdom.metrics import MemoryMetricSink

METRICS = (
    "food_collected",
    "avg_trip_ticks",
    "exploration_coverage",
    "deaths_total",
    "avg_energy",
    "tps",
    "ticks_to_half_food",
    "ticks_to_all_food",
)


def run_one(config: str, seed: int, mode: str, ticks: int) -> tuple[dict[str, float], list]:
    """Run one simulation; return the result row and its metric time series."""
    cfg = load_config(config)
    cfg = cfg.model_copy(
        update={
            "seed": seed,
            "colony": cfg.colony.model_copy(update={"pathfinding": mode}),
        }
    )
    sink = MemoryMetricSink()
    sim = Simulation(cfg, metrics=sink)
    total_food = sim.world.food_total()

    start = time.perf_counter()
    executed = sim.run(ticks)
    seconds = time.perf_counter() - start
    final = sim.sample()
    sink.record(sim.tick, final)

    def first_tick_reaching(fraction: float) -> float:
        for tick, sample in sink.samples:
            if sample["food_collected"] >= fraction * total_food:
                return float(tick)
        return float("nan")

    row = {
        "mode": mode,
        "seed": seed,
        "ticks": executed,
        "food_total": total_food,
        "food_collected": final["food_collected"],
        "avg_trip_ticks": final["avg_trip_ticks"],
        "exploration_coverage": final["exploration_coverage"],
        "deaths_total": final["deaths_total"],
        "avg_energy": final["avg_energy"],
        "tps": executed / seconds if seconds else 0.0,
        "ticks_to_half_food": first_tick_reaching(0.5),
        "ticks_to_all_food": first_tick_reaching(1.0),
        "state_hash": sim.state_hash(),
    }
    series = [(mode, seed, tick, sample) for tick, sample in sink.samples]
    return row, series


def describe(values: list[float]) -> str:
    """mean ± sample standard deviation, ignoring NaN (runs that never got there)."""
    clean = [v for v in values if v == v]
    if not clean:
        return "never reached"
    mean = statistics.fmean(clean)
    spread = statistics.stdev(clean) if len(clean) > 1 else 0.0
    note = "" if len(clean) == len(values) else f" ({len(clean)}/{len(values)} runs)"
    return f"{mean:,.1f} ± {spread:,.1f}{note}"


def main() -> None:
    """Run the grid of experiments and write the three output files."""
    parser = argparse.ArgumentParser(description="Phase 1 baseline: A* vs greedy")
    parser.add_argument("--config", default="configs/default.toml")
    parser.add_argument("--seeds", type=int, default=5, help="seeds 1..N")
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--out", default="runs/baseline")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    series: list = []
    for mode in ("astar", "greedy"):
        for seed in range(1, args.seeds + 1):
            row, s = run_one(args.config, seed, mode, args.ticks)
            rows.append(row)
            series.extend(s)
            print(
                f"{mode:<7} seed {seed}: collected {row['food_collected']:.0f}/{row['food_total']}"
                f"  trip {row['avg_trip_ticks']:.1f}  deaths {row['deaths_total']:.0f}"
                f"  {row['tps']:.0f} TPS",
                flush=True,
            )

    with (out / "runs.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    sample_keys = list(series[0][3])
    with (out / "timeseries.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["mode", "seed", *sample_keys])
        for mode, seed, _tick, sample in series:
            writer.writerow([mode, seed, *(sample.get(k, 0.0) for k in sample_keys)])

    lines = [
        "# Phase 1 baseline — A* vs greedy",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · config `{args.config}` · "
        f"seeds 1-{args.seeds} · {args.ticks:,} ticks per run",
        "",
        "| metric | astar | greedy |",
        "|---|---:|---:|",
    ]
    for metric in METRICS:
        by_mode = {
            mode: describe([float(r[metric]) for r in rows if r["mode"] == mode])
            for mode in ("astar", "greedy")
        }
        lines.append(f"| {metric} | {by_mode['astar']} | {by_mode['greedy']} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
