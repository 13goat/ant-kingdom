"""Society re-run R5, exactly as pre-registered in docs/decisions/0018 and PHASE2.md section 5.8.

History: v1.2.0 (results stand) -> R2, R3, R4 sealed unread after reviews found
mechanism artifacts. From R5 on, the predator model passes an independent AUDIT on
seeds 101+ before pre-registration (ADR 0013 rev 6-7); this configuration passed it
(scripts/audit_predation.py, and the reviewer's own classifier on seeds 111-130).

R5 = R4's design with the gate-passed model: handling time 2 and soldiers holding
their ground. Same measures, hypotheses and decision rule; same secondary measures
(soldier share of the dead, deaths on sprint ticks).

The design was committed before this script was ever run on seeds 1-10. Results are
written only when every run has finished, so a run stopped early leaves nothing to read.

Usage:
    uv run python scripts/experiment_society_r5.py              # 50 runs, ~8 min on 10 cores
    uv run python scripts/experiment_society_r5.py --from-csv   # re-analyse saved runs

Writes runs/society_r5/runs.csv and runs/society_r5/summary.md.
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
from antkingdom.core.protocols import ListEventSink
from antkingdom.metrics import MemoryMetricSink
from antkingdom.stats import mean_sd, paired

BASE = "configs/default.toml"
SAMPLE_INTERVAL = 10

# Locked predator settings (ADR 0018): the configuration that passed the audit gate.
# Everything else is the BASE config.
PREDATORS: dict[str, Any] = {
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
}

CONDITIONS: dict[str, dict[str, dict[str, Any]]] = {
    "E1_soldier0.0": {"roles": {"soldier_ratio": 0.0}},
    "E1_soldier0.1": {"roles": {"soldier_ratio": 0.1}},
    "E1_soldier0.2": {"roles": {"soldier_ratio": 0.2}},
    "E2_queen_off": {"roles": {"scout_ratio": 0.05, "soldier_ratio": 0.1}},
    "E2_queen_on": {
        "roles": {"scout_ratio": 0.05, "soldier_ratio": 0.1},
        "queen": {"enabled": True},
    },
}

# hypothesis -> (treatment, control, metric, expected direction of treatment - control)
HYPOTHESES = {
    "H5-R5 soldiers reduce predation": (
        "E1_soldier0.1",
        "E1_soldier0.0",
        "predation_rate",
        "lower",
    ),
    "H6-R5 soldiers slow foraging": (
        "E1_soldier0.2",
        "E1_soldier0.0",
        "ticks_to_half_food",
        "higher",
    ),
    "H7-R5 the queen reduces predation": ("E2_queen_on", "E2_queen_off", "predation_rate", "lower"),
    "H8-R5 the queen changes foraging speed": (
        "E2_queen_on",
        "E2_queen_off",
        "ticks_to_half_food",
        "any",
    ),
}


def build(condition: str, seed: int) -> SimulationConfig:
    """The pre-registered configuration for one condition and seed."""
    data = load_config(BASE).model_dump()
    data["seed"] = seed
    data["danger"].update(PREDATORS)
    for section, values in CONDITIONS[condition].items():
        data[section].update(values)
    data["metrics"]["sample_interval"] = SAMPLE_INTERVAL  # metrics never affect behaviour
    return SimulationConfig.model_validate(data)


def run_one(job: tuple[str, int, int]) -> dict[str, Any]:
    """One simulation (runs in a worker process)."""
    condition, seed, ticks = job
    sink = MemoryMetricSink()
    events = ListEventSink(capacity=10**7)
    sim = Simulation(build(condition, seed), metrics=sink, events=events)
    total = sim.world.food_total()
    sim.run(ticks)
    final = sim.sample()
    roles = {a.id: a.role.name for a in sim.colony.workers}
    sprint = PREDATORS["sprint_interval"]
    kills = [(t, d) for t, k, d in events.events if k == "ANT_DIED" and d["cause"] == "predation"]
    # ant-ticks: each sample stands for the SAMPLE_INTERVAL ticks that follow it
    ant_ticks = SAMPLE_INTERVAL * sum(s["population"] for t, s in sink.samples if t < sim.tick)
    half = next((float(t) for t, s in sink.samples if s["food_collected"] >= total / 2), math.nan)
    pred = final["deaths_predation"]
    return {
        "condition": condition,
        "seed": seed,
        "ticks": sim.tick,
        "finished_reason": sim.finished_reason or "",
        "food_total": total,
        "food_collected": final["food_collected"],
        "ticks_to_half_food": half,
        "ant_ticks": ant_ticks,
        "predation_rate": 1e5 * pred / ant_ticks if ant_ticks else math.nan,
        "deaths_predation": pred,
        "deaths_starvation": final["deaths_starvation"],
        "deaths_predation_soldiers": float(
            sum(1 for _, d in kills if roles[d["ant"]] == "SOLDIER")
        ),
        "deaths_on_sprint_ticks": float(sum(1 for t, _ in kills if t % sprint == 0)),
        "population_end": final["population"],
        "predators_killed": final["predators_killed"],
        "predators_left": final["predators_left"],
        "predators_full": final["predators_full"],
        "run_length": float(ticks),
        "alarms_sent": final["alarms_sent"],
        "ticks_defend": float(sim.priority_ticks.get("DEFEND", 0)),
        "ticks_conserve": float(sim.priority_ticks.get("CONSERVE", 0)),
        "ticks_explore": float(sim.priority_ticks.get("EXPLORE", 0)),
        "ticks_gather": float(sim.priority_ticks.get("GATHER", 0)),
        "state_hash": sim.state_hash(),
    }


def column(rows: list[dict], condition: str, metric: str, fill: float | None = None) -> list[float]:
    """Values of one metric for one condition, ordered by seed; NaN -> fill if given."""
    values = [
        float(r[metric])
        for r in sorted(rows, key=lambda r: r["seed"])
        if r["condition"] == condition
    ]
    if fill is not None:
        values = [fill if math.isnan(v) else v for v in values]
    return values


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
        "# Society re-run R5 (pre-registered, ADR 0018)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · base `{BASE}` · "
        f"seeds 1-{seeds} · {ticks:,} ticks · predators {PREDATORS}",
        "",
        "Decision rule: paired t-test by seed, two-sided, alpha 0.05, df = pairs - 1 (9 when no "
        "seed is dropped). *supported* = significant "
        "in the expected direction; *contradicted* = significant the other way; *inconclusive* = "
        "not significant (not the same as 'no effect').",
        "",
        "## Conditions — mean ± sd",
        "",
        "| condition | predation_rate | deaths_predation | ticks_to_half_food | food_collected |"
        " population_end | ticks survived | predators killed / left / full | collapsed |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for c in CONDITIONS:
        collapsed = sum(1 for r in rows if r["condition"] == c and r["finished_reason"])
        lines.append(
            f"| {c} | {fmt(column(rows, c, 'predation_rate'), 2)} | "
            f"{fmt(column(rows, c, 'deaths_predation'), 1)} | "
            f"{fmt(column(rows, c, 'ticks_to_half_food'))} | "
            f"{fmt(column(rows, c, 'food_collected'))} | "
            f"{fmt(column(rows, c, 'population_end'))} | "
            f"{fmt(column(rows, c, 'ticks'))} | "
            f"{fmt(column(rows, c, 'predators_killed'), 1)} / "
            f"{fmt(column(rows, c, 'predators_left'), 1)} / "
            f"{fmt(column(rows, c, 'predators_full'), 1)} | {collapsed}/{seeds} |"
        )
    lines += [
        "",
        "## Hypotheses",
        "",
        "Missing ticks_to_half_food: verdict A drops the seed; verdict B sets it to the run "
        "length. Both are pre-registered and both are shown.",
        "",
        "| hypothesis | comparison | metric | expected | mean change | sd | t | seeds |"
        " n (dropped) | verdict A | verdict B |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for name, (treat, control, metric, expected) in HYPOTHESES.items():
        r = paired(column(rows, treat, metric), column(rows, control, metric))
        if metric == "ticks_to_half_food" and r.dropped:
            fill = float(ticks)
            b = paired(column(rows, treat, metric, fill), column(rows, control, metric, fill))
            verdict_b = f"**{b.verdict(expected)}** (t = {b.t:+.2f})"
        else:
            verdict_b = "same (nothing missing)"
        lines.append(
            f"| {name} | {treat} vs {control} | {metric} | {expected} | {r.mean_diff:+,.2f} | "
            f"{r.sd_diff:,.2f} | {r.t:+.2f} | {r.in_direction(expected)} | {r.n} ({r.dropped}) | "
            f"**{r.verdict(expected)}** | {verdict_b} |"
        )
    lines += [
        "",
        "## Who died, and when (secondary, not judged)",
        "",
        "| condition | predation deaths | of which soldiers | non-soldiers | on sprint ticks |",
        "|---|---:|---:|---:|---:|",
    ]
    for c in CONDITIONS:
        total = column(rows, c, "deaths_predation")
        soldiers = column(rows, c, "deaths_predation_soldiers")
        others = [a - b for a, b in zip(total, soldiers, strict=True)]
        lines.append(
            f"| {c} | {fmt(total, 1)} | {fmt(soldiers, 1)} | {fmt(others, 1)} | "
            f"{fmt(column(rows, c, 'deaths_on_sprint_ticks'), 1)} |"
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
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--out", default="runs/society_r5")
    parser.add_argument("--from-csv", action="store_true")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.from_csv:
        rows = load_rows(out / "runs.csv")
        ticks = int(rows[0]["run_length"])  # the requested length, even if every run collapsed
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
