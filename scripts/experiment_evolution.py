"""The evolution experiment, exactly as pre-registered in docs/decisions/0023.

Does a hand-written evolution strategy find better colony settings than the ones set
by hand, and than blind random search with the same budget - on maps none of them saw?

Stage "search" (training seeds 201-210 only; ~4.6 hours on 10 cores):
    5 independent evolution searches and 5 random searches (search seeds 11-15),
    settings of ADR 0022. Each finished search is saved, so a stopped run resumes.
Stage "test" (runs once; ~10 minutes):
    the final genome of every search, and the hand-set genome, on test seeds 401-430.
    Refuses to run a second time. Results are written only when every run has finished.

Usage:
    uv run python scripts/experiment_evolution.py              # both stages
    uv run python scripts/experiment_evolution.py --from-csv   # re-analyse saved runs
Progress is printed and appended to runs/evolution_experiment/progress.log:
    Get-Content runs\\evolution_experiment\\progress.log -Wait
Writes runs/evolution_experiment/{searches/*.json, runs.csv, summary.md}.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import SimulationConfig, load_config
from antkingdom.evolution import E1_GENES, Episode, Evaluator, Genome
from antkingdom.evolution.evolve import EvolutionSettings, Step, evolve, random_search
from antkingdom.stats import PairedResult, mean_sd, paired, welch

# ---- locked by ADR 0023 (and ADR 0021, 0022) ---------------------------------
BASE = "configs/default.toml"
TICKS = 1200
SEARCH_SEEDS = [11, 12, 13, 14, 15]
TRAIN = list(range(201, 211))
VALIDATION = list(range(301, 311))
TEST = list(range(401, 431))
LONG_TICKS = 10_000  # secondary: the full-length look at one evolved genome
LONG_SEEDS = TEST[:10]
POPULATION, PARENTS, GENERATIONS, SIGMA, SIGMA_DECAY = 20, 5, 12, 0.15, 0.9
METHODS = ("evolution", "random")
# ------------------------------------------------------------------------------

OUT = Path("runs/evolution_experiment")
NAMES = [g.path.split(".")[1] for g in E1_GENES.genes]
FIELDS = [
    "genome",
    "set",
    "seed",
    "ticks_asked",
    "food_collected",
    "alive",
    "ticks_to_half_food",
    "ticks",
    "finished_reason",
    "state_hash",
    *NAMES,
]
_started = time.perf_counter()


def log(message: str) -> None:
    """One progress line: to the terminal and to progress.log."""
    elapsed = time.perf_counter() - _started
    line = f"[{time.strftime('%H:%M:%S')} +{elapsed / 60:5.1f} min] {message}"
    print(line, flush=True)
    with (OUT / "progress.log").open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


SMOKE_WORLD: dict[str, dict[str, Any]] = {}  # set by --smoke only


def load_base() -> SimulationConfig:
    """The base config every genome is written into."""
    data = load_config(BASE).model_dump()
    for section, values in SMOKE_WORLD.items():
        data[section].update(values)
    return SimulationConfig.model_validate(data)


def smoke() -> None:
    """Shrink everything to check the script end to end in a minute.

    Uses a small world of its own, so its seeds are different maps from the experiment's:
    a smoke run reveals nothing about the real test set.
    """
    global OUT, TICKS, SEARCH_SEEDS, TRAIN, VALIDATION, TEST, LONG_TICKS, LONG_SEEDS
    global POPULATION, PARENTS, GENERATIONS
    OUT = Path("runs/evolution_experiment_smoke")
    SMOKE_WORLD.update(
        world={
            "width": 30,
            "height": 30,
            "nest_position": (15, 15),
            "food_cluster_count": 2,
            "food_per_cluster": 30,
        },
        colony={"initial_workers": 20, "max_population": 50},
    )
    TICKS, LONG_TICKS = 200, 400
    SEARCH_SEEDS = [11, 12, 13]
    TRAIN, VALIDATION, TEST = [201, 202], [301, 302], [401, 402, 403]
    LONG_SEEDS = TEST[:2]
    POPULATION, PARENTS, GENERATIONS = 4, 2, 1


def stamp() -> dict[str, Any]:
    """Everything a saved search depends on. A saved file with another stamp is refused."""
    return {
        "version": __version__,
        "base": BASE,
        "world": load_base().model_dump(mode="json"),
        "genes": [[g.path, g.low, g.high, g.integer, g.log] for g in E1_GENES.genes],
        "ticks": TICKS,
        "train": TRAIN,
        "settings": [POPULATION, PARENTS, GENERATIONS, SIGMA, SIGMA_DECAY],
    }


def write_atomic(path: Path, text: str) -> None:
    """Write a file so that a crash leaves either the old file or the new one, never half."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def clean_tree() -> bool:
    """True when git reports no modified or untracked files (runs/ is ignored)."""
    out = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True, check=True, timeout=10
    )
    return not out.stdout.strip()


