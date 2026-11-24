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


# Two-sided 5% critical values of Student's t, by degrees of freedom.
T_CRIT_05 = {
    1: 12.706,
    2: 4.303,
    3: 3.182,
    4: 2.776,
    5: 2.571,
    6: 2.447,
    7: 2.365,
    8: 2.306,
    9: 2.262,
    10: 2.228,
    15: 2.131,
    20: 2.086,
    30: 2.042,
}


def t_critical(df: int) -> float:
    """5% two-sided critical t; for df between table rows, use the next lower row (stricter)."""
    return T_CRIT_05[max(k for k in T_CRIT_05 if k <= df)]


def paired(rows: list[dict], radius: int, condition: str, metric: str) -> tuple[list[float], int]:
    """Per-seed difference (condition - none) on the same map.

    Returns (differences, number of seeds dropped because a value was missing).
    Dropped seeds are reported, never hidden: a condition that fails to reach a
    milestone on some map would otherwise look better than it is.
    """
    by_seed = {(r["condition"], r["seed"]): r[metric] for r in rows if r["radius"] == radius}
    seeds = sorted({r["seed"] for r in rows})
    diffs = [by_seed[(condition, s)] - by_seed[("none", s)] for s in seeds]
    clean = [d for d in diffs if not math.isnan(d)]
    return clean, len(diffs) - len(clean)


def paired_t(diffs: list[float]) -> tuple[float, bool]:
    """Paired t statistic and whether |t| exceeds the 5% two-sided critical value."""
    if len(diffs) < 2:
        return math.nan, False
    sd = statistics.stdev(diffs)
    if sd == 0:
        return (
            (math.copysign(math.inf, statistics.fmean(diffs)), True)
            if any(diffs)
            else (
                0.0,
                False,
            )
        )
    t = statistics.fmean(diffs) / (sd / math.sqrt(len(diffs)))
    return t, abs(t) > t_critical(len(diffs) - 1)


def cell(rows: list[dict], radius: int, condition: str, metric: str) -> list[float]:
    """All values of one metric for one condition at one radius."""
    return [r[metric] for r in rows if r["radius"] == radius and r["condition"] == condition]


