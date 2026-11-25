"""EXPLORATORY analysis of the v1.2.0 runs — NOT part of the pre-registration.

The pre-registered verdicts (scripts/experiment_society.py) stand as they are.
This script looks at metrics chosen *after* seeing the data, because the
pre-registered predation metric hit a ceiling: most ants die by tick 10,000 in
every condition with predators. Anything found here is a hypothesis for the next
pre-registered experiment, not a result.

Usage:
    uv run python scripts/explore_society.py      # reads runs/society/runs.csv
"""

from __future__ import annotations

import csv
from pathlib import Path

from antkingdom.stats import mean_sd, paired

RUNS = Path("runs/society/runs.csv")
OUT = Path("runs/society/exploratory.md")

COMPARISONS = (
    ("E1_soldier0.1", "E1_soldier0.0"),
    ("E1_soldier0.2", "E1_soldier0.0"),
    ("E2_queen_on", "E2_queen_off"),
)
METRICS = (
    ("food_collected", "higher is better"),
    ("population_end", "higher is better"),
    ("ticks", "ticks survived (10,000 = never collapsed)"),
)


def main() -> None:
    """Per-seed table and paired tests on post-hoc metrics."""
    with RUNS.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    def col(condition: str, metric: str) -> list[float]:
        picked = sorted(
            (r for r in rows if r["condition"] == condition), key=lambda r: float(r["seed"])
        )
        return [float(r[metric]) for r in picked]

    lines = [
        "# v1.2.0 — EXPLORATORY analysis (not pre-registered)",
        "",
        "Metrics chosen after seeing the data. Treat every line as a hypothesis for the next",
        "pre-registered experiment, not as a finding. Same paired t-test (alpha 0.05).",
        "",
        "## Paired comparisons",
        "",
        "| comparison | metric | treatment | control | mean change | t | p < 0.05 |",
        "|---|---|---:|---:|---:|---:|:-:|",
    ]
    for treat, control in COMPARISONS:
        for metric, _ in METRICS:
            t_vals, c_vals = col(treat, metric), col(control, metric)
            r = paired(t_vals, c_vals)
            tm, tsd, _ = mean_sd(t_vals)
            cm, csd, _ = mean_sd(c_vals)
            lines.append(
                f"| {treat} vs {control} | {metric} | {tm:,.0f} ± {tsd:,.0f} | "
                f"{cm:,.0f} ± {csd:,.0f} | {r.mean_diff:+,.0f} | {r.t:+.2f} | "
                f"{'yes' if r.significant else 'no'} |"
            )

    lines += [
        "",
        "## Per seed — predation conditions",
        "",
        "| condition | " + " | ".join(f"s{s}" for s in range(1, 11)) + " |",
        "|---|" + "---:|" * 10,
    ]
    for condition in (
        "E1_soldier0.0",
        "E1_soldier0.1",
        "E1_soldier0.2",
        "E2_queen_off",
        "E2_queen_on",
    ):
        cells = []
        for r in sorted(
            (r for r in rows if r["condition"] == condition), key=lambda r: float(r["seed"])
        ):
            end = (
                "†" + str(int(float(r["ticks"])))
                if r["finished_reason"]
                else f"{int(float(r['population_end']))}"
            )
            cells.append(f"{int(float(r['food_collected']))}/{end}")
        lines.append(f"| {condition} | " + " | ".join(cells) + " |")
    lines += ["", "Cell = food collected / ants alive at the end; †N = colony collapsed at tick N."]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
