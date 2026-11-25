"""v1.2.0 experiments E1-E3, exactly as pre-registered in docs/Learn/Spec/PHASE2.md section 5.4.

The design, parameters, hypotheses and decision rule were committed (c887962)
before any v1.2.0 code existed. This script implements them; it does not choose them.

History: a first full run was stopped unread when the independent review found that
answered calls lasted one tick (ADR 0013 revision 1). The script writes results only
when every run has finished, so no outcome was seen before the fix.

Usage:
    uv run python scripts/experiment_society.py               # 70 runs, ~10 min on 5 cores
    uv run python scripts/experiment_society.py --from-csv    # re-analyse saved runs
    uv run python scripts/experiment_society.py --seeds 2 --ticks 1500 --out runs/society_quick

Writes <out>/runs.csv and <out>/summary.md.
"""

from __future__ import annotations

import argparse
import csv
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import SimulationConfig, load_config
from antkingdom.core.engine import Simulation
from antkingdom.metrics import MemoryMetricSink
from antkingdom.stats import mean_sd, paired

BASE = "configs/default.toml"
PRE_REGISTERED_AT = "c887962"

# name -> overrides on top of BASE (all other pre-registered values are the config defaults)
CONDITIONS: dict[str, dict[str, dict[str, Any]]] = {
    "E1_soldier0.0": {"danger": {"enabled": True}, "roles": {"soldier_ratio": 0.0}},
    "E1_soldier0.1": {"danger": {"enabled": True}, "roles": {"soldier_ratio": 0.1}},
    "E1_soldier0.2": {"danger": {"enabled": True}, "roles": {"soldier_ratio": 0.2}},
    "E2_queen_off": {
        "danger": {"enabled": True},
        "roles": {"scout_ratio": 0.05, "soldier_ratio": 0.1},
    },
    "E2_queen_on": {
        "danger": {"enabled": True},
        "roles": {"scout_ratio": 0.05, "soldier_ratio": 0.1},
        "queen": {"enabled": True},
    },
    "E3_scout0.0": {"roles": {"scout_ratio": 0.0}},
    "E3_scout0.1": {"roles": {"scout_ratio": 0.1}},
}

# hypothesis -> (treatment, control, metric, expected direction of treatment - control)
HYPOTHESES = {
    "H5 soldiers reduce predation": ("E1_soldier0.1", "E1_soldier0.0", "deaths_predation", "lower"),
    "H6 soldiers slow foraging": ("E1_soldier0.2", "E1_soldier0.0", "ticks_to_half_food", "higher"),
    "H7 the queen reduces predation": ("E2_queen_on", "E2_queen_off", "deaths_predation", "lower"),
    "H8 the queen changes foraging speed": (
        "E2_queen_on",
        "E2_queen_off",
        "ticks_to_half_food",
        "any",
    ),
    "H9 scouts speed up foraging": ("E3_scout0.1", "E3_scout0.0", "ticks_to_half_food", "lower"),
}


def build(condition: str, seed: int) -> SimulationConfig:
    """The pre-registered configuration for one condition and seed."""
    data = load_config(BASE).model_dump()
    data["seed"] = seed
    for section, values in CONDITIONS[condition].items():
        data[section].update(values)
    data["metrics"]["sample_interval"] = 10  # finer timing; metrics never affect behaviour
    return SimulationConfig.model_validate(data)


def run_one(job: tuple[str, int, int]) -> dict[str, Any]:
    """One simulation (runs in a worker process)."""
    condition, seed, ticks = job
    sink = MemoryMetricSink()
    sim = Simulation(build(condition, seed), metrics=sink)
    total = sim.world.food_total()
    sim.run(ticks)
    final = sim.sample()
    half = next((float(t) for t, s in sink.samples if s["food_collected"] >= total / 2), math.nan)
    compliance = [s["priority_compliance"] for _, s in sink.samples]
    return {
        "condition": condition,
        "seed": seed,
        "ticks": sim.tick,
        "finished_reason": sim.finished_reason or "",
        "food_total": total,
        "food_collected": final["food_collected"],
        "ticks_to_half_food": half,
        "deaths_predation": final["deaths_predation"],
        "deaths_starvation": final["deaths_starvation"],
        "population_end": final["population"],
        "predators_killed": final["predators_killed"],
        "alarms_sent": final["alarms_sent"],
        "signals_acted": final["signals_acted"],
        "mean_compliance": sum(compliance) / len(compliance) if compliance else 0.0,
        "ticks_defend": float(sim.priority_ticks.get("DEFEND", 0)),
        "ticks_conserve": float(sim.priority_ticks.get("CONSERVE", 0)),
        "ticks_explore": float(sim.priority_ticks.get("EXPLORE", 0)),
        "ticks_gather": float(sim.priority_ticks.get("GATHER", 0)),
        "state_hash": sim.state_hash(),
    }