def analyse(rows: list[dict], out: Path, ticks: int) -> str:
    """Write summary.md from the run rows and return its text."""
    seeds = len({r["seed"] for r in rows})
    lines = [
        "# Phase 2 communication experiment",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · base `{BASE}` · {seeds} seeds · "
        f"{ticks:,} ticks · metrics every 10 ticks",
        "",
    ]
    metrics = (
        ("ticks_to_half_food", 0),
        ("ticks_to_all_food", 0),
        ("avg_trip_ticks", 1),
        ("sources_found", 1),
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
            values = [fmt(cell(rows, radius, c, metric), digits) for c in CONDITIONS]
            lines.append(f"| {metric} | " + " | ".join(values) + " |")
        lines += [
            "",
            f"**Paired change vs none on the same map — ticks_to_half_food, radius {radius}:**",
            "",
            "| condition | mean change | sd | maps faster | paired t | p < 0.05 | maps dropped |",
            "|---|---:|---:|---:|---:|:-:|---:|",
        ]
        for c in ("pheromone", "signal", "both"):
            diffs, dropped = paired(rows, radius, c, "ticks_to_half_food")
            t, sig = paired_t(diffs)
            lines.append(
                f"| {c} | {safe_mean(diffs):+,.0f} | {safe_sd(diffs):,.0f} | "
                f"{sum(d < 0 for d in diffs)}/{len(diffs)} | {t:+.2f} | "
                f"{'yes' if sig else 'no'} | {dropped} |"
            )
        lines.append("")

    # ---------------------------------------------------------------- H1
    lines += [
        "## Hypotheses",
        "",
        "Two rules are reported for H1. The **pre-registered** rule is the one written in",
        "PHASE2.md §4.4 before any data existed. The **paired** rule was adopted after the",
        "independent review; it is the statistically appropriate test for this design and the",
        "reason for the change is recorded in ADR 0011. Both are shown so the change is visible.",
        "",
        "| hypothesis | condition | radius | pre-registered rule | paired t-test |",
        "|---|---|---:|---|---|",
    ]
    for radius in RADII:
        none_vals = cell(rows, radius, "none", "ticks_to_half_food")
        n_mean, n_sd = safe_mean(none_vals), safe_sd(none_vals)
        for c in ("pheromone", "signal"):
            vals = cell(rows, radius, c, "ticks_to_half_food")
            mean, sd = safe_mean(vals), safe_sd(vals)
            overlap = mean + sd >= n_mean - n_sd
            pre = mean < n_mean and not overlap
            diffs, _ = paired(rows, radius, c, "ticks_to_half_food")
            t, sig = paired_t(diffs)
            pre_text = (
                f"{'supported' if pre else 'not supported'} "
                f"({mean:,.0f}±{sd:,.0f} vs {n_mean:,.0f}±{n_sd:,.0f}, "
                f"{'ranges overlap' if overlap else 'no overlap'})"
            )
            paired_text = (
                f"{'supported' if sig and safe_mean(diffs) < 0 else 'not supported'} "
                f"(t = {t:+.2f}, {sum(d < 0 for d in diffs)}/{len(diffs)} maps faster)"
            )
            lines.append(f"| H1 | {c} | {radius} | {pre_text} | {paired_text} |")

    # ---------------------------------------------------------------- H2
    lines += [
        "",
        "| hypothesis | condition | gain at r2 | gain at r5 | verdict |",
        "|---|---|---:|---:|---|",
    ]
    for c in ("pheromone", "signal", "both"):
        g2 = -safe_mean(paired(rows, 2, c, "ticks_to_half_food")[0])
        g5 = -safe_mean(paired(rows, 5, c, "ticks_to_half_food")[0])
        verdict = "supported" if g2 > 0 and g2 > g5 else "not supported"
        lines.append(f"| H2 | {c} | {g2:+,.0f} | {g5:+,.0f} | {verdict} |")

    # ---------------------------------------------------------------- H3
    lines += [
        "",
        "| hypothesis | radius | coverage@1000 change (pheromone vs none) | paired t | verdict |",
        "|---|---:|---:|---:|---|",
    ]
    for radius in RADII:
        diffs, _ = paired(rows, radius, "pheromone", "coverage_at_1000")
        t, sig = paired_t(diffs)
        verdict = "supported" if sig and safe_mean(diffs) < 0 else "not supported"
        lines.append(f"| H3 | {radius} | {safe_mean(diffs):+.3f} | {t:+.2f} | {verdict} |")

    # ---------------------------------------------------------------- H4
    lines += [
        "",
        "| hypothesis | radius | pheromone change | signal change | signal vs pheromone |",
        "|---|---:|---:|---:|---:|",
    ]
    for radius in RADII:
        p_diffs, _ = paired(rows, radius, "pheromone", "ticks_to_half_food")
        s_diffs, _ = paired(rows, radius, "signal", "ticks_to_half_food")
        gap = [s - p for s, p in zip(s_diffs, p_diffs, strict=True)]
        t, sig = paired_t(gap)
        gap_text = "signal significantly slower" if sig and t > 0 else "no significant gap"
        lines.append(
            f"| H4 | {radius} | {safe_mean(p_diffs):+,.0f} | {safe_mean(s_diffs):+,.0f} | "
            f"t = {t:+.2f}: {gap_text} |"
        )

    text = "\n".join(lines) + "\n"
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.md").write_text(text, encoding="utf-8")
    return text


def load_rows(path: Path) -> list[dict]:
    """Read runs.csv back, converting numbers."""
    rows: list[dict] = []
    with path.open(encoding="utf-8") as fh:
        for raw in csv.DictReader(fh):
            row: dict[str, Any] = {}
            for key, value in raw.items():
                if key in ("condition", "state_hash"):
                    row[key] = value
                elif key in ("radius", "seed", "ticks", "food_total"):
                    row[key] = int(value)
                else:
                    row[key] = float(value)
            rows.append(row)
    return rows


def main() -> None:
    """Run the grid in parallel (or reload it), then write runs.csv and summary.md."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--out", default="runs/comm")
    parser.add_argument(
        "--from-csv", action="store_true", help="re-analyse <out>/runs.csv without re-running"
    )
    args = parser.parse_args()
    out = Path(args.out)

    if args.from_csv:
        rows = load_rows(out / "runs.csv")
        ticks = rows[0]["ticks"]
    else:
        jobs = [
            (c, r, s, args.ticks)
            for r in RADII
            for c in CONDITIONS
            for s in range(1, args.seeds + 1)
        ]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            rows = list(pool.map(run_one, jobs))
        out.mkdir(parents=True, exist_ok=True)
        with (out / "runs.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        ticks = args.ticks
    print(analyse(rows, out, ticks))


def safe_mean(values: list[float]) -> float:
    """Mean, or NaN for an empty list."""
    return statistics.fmean(values) if values else math.nan


def safe_sd(values: list[float]) -> float:
    """Sample standard deviation, or 0 for fewer than two values."""
    return statistics.stdev(values) if len(values) > 1 else 0.0


if __name__ == "__main__":
    main()