def settings(seed: int) -> EvolutionSettings:
    """The locked algorithm settings for one search seed."""
    return EvolutionSettings(POPULATION, PARENTS, GENERATIONS, SIGMA, SIGMA_DECAY, seed)


def run_search(method: str, seed: int, workers: int, budget: int | None) -> dict[str, Any]:
    """One search on the training seeds; returns its saved form."""
    base = load_base()
    total = (GENERATIONS + 1) * POPULATION * len(TRAIN)

    def report(step: Step) -> None:
        log(
            f"search seed {seed} {method:<9} step {step.index:>2}/{GENERATIONS}  "
            f"best {step.best_fitness:7.1f}  mean of step {step.mean_fitness:7.1f}  "
            f"runs {step.runs:>5,}/{budget or total:,}"
        )

    with Evaluator(E1_GENES, base, TICKS, workers=workers) as ev:
        if method == "evolution":
            steps = evolve(ev, TRAIN, settings(seed), on_step=report)
        else:
            assert budget is not None
            steps = random_search(ev, TRAIN, budget, POPULATION, seed, on_step=report)
        runs = ev.runs
    return {
        "stamp": stamp(),
        "commit": _git_commit(),
        "method": method,
        "search_seed": seed,
        "runs": runs,
        "final": list(steps[-1].best.values),
        "final_train_fitness": steps[-1].best_fitness,
        "steps": [
            {
                "step": s.index,
                "runs": s.runs,
                "sigma": s.sigma,
                "mean_fitness": s.mean_fitness,
                "best_fitness": s.best_fitness,
                "best": list(s.best.values),
            }
            for s in steps
        ],
    }


def stage_search(workers: int) -> dict[str, dict[str, Any]]:
    """All ten searches (resuming any already saved). Touches training seeds only."""
    folder = OUT / "searches"
    folder.mkdir(parents=True, exist_ok=True)
    done: dict[str, dict[str, Any]] = {}
    for seed in SEARCH_SEEDS:
        for method in METHODS:
            label = f"{method}_{seed}"
            path = folder / f"{label}.json"
            if path.exists():
                saved = json.loads(path.read_text(encoding="utf-8"))
                same = (
                    saved.get("stamp") == stamp()
                    and (saved["method"], saved["search_seed"]) == (method, seed)
                    and saved["final"] == saved["steps"][-1]["best"]
                    and (SMOKE_WORLD or saved["commit"] == _git_commit())
                )
                if not same:
                    raise SystemExit(
                        f"{path} was made with other settings or another commit than this "
                        "run's, or was edited: refusing to use it. Move it away to run that "
                        "search again."
                    )
                done[label] = saved
                log(f"{label}: already finished, loaded from {path} (commit {saved['commit']})")
                continue
            # random search gets exactly what the evolution search of the same seed spent
            budget = done[f"evolution_{seed}"]["runs"] if method == "random" else None
            log(f"{label}: starting")
            done[label] = run_search(method, seed, workers, budget)
            write_atomic(path, json.dumps(done[label], indent=1) + "\n")
            log(f"{label}: finished, final train fitness {done[label]['final_train_fitness']:.1f}")
    return done


def rows_for(
    label: str, which: str, genome: Genome, asked: int, episodes: list[Episode]
) -> list[dict[str, Any]]:
    """CSV rows for one genome on one seed set."""
    return [
        {
            "genome": label,
            "set": which,
            "seed": e.seed,
            "ticks_asked": asked,
            "food_collected": e.food_collected,
            "alive": e.alive,
            "ticks_to_half_food": e.ticks_to_half_food,
            "ticks": e.ticks,
            "finished_reason": e.finished_reason,
            "state_hash": e.state_hash,
            **dict(zip(NAMES, genome.values, strict=True)),
        }
        for e in episodes
    ]