def column(rows: list[dict], condition: str, metric: str) -> list[float]:
    """Values of one metric for one condition, ordered by seed."""
    return [
        float(r[metric])
        for r in sorted(rows, key=lambda r: r["seed"])
        if r["condition"] == condition
    ]


def fmt(values: list[float], digits: int = 0) -> str:
    """mean ± sd (n) as text."""
    mean, sd, n = mean_sd(values)
    if n == 0:
        return "—"
    note = "" if n == len(values) else f" ({n}/{len(values)})"
    return f"{mean:,.{digits}f} ± {sd:,.{digits}f}{note}"


def analyse(rows: list[dict], ticks: int) -> str:
    """The summary: per-condition table, then the pre-registered verdicts."""
    seeds = len({r["seed"] for r in rows})
    lines = [
        "# v1.2.0 experiments (pre-registered)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · pre-registered at "
        f"`{PRE_REGISTERED_AT}` · base `{BASE}` · seeds 1-{seeds} · {ticks:,} ticks",
        "",
        "Decision rule (spec 5.4): paired t-test by seed, two-sided, alpha 0.05. "
        "*supported* = significant in the expected direction; *contradicted* = significant "
        "the other way; *inconclusive* = not significant (not the same as 'no effect').",
        "",
        "## Conditions — mean ± sd",
        "",
        "| condition | deaths_predation | ticks_to_half_food | food_collected | population_end |"
        " predators_killed | mean_compliance | collapsed |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for c in CONDITIONS:
        collapsed = sum(1 for r in rows if r["condition"] == c and r["finished_reason"])
        lines.append(
            f"| {c} | {fmt(column(rows, c, 'deaths_predation'), 1)} | "
            f"{fmt(column(rows, c, 'ticks_to_half_food'))} | "
            f"{fmt(column(rows, c, 'food_collected'))} | "
            f"{fmt(column(rows, c, 'population_end'))} | "
            f"{fmt(column(rows, c, 'predators_killed'), 1)} | "
            f"{fmt(column(rows, c, 'mean_compliance'), 3)} | {collapsed}/{seeds} |"
        )
    lines += [
        "",
        "## Hypotheses",
        "",
        "| hypothesis | comparison | metric | expected | mean change | sd | t | seeds |"
        " n (dropped) | verdict |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for name, (treat, control, metric, expected) in HYPOTHESES.items():
        r = paired(column(rows, treat, metric), column(rows, control, metric))
        lines.append(
            f"| {name} | {treat} vs {control} | {metric} | {expected} | {r.mean_diff:+,.1f} | "
            f"{r.sd_diff:,.1f} | {r.t:+.2f} | {r.in_direction(expected)} | {r.n} ({r.dropped}) | "
            f"**{r.verdict(expected)}** |"
        )
    queen_on = [r for r in rows if r["condition"] == "E2_queen_on"]
    if queen_on:
        share = {
            p: sum(float(r[f"ticks_{p}"]) for r in queen_on)
            / sum(float(r["ticks"]) for r in queen_on)
            for p in ("gather", "explore", "defend", "conserve")
        }
        lines += [
            "",
            "## Queen (E2, queen on) — share of ticks per priority",
            "",
            " · ".join(f"{p.upper()} {v:.1%}" for p, v in share.items()),
        ]
    return "\n".join(lines) + "\n"


def load_rows(path: Path) -> list[dict]:
    """Read runs.csv back with numbers converted."""
    text_cols = {"condition", "finished_reason", "state_hash"}
    with path.open(encoding="utf-8") as fh:
        return [
            {k: (v if k in text_cols else float(v)) for k, v in row.items()}
            for row in csv.DictReader(fh)
        ]


def main() -> None:
    """Run (or reload) the grid and write runs.csv and summary.md."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--ticks", type=int, default=10_000)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--out", default="runs/society")
    parser.add_argument("--from-csv", action="store_true")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.from_csv:
        rows = load_rows(out / "runs.csv")
        ticks = int(max(r["ticks"] for r in rows))
    else:
        jobs = [(c, s, args.ticks) for c in CONDITIONS for s in range(1, args.seeds + 1)]
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            rows = list(pool.map(run_one, jobs))
        with (out / "runs.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        ticks = args.ticks
    text = analyse(rows, ticks)
    (out / "summary.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
