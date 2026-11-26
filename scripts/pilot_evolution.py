"""Pilot for the evolution experiment: how long should an episode be? (ADR 0021)

Not an experiment and not evolution: nothing is selected. It runs the hand-set genome,
the "never rest" genome and a batch of random genomes on TRAINING seeds only, records
food collected every 100 ticks, and reports for each candidate episode length T:

  1. ceiling   - how often the score is already the world's whole food supply
  2. never-rest - whether refusing to rest is punished inside the episode
  3. signal vs noise - how far genomes differ, against how far maps differ, and how
     well a score on 5 seeds predicts the score on 5 other seeds

Usage:
    uv run python scripts/pilot_evolution.py            # ~5 min on 10 cores
Writes runs/pilot_evolution/curves.csv and runs/pilot_evolution/summary.md.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import SimulationConfig, load_config
from antkingdom.core.engine import Simulation
from antkingdom.core.rng import RandomSource
from antkingdom.evolution import E1_GENES, Genome
from antkingdom.evolution.fitness import seed_set

BASE = "configs/default.toml"
SEEDS = list(range(201, 211))  # training seeds only
STEP = 100  # ticks between checkpoints
PILOT_RNG_SEED = 2026  # the pilot's own stream: which random genomes are drawn


def run_curve(job: tuple[str, dict[str, Any], int, int]) -> dict[str, Any]:
    """One simulation; food collected and workers alive at every checkpoint."""
    name, data, seed, ticks = job
    data = {**data, "seed": seed}
    sim = Simulation(SimulationConfig.model_validate(data))
    total = sim.world.food_total()
    start = time.perf_counter()
    food, alive = [], []
    for _ in range(ticks // STEP):
        sim.run(STEP)  # stops by itself once the colony has died out
        food.append(int(sim.colony.collected_total))
        alive.append(sum(1 for a in sim.colony.workers if a.alive))
    return {
        "genome": name,
        "seed": seed,
        "food_total": total,
        "food": food,
        "alive": alive,
        "seconds": time.perf_counter() - start,
    }


def spearman(a: list[float], b: list[float]) -> float:
    """Rank correlation (ties share the mean rank)."""

    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        out = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2
            i = j + 1
        return out

    ra, rb = ranks(a), ranks(b)
    if len(set(ra)) < 2 or len(set(rb)) < 2:
        return float("nan")
    return statistics.correlation(ra, rb)


def main() -> None:
    """Run the pilot and write the report."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ticks", type=int, default=3000)
    parser.add_argument("--random", type=int, default=40, help="random genomes to draw")
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    assert all(seed_set(s) == "train" for s in SEEDS)

    base = load_config(BASE)
    hand = E1_GENES.read(base)
    never_rest = Genome((0.0, *hand.values[1:]))
    gen = RandomSource(PILOT_RNG_SEED).gen
    genomes: dict[str, Genome] = {"hand": hand, "never_rest": never_rest}
    genomes |= {f"random{i:02d}": E1_GENES.random(gen) for i in range(args.random)}

    jobs = [
        (name, E1_GENES.apply(g, base).model_dump(), seed, args.ticks)
        for name, g in genomes.items()
        for seed in SEEDS
    ]
    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(run_curve, jobs))
    wall = time.perf_counter() - started

    out = Path("runs/pilot_evolution")
    out.mkdir(parents=True, exist_ok=True)
    checkpoints = [STEP * (i + 1) for i in range(args.ticks // STEP)]
    with (out / "curves.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(["genome", "seed", "tick", "food_collected", "alive", *E1_GENES_PATHS])
        for r in rows:
            for t, f, a in zip(checkpoints, r["food"], r["alive"], strict=True):
                writer.writerow([r["genome"], r["seed"], t, f, a, *genomes[r["genome"]].values])

    # food[name][seed index][checkpoint index]
    food = {n: [r["food"] for r in rows if r["genome"] == n] for n in genomes}
    alive = {n: [r["alive"] for r in rows if r["genome"] == n] for n in genomes}
    total = rows[0]["food_total"]
    assert all(r["food_total"] == total for r in rows)
    randoms = [n for n in genomes if n.startswith("random")]
    half = len(SEEDS) // 2

    lines = [
        "# Pilot: episode length for the evolution experiment (ADR 0021)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · base `{BASE}` · training seeds "
        f"{SEEDS[0]}-{SEEDS[-1]} · {len(genomes)} genomes ({args.random} random, pilot stream "
        f"{PILOT_RNG_SEED}) · {len(rows)} runs of {args.ticks:,} ticks · {wall:.0f} s wall on "
        f"{args.workers} workers · {statistics.mean(r['seconds'] for r in rows):.1f} s per run",
        "",
        f"World food supply: {total:,}. Nothing was selected or tuned here.",
        "",
        "Columns: **hand** = mean food of the hand-set genome (and its sd across the 10 maps); "
        "**at ceiling** = share of runs that had collected everything; **never-rest** = mean food "
        "of the hand-set genome with `return_energy_ratio = 0`, its difference from hand, and its "
        "workers alive; **genome sd** = sd across the random genomes of their 10-map mean "
        "(signal); **map sd** = mean over random genomes of the sd across maps (noise); "
        "**paired sd** = same, for the per-map difference from hand (the noise a paired "
        "comparison sees); **beat hand** = random genomes whose mean is above hand's; "
        "**rank 5v5** = Spearman correlation, across random genomes, between the mean on seeds "
        f"{SEEDS[0]}-{SEEDS[half - 1]} and on {SEEDS[half]}-{SEEDS[-1]}.",
        "",
        "| T | hand | hand at ceiling | random at ceiling | never-rest | diff | alive | "
        "genome sd | map sd | paired sd | beat hand | rank 5v5 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for i, t in enumerate(checkpoints):
        h = [run[i] for run in food["hand"]]
        nr = [run[i] for run in food["never_rest"]]
        nr_alive = statistics.mean(run[i] for run in alive["never_rest"])
        means = [statistics.mean(run[i] for run in food[n]) for n in randoms]
        map_sd = statistics.mean(statistics.stdev(run[i] for run in food[n]) for n in randoms)
        paired_sd = statistics.mean(
            statistics.stdev(run[i] - hrun for run, hrun in zip(food[n], h, strict=True))
            for n in randoms
        )
        ceil_h = sum(v >= total for v in h) / len(h)
        ceil_r = sum(run[i] >= total for n in randoms for run in food[n]) / (
            len(randoms) * len(SEEDS)
        )
        first = [statistics.mean(run[i] for run in food[n][:half]) for n in randoms]
        second = [statistics.mean(run[i] for run in food[n][half:]) for n in randoms]
        lines.append(
            f"| {t:,} | {statistics.mean(h):,.0f} ± {statistics.stdev(h):,.0f} | {ceil_h:.0%} | "
            f"{ceil_r:.0%} | {statistics.mean(nr):,.0f} | "
            f"{statistics.mean(nr) - statistics.mean(h):+,.0f} | {nr_alive:.0f} | "
            f"{statistics.stdev(means):,.0f} | {map_sd:,.0f} | {paired_sd:,.0f} | "
            f"{sum(m > statistics.mean(h) for m in means)}/{len(means)} | "
            f"{spearman(first, second):.2f} |"
        )

    lines += ["", "## The genomes", "", "| genome | " + " | ".join(E1_GENES_PATHS) + " |"]
    lines.append("|---|" + "---:|" * len(E1_GENES_PATHS))
    lines += [f"| {n} | " + " | ".join(str(v) for v in g.values) + " |" for n, g in genomes.items()]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:44]))
    print(f"\n-> {out / 'summary.md'}")


E1_GENES_PATHS = [g.path.split(".")[1] for g in E1_GENES.genes]

if __name__ == "__main__":
    main()