def stage_test(searches: dict[str, dict[str, Any]], workers: int) -> list[dict[str, Any]]:
    """Score every final genome and the hand-set one. The only code that unlocks test seeds."""
    sentinel = OUT / "test_stage_started.json"
    if sentinel.exists() or (OUT / "runs.csv").exists():
        raise SystemExit(
            f"{sentinel} or runs.csv exists: the test stage has already been started and runs "
            "once only (ADR 0023). Use --from-csv to re-analyse; a test stage that crashed is a "
            "protocol deviation to record, not something to retry silently."
        )
    base = load_base()
    genomes = {"hand": E1_GENES.read(base)}
    genomes |= {label: Genome(tuple(s["final"])) for label, s in searches.items()}
    labels, values = list(genomes), list(genomes.values())
    rows: list[dict[str, Any]] = []

    with Evaluator(E1_GENES, base, TICKS, workers=workers) as ev:
        for which, seeds in (("train", TRAIN), ("validation", VALIDATION)):
            log(f"scoring {len(values)} genomes on the {which} seeds")
            for label, genome, eps in zip(labels, values, ev.episodes(values, seeds), strict=True):
                rows += rows_for(label, which, genome, TICKS, eps)
                if which == "train" and label in searches:
                    again = _mean([e.food_collected for e in eps])
                    if again != searches[label]["final_train_fitness"]:
                        raise SystemExit(
                            f"{label}: re-scored train fitness {again} differs from the saved "
                            f"{searches[label]['final_train_fitness']}: the saved search is stale"
                        )

    # The long look is at ONE evolved genome, chosen without the test seeds: best on validation.
    def val_mean(label: str) -> float:
        return _mean(
            [r["food_collected"] for r in rows if (r["genome"], r["set"]) == (label, "validation")]
        )

    evolved = [f"evolution_{s}" for s in SEARCH_SEEDS]
    chosen = max(evolved, key=val_mean)  # ties: the lowest search seed
    log(f"genome for the {LONG_TICKS:,}-tick look (best on validation): {chosen}")

    # From here on the test seeds are touched. The marker is written first, so that a
    # crash after this point cannot be followed by a silent second attempt.
    write_atomic(
        sentinel,
        json.dumps(
            {
                "started": time.strftime("%Y-%m-%d %H:%M:%S"),
                "commit": _git_commit(),
                "version": __version__,
                "long_look_genome": chosen,
            },
            indent=1,
        )
        + "\n",
    )
    with Evaluator(E1_GENES, base, TICKS, workers=workers, unlock_test=True) as ev:
        log(f"TEST: scoring {len(values)} genomes on test seeds {TEST[0]}-{TEST[-1]}")
        for label, genome, eps in zip(labels, values, ev.episodes(values, TEST), strict=True):
            rows += rows_for(label, "test", genome, TICKS, eps)
    with Evaluator(E1_GENES, base, LONG_TICKS, workers=workers, unlock_test=True) as ev:
        log(
            f"TEST: {LONG_TICKS:,}-tick runs of hand and {chosen} "
            f"on seeds {LONG_SEEDS[0]}-{LONG_SEEDS[-1]}"
        )
        pair = ["hand", chosen]
        long = ev.episodes([genomes[x] for x in pair], LONG_SEEDS)
        for label, eps in zip(pair, long, strict=True):
            rows += rows_for(label, "test_long", genomes[label], LONG_TICKS, eps)

    tmp = OUT / "runs.csv.tmp"
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, OUT / "runs.csv")
    log(f"all runs finished: {len(rows)} rows -> {OUT / 'runs.csv'}")
    return rows


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def analyse(rows: list[dict[str, Any]], searches: dict[str, dict[str, Any]]) -> str:
    """The summary: every genome, then the pre-registered verdicts."""

    def food(label: str, which: str) -> list[float]:
        picked = [r for r in rows if r["genome"] == label and r["set"] == which]
        return [float(r["food_collected"]) for r in sorted(picked, key=lambda r: int(r["seed"]))]

    def col(label: str, which: str, name: str) -> list[float]:
        return [float(r[name]) for r in rows if r["genome"] == label and r["set"] == which]

    evo = [f"evolution_{s}" for s in SEARCH_SEEDS]
    rnd = [f"random_{s}" for s in SEARCH_SEEDS]
    assert all(len(food(x, "test")) == len(TEST) for x in ["hand", *evo, *rnd])

    def m(label: str, which: str) -> float:
        return _mean(food(label, which))

    marker = OUT / "test_stage_started.json"
    run_commit = (
        json.loads(marker.read_text(encoding="utf-8"))["commit"] if marker.exists() else None
    )
    lines = [
        "# The evolution experiment (pre-registered, ADR 0023)"
        + (" — SMOKE RUN, not the experiment" if SMOKE_WORLD else ""),
        "",
        f"antkingdom {__version__} · test stage run at commit {run_commit} · base `{BASE}` · "
        f"episode {TICKS:,} ticks · search seeds {SEARCH_SEEDS} · training seeds "
        f"{TRAIN[0]}-{TRAIN[-1]} · validation {VALIDATION[0]}-{VALIDATION[-1]} · test "
        f"{TEST[0]}-{TEST[-1]} · population {POPULATION}, parents {PARENTS}, generations "
        f"{GENERATIONS}, sigma {SIGMA} x{SIGMA_DECAY}",
        "",
        "Fitness = mean food collected at the end of an episode (world supply 2,000). "
        "All tests two-sided, alpha 0.05. *supported* = significant in the expected direction; "
        "*contradicted* = significant the other way; *inconclusive* = anything else (not the "
        "same as 'no effect'). H10 and H11 need BOTH of their tests to agree. Every verdict is "
        f"conditional on the one training set (seeds {TRAIN[0]}-{TRAIN[-1]}).",
        "",
        "## Genomes",
        "",
        "| genome | " + " | ".join(NAMES) + " | runs spent | train | validation | test (mean ± sd) "
        "| workers alive, test (mean / min) |",
        "|---|" + "---:|" * (len(NAMES) + 5),
    ]
    for label in ["hand", *evo, *rnd]:
        genes = next(r for r in rows if r["genome"] == label)
        mean, sd, _ = mean_sd(food(label, "test"))
        spent = f"{searches[label]['runs']:,}" if label in searches else "—"
        alive = col(label, "test", "alive")
        lines.append(
            f"| {label} | " + " | ".join(str(genes[n]) for n in NAMES) + f" | {spent} | "
            f"{m(label, 'train'):,.0f} | {m(label, 'validation'):,.0f} | {mean:,.0f} ± {sd:,.0f} | "
            f"{_mean(alive):.1f} / {min(alive):.0f} |"
        )
    lines += ["", "Spread of each gene across a method's final genomes (min to max):", ""]
    lines += ["| method | " + " | ".join(NAMES) + " |", "|---|" + "---:|" * len(NAMES)]
    for method, labels in (("evolution", evo), ("random", rnd)):
        cells = []
        for name in NAMES:
            values = [float(next(r for r in rows if r["genome"] == x)[name]) for x in labels]
            cells.append(f"{min(values):g} to {max(values):g}")
        lines.append(f"| {method} | " + " | ".join(cells) + " |")

    def by_map(labels: list[str], which: str) -> list[float]:
        """Per map: the mean food of a method's genomes."""
        return [_mean(v) for v in zip(*(food(x, which) for x in labels), strict=True)]

    def lead_by_map(labels: list[str], which: str) -> list[float]:
        """Per map: a method's mean food minus the hand-set genome's food on that map."""
        return [a - h for a, h in zip(by_map(labels, which), food("hand", which), strict=True)]

    def both(first: PairedResult, second: PairedResult) -> str:
        """The pre-registered conjunction: both tests significant, same direction."""
        if not (first.significant and second.significant):
            return "inconclusive"
        if first.mean_diff > 0 and second.mean_diff > 0:
            return "supported"
        if first.mean_diff < 0 and second.mean_diff < 0:
            return "contradicted"
        return "inconclusive"

    hand_test, hand_train = m("hand", "test"), m("hand", "train")
    evo_test = [m(x, "test") for x in evo]
    rnd_test = [m(x, "test") for x in rnd]
    train_gap = [m(x, "train") - hand_train for x in evo]
    test_gap = [t - hand_test for t in evo_test]

    h10_search = paired(evo_test, [hand_test] * len(evo))
    h10_map = paired(by_map(evo, "test"), food("hand", "test"))
    h11_search = paired(evo_test, rnd_test)
    h11_map = paired(by_map(evo, "test"), by_map(rnd, "test"))
    h12 = welch(lead_by_map(evo, "train"), lead_by_map(evo, "test"))

    def cell(r: PairedResult) -> str:
        star = " *" if r.significant else ""
        return f"{r.mean_diff:+.1f} (t = {r.t:+.2f}, df {r.n - 1}, {r.worsened}/{r.n} higher){star}"

    lines += [
        "",
        "## Pre-registered hypotheses",
        "",
        "`*` = significant at 5%. By search: pairs are the search seeds. By map: pairs are the "
        "test maps, each value the mean of a method's genomes on that map.",
        "",
        "| hypothesis | by search | by map | verdict |",
        "|---|---|---|---|",
        f"| H10 evolved genomes beat the hand-set genome on test maps | {cell(h10_search)} | "
        f"{cell(h10_map)} | **{both(h10_search, h10_map)}** |",
        f"| H11 evolution beats random search at equal budget on test maps | {cell(h11_search)} | "
        f"{cell(h11_map)} | **{both(h11_search, h11_map)}** |",
        "",
        "| hypothesis | lead on training maps | lead on test maps | difference (Welch) | verdict |",
        "|---|---:|---:|---|---|",
        "| H12 overfitting: evolved genomes lead the hand-set genome by more on training maps "
        f"than on test maps | {_mean(lead_by_map(evo, 'train')):+.1f} (n = {h12.n_a} maps) | "
        f"{_mean(lead_by_map(evo, 'test')):+.1f} (n = {h12.n_b} maps) | {h12.mean_diff:+.1f} "
        f"(t = {h12.t:+.2f}, df {h12.df:.1f}){' *' if h12.significant else ''} | "
        f"**{h12.verdict('higher')}** |",
    ]
    if any(math.isinf(r.t) for r in (h10_search, h10_map, h11_search, h11_map, h12)):
        lines += [
            "",
            "NOTE: a t of ±inf means zero spread (e.g. identical genomes); read with care.",
        ]

    rnd_map = paired(by_map(rnd, "test"), food("hand", "test"))
    rnd_h12 = welch(lead_by_map(rnd, "train"), lead_by_map(rnd, "test"))
    lines += [
        "",
        "## Secondary (declared in advance, no verdicts)",
        "",
        f"- Random search vs hand-set by map: {cell(rnd_map)}.",
        f"- Random search's own train-minus-test lead: {_mean(lead_by_map(rnd, 'train')):+.1f} on "
        f"training maps, {_mean(lead_by_map(rnd, 'test')):+.1f} on test maps "
        f"(Welch t = {rnd_h12.t:+.2f}).",
        "- Leads over the hand-set genome, per search: train "
        + ", ".join(f"{g:+.0f}" for g in train_gap)
        + " · validation "
        + ", ".join(f"{m(x, 'validation') - m('hand', 'validation'):+.0f}" for x in evo)
        + " · test "
        + ", ".join(f"{g:+.0f}" for g in test_gap)
        + ". Random search, test: "
        + ", ".join(f"{t - hand_test:+.0f}" for t in rnd_test)
        + ".",
    ]

    long_labels = sorted({r["genome"] for r in rows if r["set"] == "test_long"}, key=len)
    lines += [
        "",
        f"## The {LONG_TICKS:,}-tick look (test seeds {LONG_SEEDS[0]}-{LONG_SEEDS[-1]})",
        "",
        "Does a genome selected on 1,200 ticks still behave over a full run? The evolved genome "
        "is the one with the best validation score.",
        "",
        "| genome | food collected | workers alive | min alive | ticks to half the food | "
        "colonies ended early |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label in long_labels:
        half = [v for v in col(label, "test_long", "ticks_to_half_food") if not math.isnan(v)]
        ended = sum(
            1
            for r in rows
            if (r["genome"], r["set"]) == (label, "test_long") and r["finished_reason"]
        )
        alive = col(label, "test_long", "alive")
        lines.append(
            f"| {label} | {_mean(food(label, 'test_long')):,.0f} | {_mean(alive):.0f} | "
            f"{min(alive):.0f} | {_mean(half):,.0f} ({len(half)}/{len(alive)} reached) | {ended} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run the stages asked for and write the summary."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", choices=("search", "all"), default="all")
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--from-csv", action="store_true", help="re-analyse saved runs")
    parser.add_argument("--smoke", action="store_true", help="tiny end-to-end check, own world")
    args = parser.parse_args()
    if args.smoke:
        smoke()
    OUT.mkdir(parents=True, exist_ok=True)

    if args.from_csv:
        searches = {
            p.stem: json.loads(p.read_text(encoding="utf-8"))
            for p in (OUT / "searches").glob("*.json")
        }
        with (OUT / "runs.csv").open(encoding="utf-8") as fh:
            rows: list[dict[str, Any]] = list(csv.DictReader(fh))
    else:
        if not args.smoke and not clean_tree():
            raise SystemExit(
                "the working tree has uncommitted changes: commit first, so that the results "
                "can cite the exact code that produced them (ADR 0023)"
            )
        log(
            f"experiment started: stage {args.stage}, {args.workers} workers, "
            f"commit {_git_commit()}"
        )
        searches = stage_search(args.workers)
        if args.stage == "search":
            log("search stage finished; test seeds untouched")
            return
        rows = stage_test(searches, args.workers)
    summary = analyse(rows, searches)
    (OUT / "summary.md").write_text(summary, encoding="utf-8")
    print(summary)
    if not args.from_csv:
        log(f"summary written -> {OUT / 'summary.md'}")


if __name__ == "__main__":
    main()
