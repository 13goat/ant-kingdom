"""Phase 1 acceptance check: walks the 11 criteria in docs/Learn/Spec/PHASE1.md §9.

Usage:
    uv run python scripts/acceptance.py            # writes runs/acceptance.md

Every criterion produces PASS or FAIL plus the evidence it was judged on.
Criterion 7 (the graphical window) is checked automatically for "opens, draws,
reacts to every key", but whether it *looks right* needs a human — the report
says so instead of claiming more than was verified.
"""

from __future__ import annotations

import subprocess
import sys
import time
from itertools import pairwise
from pathlib import Path

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import load_config
from antkingdom.core.engine import Simulation
from antkingdom.core.protocols import ListEventSink
from antkingdom.metrics import MemoryMetricSink

CONFIG = "configs/default.toml"
results: list[tuple[str, str, bool, str]] = []


def record(number: str, criterion: str, ok: bool, evidence: str) -> None:
    """Store and print one criterion's verdict."""
    results.append((number, criterion, ok, evidence))
    print(f"[{'PASS' if ok else 'FAIL'}] {number}. {criterion}\n        {evidence}", flush=True)


def sh(*cmd: str) -> tuple[int, str]:
    """Run a command, return (exit code, last line of combined output)."""
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode, lines[-1] if lines else ""


