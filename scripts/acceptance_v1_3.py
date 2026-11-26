"""v1.3.0 acceptance: calibrated predators (ADR 0013 rev 2-7) and the society re-run R5 (ADR 0018).

Usage:
    uv run python scripts/acceptance_v1_3.py      # writes runs/acceptance_v1_3.md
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
from antkingdom.config import load_config
from antkingdom.core.engine import Simulation

results: list[tuple[str, str, bool, str]] = []
RESULTS = Path("docs/Project/results")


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


def published(csv_name: str, condition: str, seed: int) -> str:
    """The state hash a published experiment recorded for one run."""
    with (RESULTS / csv_name).open(encoding="utf-8") as fh:
        row = next(
            r for r in csv.DictReader(fh) if r["condition"] == condition and r["seed"] == str(seed)
        )
    return row["state_hash"]


def rerun(module: ModuleType, condition: str, seed: int) -> str:
    """Re-run one experiment run from its own script's config builder."""
    sim = Simulation(module.build(condition, seed))
    sim.run(10_000)
    return sim.state_hash()


def main() -> None:
    """Run every check and write the report."""
    society = load_config("configs/society.toml")

    code_t, last_t = sh("uv", "run", "pytest", "-q", "-o", "addopts=")
    code_r, last_r = sh("uv", "run", "ruff", "check", ".")
    record(
        "1",
        "pytest passes (incl. pinned Phase 1, v1.1.0, v1.2.1 and R2 hashes) and ruff is clean",
        code_t == 0 and code_r == 0,
        f"pytest: `{last_t}` · ruff: `{last_r}`",
    )

    # Published experiments still reproduce, bit for bit, from their own scripts.
    cases = [
        ("v1.2.0", "experiment_society", "society-runs.csv", "E2_queen_on", 4),
        ("R2", "experiment_society_r2", "society-r2-runs.csv", "E1_soldier0.1", 6),
        ("R5", "experiment_society_r5", "society-r5-runs.csv", "E1_soldier0.2", 3),
        ("R5", "experiment_society_r5", "society-r5-runs.csv", "E2_queen_on", 7),
    ]
    checked = []
    for label, name, csv_name, condition, seed in cases:
        got = rerun(script(name), condition, seed)
        checked.append((label, condition, seed, got == published(csv_name, condition, seed)))
    record(
        "2",
        "published runs reproduce bit for bit (v1.2.0, R2: new switches off; R5: on)",
        all(ok for *_, ok in checked),
        "; ".join(
            f"{lab} {c} seed {s}: {'same hash' if ok else 'DIFFERENT'}" for lab, c, s, ok in checked
        ),
    )

    r5 = script("experiment_society_r5")
    keys = {k: getattr(society.danger, k) for k in r5.PREDATORS}
    record(
        "3",
        "configs/society.toml predator settings equal the pre-registered R5 settings (ADR 0018)",
        keys == r5.PREDATORS,
        "all 15 danger fields equal"
        if keys == r5.PREDATORS
        else f"differs: {[k for k in keys if keys[k] != r5.PREDATORS[k]]}",
    )

    a, b = Simulation(society), Simulation(society)
    first_bad = None
    for _ in range(2000):
        a.step()
        b.step()
        if first_bad is None and a.state_hash() != b.state_hash():
            first_bad = a.tick
    record(
        "4",
        "everything on: same seed, identical hash every tick (2,000 ticks)",
        first_bad is None,
        f"final hash `{a.state_hash()}`" if first_bad is None else f"diverged at tick {first_bad}",
    )

    # Cut while a predator is eating (handling) — the newest state — and compare later.
    half = Simulation(society)
    half.run(600)
    for _ in range(5000):
        if half.finished or any(p.busy > 0 and p.kills > 0 for p in half.pack.alive()):
            break
        half.step()
    cut = half.tick
    eating = sum(1 for p in half.pack.alive() if p.busy > 0 and p.kills > 0)
    end = cut + 1000
    straight = Simulation(society)
    straight.run(end)
    resumed = Simulation.from_state(json.loads(json.dumps(half.to_state())))
    resumed.run(end - cut)
    record(
        "5",
        "everything on: save/load equals a straight run (cut while a predator is eating)",
        resumed.state_hash() == straight.state_hash() and eating > 0,
        f"cut at tick {cut} with {eating} predator(s) eating, compared 1,000 ticks later; "
        f"resumed `{resumed.state_hash()}` vs straight `{straight.state_hash()}`",
    )

    code_a, last_a = sh(
        "uv", "run", "python", "scripts/audit_predation.py", "--seeds", "3", "--ticks", "10"
    )
    record(
        "6",
        "the audit tool refuses the experiment's seeds 1-10",
        code_a != 0 and "seeds 1-10" in last_a,
        f"exit {code_a}: `{last_a}`",
    )

    summary = (RESULTS / "society-r5-summary.md").read_text(encoding="utf-8")
    with (RESULTS / "society-r5-runs.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    hyps = all(f"| H{i}-R5 " in summary for i in range(5, 9))
    record(
        "7",
        "R5 complete: 50 runs, H5-R5..H8-R5 judged, pre-registration commit 8a40dfb cited",
        len(rows) == 50 and hyps and "8a40dfb" in summary,
        f"{len(rows)} runs; hypotheses present: {hyps}",
    )

    sim = Simulation(society)
    start = time.perf_counter()
    sim.run(10_000)
    seconds = time.perf_counter() - start
    record(
        "8",
        "everything on: 10,000 ticks under 60 s",
        seconds < 60,
        f"{seconds:.1f} s for {sim.tick:,} ticks ({sim.tick / seconds:.0f} TPS)"
        + (f"; colony ended early: {sim.finished_reason}" if sim.finished_reason else ""),
    )

    adrs = {
        n: list(Path("docs/decisions").glob(f"{n}-*.md")) for n in ("0015", "0016", "0017", "0018")
    }
    unsealed = all(
        paths and "Unsealed 2026-11-26" in paths[0].read_text(encoding="utf-8")
        for n, paths in adrs.items()
        if n != "0018"
    )
    report = Path("docs/Project/REPORT.md").read_text(encoding="utf-8")
    record(
        "9",
        "ADR 0015-0018 recorded; R2-R4 unsealed and reported after R5 (REPORT Part IV, section 30)",
        all(adrs.values()) and unsealed and "## 30. Side notes" in report,
        f"ADRs present: {[n for n, p in adrs.items() if p]}; unsealing recorded: {unsealed}",
    )

    passed = sum(ok for *_, ok, _ in results)
    lines = [
        "# v1.3.0 acceptance (calibrated predators, society re-run R5)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · {time.strftime('%Y-%m-%d %H:%M')}"
        f" · **{passed}/{len(results)} passed**",
        "",
        "| # | criterion | result | evidence |",
        "|---|---|---|---|",
    ]
    lines += [f"| {n} | {c} | {'✅ PASS' if ok else '❌ FAIL'} | {e} |" for n, c, ok, e in results]
    out = Path("runs/acceptance_v1_3.md")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{passed}/{len(results)} passed -> {out}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
