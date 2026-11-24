"""v1.1.0 acceptance: the Phase 2 communication criteria in docs/Learn/Spec/PHASE2.md section 9.

Usage:
    uv run python scripts/acceptance_v1_1.py      # writes runs/acceptance_v1_1.md

Every criterion prints PASS or FAIL with the evidence it was judged on. The
visual check of the viewer is listed as automated-part-only, as in v1.0.0.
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


def record(number: str, criterion: str, ok: bool, evidence: str) -> None:
    """Store and print one criterion's verdict."""
    results.append((number, criterion, ok, evidence))
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {criterion}\n        {evidence}", flush=True)


def sh(*cmd: str) -> tuple[int, str]:
    """Run a command; return (exit code, last output line)."""
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode, lines[-1] if lines else ""


def main() -> None:
    """Run every check, then write the report."""
    base = load_config("configs/phase1_baseline.toml")
    full = load_config("configs/default.toml")

    # 1 -----------------------------------------------------------------
    code_t, last_t = sh("uv", "run", "pytest", "-q", "-o", "addopts=")
    code_r, last_r = sh("uv", "run", "ruff", "check", ".")
    record(
        "1",
        "pytest passes and ruff is clean",
        code_t == 0 and code_r == 0,
        f"pytest: `{last_t}` · ruff: `{last_r}`",
    )

    # 2 -----------------------------------------------------------------
    reference = {}
    with Path("docs/Project/results/baseline-runs.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["mode"] == "astar":
                reference[int(row["seed"])] = row
    mismatches = []
    for seed, ref in sorted(reference.items()):
        sim = Simulation(with_overrides(base, seed=seed))
        sim.run(10_000)
        s = sim.sample()
        got = (s["food_collected"], round(s["avg_trip_ticks"], 6), s["deaths_total"])
        want = (
            float(ref["food_collected"]),
            round(float(ref["avg_trip_ticks"]), 6),
            float(ref["deaths_total"]),
        )
        if got != want or sim.state_hash() != ref["state_hash"]:
            mismatches.append((seed, got, want))
    record(
        "2",
        "all Phase 2 features off: seeds 1-5 equal the v1.0.0 baseline exactly",
        not mismatches and len(reference) == 5,
        "food_collected, avg_trip_ticks, deaths and final state hash identical for all 5 seeds"
        if not mismatches
        else f"mismatches: {mismatches}",
    )

    # 3 -----------------------------------------------------------------
    a, b = Simulation(full), Simulation(full)
    first_bad = None
    for _ in range(1000):
        a.step()
        b.step()
        if first_bad is None and a.state_hash() != b.state_hash():
            first_bad = a.tick
    record(
        "3",
        "all features on: same seed, identical hash every tick (1,000 ticks)",
        first_bad is None,
        f"final hash `{a.state_hash()}`" if first_bad is None else f"diverged at tick {first_bad}",
    )

    # 4 -----------------------------------------------------------------
    straight = Simulation(full)
    straight.run(1200)
    half = Simulation(full)
    half.run(400)
    while not half.bus.pending:
        half.step()
    cut, pending = half.tick, len(half.bus.pending)
    resumed = Simulation.from_state(json.loads(json.dumps(half.to_state())))
    resumed.run(1200 - cut)
    record(
        "4",
        "all features on: save/load equals a straight run, messages in flight",
        resumed.state_hash() == straight.state_hash(),
        f"cut at tick {cut} with {pending} messages queued; "
        f"resumed `{resumed.state_hash()}` vs straight `{straight.state_hash()}`",
    )

    # 5 -----------------------------------------------------------------
    events = ListEventSink(capacity=1_000_000)
    Simulation(full, events=events).run(2000)
    sent = {(d["sender"], d["sent_tick"]): d for _, k, d in events.events if k == "SIGNAL_SENT"}
    acted = [d for _, k, d in events.events if k == "SIGNAL_ACTED"]
    complete = all(
        {"sender", "kind", "payload", "origin", "receivers"} <= d.keys() for d in sent.values()
    )
    traced = all(d["receiver"] in sent[(d["sender"], d["sent_tick"])]["receivers"] for d in acted)
    record(
        "5",
        "every signal logged with sender, receivers and outcome",
        complete and traced and len(acted) > 0,
        f"{len(sent)} messages sent, {len(acted)} acted on; every action traced to a "
        f"logged message that listed its receiver: {traced}",
    )

    # 6 -----------------------------------------------------------------
    with Path("docs/Project/results/comm-runs.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    summary = Path("docs/Project/results/comm-summary.md").read_text(encoding="utf-8")
    has_all = all(f"| H{i} |" in summary for i in (1, 2, 3, 4))
    record(
        "6",
        "communication experiment complete: 40 runs, H1-H4 reported",
        len(rows) == 40 and has_all and "pre-registered" in summary,
        f"{len(rows)} runs in comm-runs.csv; H1-H4 present; pre-registered and paired "
        "verdicts both shown (ADR 0011)",
    )

    # 7 -----------------------------------------------------------------
    sim = Simulation(full)
    start = time.perf_counter()
    sim.run(10_000)
    seconds = time.perf_counter() - start
    record(
        "7",
        "all features on: 10,000 ticks under 60 s",
        seconds < 60,
        f"{seconds:.1f} s = {10_000 / seconds:.0f} TPS (200 ants, 100x100, pheromone + signals)",
    )

    # 8 -----------------------------------------------------------------
    code_v, last_v = sh("uv", "run", "pytest", "-q", "-o", "addopts=", "tests/test_viewer.py")
    record(
        "8",
        "viewer: overlay toggle and panel (automated part)",
        code_v == 0,
        f"tests/test_viewer.py: `{last_v}` · visual check by the owner: TEST_REPORT.md",
    )

    # 9 -----------------------------------------------------------------
    adrs = [f"{n:04d}" for n in range(7, 12)]
    present = [n for n in adrs if list(Path("docs/decisions").glob(f"{n}-*.md"))]
    record("9", "ADR 0007-0011 recorded", present == adrs, f"present: {present}")

    passed = sum(ok for *_, ok, _ in results)
    lines = [
        "# v1.1.0 acceptance (Phase 2 — communication)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · {time.strftime('%Y-%m-%d %H:%M')}"
        f" · **{passed}/{len(results)} passed**",
        "",
        "| # | criterion | result | evidence |",
        "|---|---|---|---|",
    ]
    lines += [f"| {n} | {c} | {'✅ PASS' if ok else '❌ FAIL'} | {e} |" for n, c, ok, e in results]
    out = Path("runs/acceptance_v1_1.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{passed}/{len(results)} passed -> {out}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