def main() -> None:
    """Run every check, then write the markdown report."""
    cfg = load_config(CONFIG)

    # 1 -----------------------------------------------------------------
    code_t, last_t = sh("uv", "run", "pytest", "-q")
    code_r, last_r = sh("uv", "run", "ruff", "check", ".")
    record(
        "1",
        "pytest passes and ruff is clean",
        code_t == 0 and code_r == 0,
        f"pytest: `{last_t}` · ruff: `{last_r}`",
    )

    # 2 -----------------------------------------------------------------
    a, b = Simulation(cfg), Simulation(cfg)
    first_mismatch = None
    for _ in range(1000):
        a.step()
        b.step()
        if a.state_hash() != b.state_hash() and first_mismatch is None:
            first_mismatch = a.tick
    record(
        "2",
        "seed 42, 1,000 ticks twice: identical hash every tick",
        first_mismatch is None,
        f"1,000/1,000 ticks matched, final hash `{a.state_hash()}`"
        if first_mismatch is None
        else f"first divergence at tick {first_mismatch}",
    )

    # 3 -----------------------------------------------------------------
    src = Path("src/antkingdom")
    leaks = [
        p.relative_to(src).as_posix()
        for p in src.rglob("*.py")
        if "pygame" in p.read_text(encoding="utf-8")
        and not p.relative_to(src).as_posix().startswith("render/")
    ]
    record(
        "3",
        "pygame appears only inside render/",
        not leaks,
        "no leaks (also enforced by tests/test_architecture.py)" if not leaks else str(leaks),
    )

    # 4 + 5 -------------------------------------------------------------
    sink = MemoryMetricSink()
    sim = Simulation(cfg, metrics=sink)
    start = time.perf_counter()
    sim.run(10_000)
    seconds = time.perf_counter() - start
    record(
        "4",
        "headless: 200 ants, 100x100, 10,000 ticks in under 60 s, TPS reported",
        seconds < 60 and sim.tick == 10_000 and cfg.colony.initial_workers == 200,
        f"{seconds:.1f} s = {10_000 / seconds:.0f} TPS "
        f"({cfg.colony.initial_workers} ants, {cfg.world.width}x{cfg.world.height})",
    )

    collected = [s["food_collected"] for t, s in sink.samples]
    at_5000 = next(s["food_collected"] for t, s in sink.samples if t >= 5000)
    monotonic = all(x <= y for x, y in pairwise(collected))
    record(
        "5",
        "food_collected > 0 at tick 5,000 and the cumulative curve never falls",
        at_5000 > 0 and monotonic,
        f"food_collected at tick 5,000 = {at_5000:.0f}; non-decreasing over "
        f"{len(collected)} samples: {monotonic}",
    )

    # 6 -----------------------------------------------------------------
    summary = Path("runs/baseline/summary.md")
    needed = ("food_collected", "avg_trip_ticks", "exploration_coverage", "deaths_total", "tps")
    text = summary.read_text(encoding="utf-8") if summary.is_file() else ""
    record(
        "6",
        "baseline metrics recorded (collected, trip, coverage, deaths, TPS)",
        all(f"| {m} |" in text for m in needed),
        f"{summary} ({'found' if text else 'missing — run scripts/baseline.py'})",
    )

    # 7 -----------------------------------------------------------------
    code_v, last_v = sh("uv", "run", "pytest", "-q", "tests/test_viewer.py")
    record(
        "7",
        "viewer opens, draws, panel + 6 key bindings (automated part)",
        code_v == 0,
        f"tests/test_viewer.py: `{last_v}` · visual check by a person: see TEST_REPORT.md",
    )

    # 8 -----------------------------------------------------------------
    code_e, _ = sh("uv", "run", "antkingdom", "explain", "--ant", "5", "--ticks", "20")
    log = ListEventSink()
    Simulation(cfg, events=log, explain_ants=[5]).run(20)
    decisions = [d for _, k, d in log.events if k == "DECISION"]
    complete = all(
        {"perceived", "action", "reasons"} <= d.keys() and d["reasons"] for d in decisions
    )
    record(
        "8",
        "explain ant 5: a decision record with reasons every tick",
        code_e == 0 and len(decisions) == 20 and complete,
        f"{len(decisions)}/20 ticks logged, every record has perception, action and reasons: "
        f"{complete} (command: `antkingdom explain --ant 5`)",
    )

    # 9 -----------------------------------------------------------------
    straight = Simulation(cfg)
    straight.run(1000)
    half = Simulation(cfg)
    half.run(500)
    resumed = Simulation.from_state(half.to_state())
    resumed.run(500)
    record(
        "9",
        "save at 500 -> load -> run to 1,000 equals running straight to 1,000",
        resumed.state_hash() == straight.state_hash(),
        f"resumed `{resumed.state_hash()}` vs straight `{straight.state_hash()}`",
    )

    # 10 ----------------------------------------------------------------
    events = ListEventSink()
    doomed = Simulation(cfg, events=events)
    doomed.run(10)
    assert doomed.colony.queen is not None
    doomed.colony.kill(doomed.colony.queen, "acceptance_test")
    tick_before = doomed.tick
    doomed.run(10)
    collapsed = [d for _, k, d in events.events if k == "COLONY_COLLAPSED"]
    record(
        "10",
        "queen dies -> simulation ends, with an event",
        doomed.finished_reason == "queen_dead"
        and doomed.tick == tick_before + 1
        and len(collapsed) == 1,
        f"finished_reason={doomed.finished_reason}, ticks after death={doomed.tick - tick_before}"
        f", events={collapsed}",
    )

    # 11 ----------------------------------------------------------------
    adrs = sorted(p.name for p in Path("docs/decisions").glob("[0-9][0-9][0-9][0-9]-*.md"))
    record("11", "at least 3 ADRs in docs/decisions/", len(adrs) >= 3, f"{len(adrs)}: {adrs}")

    # report --------------------------------------------------------------
    passed = sum(ok for _, _, ok, _ in results)
    lines = [
        "# Phase 1 acceptance",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · "
        f"{time.strftime('%Y-%m-%d %H:%M')} · **{passed}/{len(results)} passed**",
        "",
        "| # | criterion | result | evidence |",
        "|---|---|---|---|",
    ]
    for number, criterion, ok, evidence in results:
        lines.append(f"| {number} | {criterion} | {'✅ PASS' if ok else '❌ FAIL'} | {evidence} |")
    out = Path("runs/acceptance.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{passed}/{len(results)} passed -> {out}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
