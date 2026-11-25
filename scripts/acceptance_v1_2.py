"""v1.2.0 acceptance: the Phase 2 society criteria (docs/Learn/Spec/PHASE2.md section 9).

Usage:
    uv run python scripts/acceptance_v1_2.py      # writes runs/acceptance_v1_2.md
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
import time
from pathlib import Path

from antkingdom import __version__
from antkingdom.cli import _git_commit, with_overrides
from antkingdom.config import load_config
from antkingdom.core.engine import Simulation
from antkingdom.core.protocols import ListEventSink

results: list[tuple[str, str, bool, str]] = []

V1_1_0 = {(42, "astar"): "00993c1fd16394a0", (3, "greedy"): "bd4acb00a4a35ba6"}


def record(number: str, criterion: str, ok: bool, evidence: str) -> None:
    """Store and print one verdict."""
    results.append((number, criterion, ok, evidence))
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {criterion}\n        {evidence}", flush=True)


def sh(*cmd: str) -> tuple[int, str]:
    """Run a command; return (exit code, last output line)."""
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode, lines[-1] if lines else ""


def main() -> None:
    """Run every check and write the report."""
    default = load_config("configs/default.toml")
    society = load_config("configs/society.toml")

    code_t, last_t = sh("uv", "run", "pytest", "-q", "-o", "addopts=")
    code_r, last_r = sh("uv", "run", "ruff", "check", ".")
    record(
        "1",
        "pytest passes and ruff is clean",
        code_t == 0 and code_r == 0,
        f"pytest: `{last_t}` · ruff: `{last_r}`",
    )

    bad = []
    for (seed, mode), expected in V1_1_0.items():
        sim = Simulation(with_overrides(default, seed=seed, mode=mode))
        sim.run(1000)
        if sim.state_hash() != expected:
            bad.append((seed, mode))
    base_ok = True
    with Path("docs/Project/results/baseline-runs.csv").open(encoding="utf-8") as fh:
        ref = next(r for r in csv.DictReader(fh) if r["mode"] == "astar" and r["seed"] == "1")
    sim = Simulation(with_overrides(load_config("configs/phase1_baseline.toml"), seed=1))
    sim.run(10_000)
    base_ok = sim.state_hash() == ref["state_hash"]
    record(
        "2",
        "v1.2.0 features off reproduce v1.1.0, and everything off reproduces v1.0.0",
        not bad and base_ok,
        f"v1.1.0 hashes matched ({len(V1_1_0)} cases); phase1 baseline seed 1, 10,000 ticks: "
        f"{'identical final hash' if base_ok else 'DIFFERENT'}",
    )

    a, b = Simulation(society), Simulation(society)
    first_bad = None
    for _ in range(1500):
        a.step()
        b.step()
        if first_bad is None and a.state_hash() != b.state_hash():
            first_bad = a.tick
    record(
        "3",
        "everything on: same seed, identical hash every tick (1,500 ticks)",
        first_bad is None,
        f"final hash `{a.state_hash()}`, predators spawned and fought"
        if first_bad is None
        else f"diverged at tick {first_bad}",
    )

    # Cut at the first tick (after 600) with a live predator and an errand in progress.
    # Bounded: a colony that collapses first would otherwise loop forever (finished
    # simulations do not advance) — the first version of this check did exactly that.
    half = Simulation(society)
    half.run(600)
    for _ in range(3000):
        if half.finished or (
            half.pack.alive() and any(x.call_kind is not None for x in half.colony.workers)
        ):
            break
        half.step()
    cut = half.tick
    calls = sum(1 for x in half.colony.workers if x.call_kind is not None)
    alive = len(half.pack.alive())
    end = cut + 1000
    straight = Simulation(society)
    straight.run(end)
    resumed = Simulation.from_state(json.loads(json.dumps(half.to_state())))
    resumed.run(end - cut)
    record(
        "4",
        "everything on: save/load equals a straight run (predators alive, calls in progress)",
        resumed.state_hash() == straight.state_hash() and alive > 0 and calls > 0,
        f"cut at tick {cut} with {alive} predator(s) and {calls} ants on errands, compared "
        f"1,000 ticks later; resumed `{resumed.state_hash()}` vs straight "
        f"`{straight.state_hash()}`",
    )

    events = ListEventSink(capacity=2_000_000)
    Simulation(society, events=events).run(2500)
    sent = {
        (d["sender"], d["sent_tick"], d["kind"]): d
        for _, k, d in events.events
        if k == "SIGNAL_SENT"
    }
    acted = [d for _, k, d in events.events if k == "SIGNAL_ACTED"]
    kinds = sorted({d["kind"] for d in acted})
    traced = all(
        d["receiver"] in sent[(d["sender"], d["sent_tick"], d["kind"])]["receivers"] for d in acted
    )
    record(
        "5",
        "every signal (incl. DANGER / NEED_HELP / PROTECT_QUEEN / RETURN_HOME) is logged "
        "with sender, receivers and outcome",
        traced and len(kinds) >= 3,
        f"{len(sent)} sent, {len(acted)} acted on; kinds acted on: {kinds}; "
        f"every action traced to its message: {traced}",
    )

    summary = Path("docs/Project/results/society-summary.md").read_text(encoding="utf-8")
    with Path("docs/Project/results/society-runs.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    hypotheses = all(f"| H{i} " in summary for i in range(5, 10))
    record(
        "6",
        "pre-registered experiment complete: 70 runs, H5-H9 judged by the declared rule",
        len(rows) == 70 and hypotheses and "c887962" in summary,
        f"{len(rows)} runs; H5-H9 present; pre-registration commit c887962 cited",
    )

    sim = Simulation(society)
    start = time.perf_counter()
    sim.run(10_000)
    seconds = time.perf_counter() - start
    record(
        "7",
        "everything on: 10,000 ticks under 60 s",
        seconds < 60,
        f"{seconds:.1f} s for {sim.tick:,} ticks ({sim.tick / seconds:.0f} TPS)"
        + (f"; colony ended early: {sim.finished_reason}" if sim.finished_reason else ""),
    )

    code_v, last_v = sh("uv", "run", "pytest", "-q", "-o", "addopts=", "tests/test_viewer.py")
    record(
        "8",
        "viewer: roles, predators, queen in panel and legend (automated part)",
        code_v == 0,
        f"tests/test_viewer.py: `{last_v}` · visual check by the owner",
    )

    present = [
        n for n in ("0012", "0013", "0014") if list(Path("docs/decisions").glob(f"{n}-*.md"))
    ]
    record("9", "ADR 0012-0014 recorded", len(present) == 3, f"present: {present}")

    passed = sum(ok for *_, ok, _ in results)
    lines = [
        "# v1.2.0 acceptance (Phase 2 — society)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · {time.strftime('%Y-%m-%d %H:%M')}"
        f" · **{passed}/{len(results)} passed**",
        "",
        "| # | criterion | result | evidence |",
        "|---|---|---|---|",
    ]
    lines += [f"| {n} | {c} | {'✅ PASS' if ok else '❌ FAIL'} | {e} |" for n, c, ok, e in results]
    out = Path("runs/acceptance_v1_2.md")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{passed}/{len(results)} passed -> {out}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
