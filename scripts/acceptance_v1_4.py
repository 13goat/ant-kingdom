"""v1.4.0 acceptance: colony-level evolution, the project's first ML (Phase 3, ADR 0019-0023).

Usage:
    uv run python scripts/acceptance_v1_4.py      # writes runs/acceptance_v1_4.md
"""

from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import SimulationConfig, load_config
from antkingdom.core.engine import Simulation
from antkingdom.evolution import E1_GENES, Evaluator, Gene
from antkingdom.evolution.evolve import EvolutionSettings, evolve, random_search

results: list[tuple[str, str, bool, str]] = []
RESULTS = Path("docs/Project/results")
PREREG_COMMIT = "4957252"


def record(number: str, criterion: str, ok: bool, evidence: str) -> None:
    """Store and print one verdict."""
    results.append((number, criterion, ok, evidence))
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {criterion}\n        {evidence}", flush=True)


def sh(*cmd: str) -> tuple[int, str]:
    """Run a command; return (exit code, last output line)."""
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode, lines[-1] if lines else ""


def script(name: str) -> ModuleType:
    """Import scripts/<name>.py as a module (the scripts folder is not a package)."""
    spec = importlib.util.spec_from_file_location(name, Path("scripts") / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def small_world() -> SimulationConfig:
    """A 30x30 world with 20 ants, for the quick determinism check."""
    data = load_config("configs/default.toml").model_dump()
    data["world"].update(
        width=30, height=30, nest_position=(15, 15), food_cluster_count=2, food_per_cluster=30
    )
    data["colony"].update(initial_workers=20, max_population=50)
    return SimulationConfig.model_validate(data)


def main() -> None:
    """Run every check and write the report."""
    default = load_config("configs/default.toml")

    code_t, last_t = sh("uv", "run", "pytest", "-q", "-o", "addopts=")
    code_r, last_r = sh("uv", "run", "ruff", "check", ".")
    record(
        "1",
        "pytest passes (incl. every pinned hash since v1.0.0) and ruff is clean",
        code_t == 0 and code_r == 0,
        f"pytest: `{last_t}` · ruff: `{last_r}`",
    )

    # The engine did not change: a published v1.3.0 run, and the hand-set genome, reproduce.
    r5 = script("experiment_society_r5")
    sim = Simulation(r5.build("E1_soldier0.2", 3))
    sim.run(10_000)
    with (RESULTS / "society-r5-runs.csv").open(encoding="utf-8") as fh:
        r5_hash = next(
            r["state_hash"]
            for r in csv.DictReader(fh)
            if r["condition"] == "E1_soldier0.2" and r["seed"] == "3"
        )
    hand = Simulation(E1_GENES.apply(E1_GENES.read(default), default))
    hand.run(1000)
    record(
        "2",
        "engine unchanged: a published R5 run reproduces, and the hand-set genome gives the "
        "pinned v1.1.0 hash",
        sim.state_hash() == r5_hash and hand.state_hash() == "00993c1fd16394a0",
        f"R5 E1_soldier0.2 seed 3: {'same hash' if sim.state_hash() == r5_hash else 'DIFFERENT'}"
        f" · hand-set genome, seed 42, 1,000 ticks: `{hand.state_hash()}`",
    )

    refused = []
    for path in ("colony.energy_per_move", "colony.perception_radius", "danger.max_predators"):
        try:
            Gene(path, 0.0, 1.0)
        except ValueError:
            refused.append(path)
    record(
        "3",
        "a genome cannot touch the world's physics (ADR 0020)",
        len(refused) == 3,
        f"genes refused: {refused}",
    )

    ev = Evaluator(E1_GENES, small_world(), 50)
    outcomes = []
    for seeds, expected in (([401], PermissionError), ([5], ValueError), ([150], ValueError)):
        try:
            ev.fitness(E1_GENES.read(default), seeds)
            outcomes.append(f"seed {seeds[0]}: ran")
        except expected as exc:
            outcomes.append(f"seed {seeds[0]}: {type(exc).__name__}")
    record(
        "4",
        "the evaluator refuses test seeds unless unlocked, and seeds outside the three sets",
        ev.runs == 0 and all("Error" in o for o in outcomes),
        " · ".join(outcomes) + f" · simulations run: {ev.runs}",
    )

    settings = EvolutionSettings(4, 2, 2, 0.15, 0.9, seed=99)
    runs_a = evolve(Evaluator(E1_GENES, small_world(), 150), [201, 202], settings)
    runs_b = evolve(Evaluator(E1_GENES, small_world(), 150), [201, 202], settings)
    rs = random_search(Evaluator(E1_GENES, small_world(), 150), [201, 202], runs_a[-1].runs, 4, 99)
    record(
        "5",
        "evolution is reproducible (same search seed, same generations) and random search "
        "spends the same budget",
        runs_a == runs_b and rs[-1].runs == runs_a[-1].runs,
        f"two searches identical: {runs_a == runs_b} · budget {runs_a[-1].runs} vs "
        f"{rs[-1].runs} runs",
    )

    searches = {
        p.stem: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((RESULTS / "evolution-searches").glob("*.json"))
    }
    with (RESULTS / "evolution-runs.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    marker = json.loads((RESULTS / "evolution-test-stage-started.json").read_text("utf-8"))
    summary = (RESULTS / "evolution-summary.md").read_text(encoding="utf-8")
    budgets = all(
        searches[f"random_{s}"]["runs"] == searches[f"evolution_{s}"]["runs"] for s in range(11, 16)
    )
    commits = {s["commit"] for s in searches.values()} | {marker["commit"]}
    hyps = all(f"| H{i} " in summary for i in (10, 11, 12))
    record(
        "6",
        f"the experiment ran as pre-registered (ADR 0023, commit {PREREG_COMMIT}): 10 searches, "
        "equal budgets, 570 runs, H10-H12 judged",
        len(searches) == 10
        and budgets
        and commits == {PREREG_COMMIT}
        and len(rows) == 570
        and hyps,
        f"{len(searches)} searches · equal budgets: {budgets} · commits cited: {sorted(commits)}"
        f" · {len(rows)} runs · hypotheses present: {hyps}",
    )

    # Published experiment rows reproduce, bit for bit: one short test run, one long one.
    checked = []
    for wanted in (("evolution_12", "test", "417"), ("hand", "test_long", "405")):
        row = next(r for r in rows if (r["genome"], r["set"], r["seed"]) == wanted)
        names = [g.path.split(".")[1] for g in E1_GENES.genes]
        genome = E1_GENES.from_dict(
            {
                g.path: (int(row[n]) if g.integer else float(row[n]))
                for g, n in zip(E1_GENES.genes, names, strict=True)
            }
        )
        unlocked = Evaluator(E1_GENES, default, int(row["ticks_asked"]), unlock_test=True)
        (episode,) = unlocked.episodes([genome], [int(row["seed"])])[0]
        checked.append((wanted, episode.state_hash == row["state_hash"], episode.food_collected))
    record(
        "7",
        "published experiment runs reproduce bit for bit (a 1,200-tick and a 10,000-tick run)",
        all(ok for _, ok, _ in checked),
        "; ".join(
            f"{g} {s} seed {seed}: {'same hash' if ok else 'DIFFERENT'}"
            for (g, s, seed), ok, _ in checked
        ),
    )

    sim = Simulation(default)
    start = time.perf_counter()
    sim.run(10_000)
    seconds = time.perf_counter() - start
    record(
        "8",
        "configs/default.toml: 10,000 ticks under 60 s",
        seconds < 60,
        f"{seconds:.1f} s for {sim.tick:,} ticks ({sim.tick / seconds:.0f} TPS)",
    )

    adrs = {
        n: list(Path("docs/decisions").glob(f"{n}-*.md"))
        for n in ("0019", "0020", "0021", "0022", "0023")
    }
    report = Path("docs/Project/REPORT.md").read_text(encoding="utf-8")
    lesson = Path("docs/Learn/StepByStep/06-evolution.html")
    record(
        "9",
        "ADR 0019-0023 recorded; REPORT Part V and lesson 06 written",
        all(adrs.values()) and "# Part V" in report and lesson.exists(),
        f"ADRs present: {[n for n, p in adrs.items() if p]} · Part V: {'# Part V' in report}"
        f" · lesson 06: {lesson.exists()}",
    )

    passed = sum(ok for *_, ok, _ in results)
    lines = [
        "# v1.4.0 acceptance (colony-level evolution, Phase 3)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · {time.strftime('%Y-%m-%d %H:%M')}"
        f" · **{passed}/{len(results)} passed**",
        "",
        "| # | criterion | result | evidence |",
        "|---|---|---|---|",
    ]
    lines += [f"| {n} | {c} | {'✅ PASS' if ok else '❌ FAIL'} | {e} |" for n, c, ok, e in results]
    out = Path("runs/acceptance_v1_4.md")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{passed}/{len(results)} passed -> {out}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
