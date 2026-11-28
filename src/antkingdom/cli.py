"""Command-line entry point: `antkingdom <command>`.

    antkingdom run        open the graphical viewer
    antkingdom headless   run without graphics, write results to a folder
    antkingdom bench      measure speed; compare A* against the greedy baseline
    antkingdom explain    print one ant's decisions and the reasons behind them
    antkingdom show-world print the generated map as text

Every command reads the same TOML config, so a result is always traceable to
the exact experiment that produced it.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from importlib.resources import as_file, files
from pathlib import Path
from typing import Any

from antkingdom import __version__
from antkingdom.config import SimulationConfig, load_config
from antkingdom.core.engine import Simulation
from antkingdom.eventlog import JsonlEventSink
from antkingdom.metrics import CsvMetricSink, MemoryMetricSink
from antkingdom.persistence import load_snapshot, save_snapshot
from antkingdom.textmap import render_world

# Shipped inside the package so an installed `antkingdom` works from any folder.
# configs/default.toml in the repo is the editable copy; a test keeps them identical.
PACKAGED_DEFAULT = ("configs", "default.toml")

# Event kinds written to events.jsonl by default. FOOD_DEPOSITED fires ~once
# per trip (thousands per run), so it is counted in the summary instead.
LOGGED_EVENTS = (
    "FOOD_FOUND",
    "FOOD_SOURCE_DISCOVERED",
    "ANT_DIED",
    "COLONY_COLLAPSED",
    "DECISION",
    "SIGNAL_SENT",
    "SIGNAL_ACTED",
)


# ---------------------------------------------------------------- helpers


def default_config() -> SimulationConfig:
    """The baseline experiment that ships with the program."""
    with as_file(files("antkingdom").joinpath(*PACKAGED_DEFAULT)) as path:
        return load_config(path)


def with_overrides(
    cfg: SimulationConfig, seed: int | None = None, mode: str | None = None
) -> SimulationConfig:
    """Apply command-line overrides, re-validating the result.

    `model_copy(update=...)` skips validation, so `--seed -1` would slip past
    the `ge=0` rule. Rebuilding through `model_validate` keeps every rule live.
    """
    data = cfg.model_dump()
    if seed is not None:
        data["seed"] = seed
    if mode is not None:
        data["colony"]["pathfinding"] = mode
    return SimulationConfig.model_validate(data)


def _load(args: argparse.Namespace) -> SimulationConfig:
    """Load the config named on the command line, applying --seed and --mode."""
    cfg = load_config(args.config) if args.config else default_config()
    return with_overrides(cfg, getattr(args, "seed", None), getattr(args, "mode", None))


def _reject_overrides_with_load(args: argparse.Namespace) -> None:
    """A snapshot already fixes config, seed and mode; silently ignoring flags is a lie.

    Raises:
        ValueError: if --load is combined with --config, --seed or --mode.
    """
    clashing = [
        flag
        for flag, value in (("--config", args.config), ("--seed", args.seed), ("--mode", args.mode))
        if value is not None
    ]
    if args.load and clashing:
        raise ValueError(
            f"{', '.join(clashing)} cannot be combined with --load: "
            "the snapshot already fixes the config, seed and mode"
        )


def _brain(args: argparse.Namespace, cfg: SimulationConfig) -> Any:
    """The learned worker brain from --brain, or None for the rule-based policy (Phase 4).

    The brain samples its options from its own stream, seeded by --brain-seed
    (default: the evaluation seed of this map, so a run reproduces a published score).
    """
    if not getattr(args, "brain", None):
        return None
    if args.load:
        raise ValueError(
            "--brain cannot be combined with --load: a snapshot does not hold the brain's "
            "random stream, so resuming would not continue the same run"
        )
    from antkingdom.learning import NetworkPolicy, load_weights
    from antkingdom.learning.evaluate import eval_sample_seed

    seed = args.brain_seed if args.brain_seed is not None else eval_sample_seed(cfg.seed)
    weights = load_weights(args.brain)
    print(f"brain {args.brain} (digest {weights.digest()}), sampling seed {seed}")
    return NetworkPolicy(cfg, weights, sample_seed=seed)


def _ant_ids(text: str | None) -> list[int]:
    """Parse "5,12,40" into [5, 12, 40]."""
    if not text:
        return []
    try:
        return [int(part) for part in text.split(",") if part.strip()]
    except ValueError as exc:
        raise SystemExit(f"--explain expects comma-separated ant ids, got {text!r}") from exc


def _git_commit() -> str | None:
    """The current commit hash, if this is a git checkout. Results cite it."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


def _timed_run(sim: Simulation, ticks: int) -> tuple[int, float]:
    """Run up to `ticks`, returning (ticks executed, wall seconds)."""
    start = time.perf_counter()
    executed = sim.run(ticks)
    return executed, time.perf_counter() - start


def _fmt(sample: dict[str, float]) -> str:
    """One-line human summary of a metrics sample."""
    return (
        f"tick {int(sample['tick'])}  pop {int(sample['population'])}  "
        f"stored {int(sample['food_stored'])}  deaths {int(sample['deaths_total'])}  "
        f"avg trip {sample['avg_trip_ticks']:.1f}  coverage {sample['exploration_coverage']:.0%}"
    )


# --------------------------------------------------------------- commands


def cmd_headless(args: argparse.Namespace) -> int:
    """Run without graphics and write metrics, events, summary and snapshot."""
    explain = _ant_ids(args.explain)
    _reject_overrides_with_load(args)
    if args.load:
        _brain(args, default_config())  # refuses --brain with --load
    if args.ticks is not None and args.ticks < 0:
        raise ValueError(f"--ticks must be >= 0, got {args.ticks}")
    cfg_source = f"snapshot:{args.load}" if args.load else (args.config or "built-in default")
    # Microseconds: two runs started in the same second must not share a folder.
    out = Path(args.out or f"runs/{datetime.now(UTC):%Y%m%d-%H%M%S-%f}")
    out.mkdir(parents=True, exist_ok=True)

    metrics = CsvMetricSink(out / "metrics.csv", extra_columns=("deaths_starvation",))
    events = JsonlEventSink(out / "events.jsonl", kinds=LOGGED_EVENTS)
    try:
        if args.load:
            sim = load_snapshot(args.load, metrics=metrics, events=events, explain_ants=explain)
        else:
            cfg = _load(args)
            sim = Simulation(
                cfg, metrics=metrics, events=events, explain_ants=explain, policy=_brain(args, cfg)
            )
        ticks = args.ticks if args.ticks is not None else sim.cfg.engine.max_ticks
        start_tick = sim.tick

        print(
            f"antkingdom {__version__} · seed {sim.cfg.seed} · "
            f"{sim.cfg.colony.pathfinding} · {ticks} ticks -> {out}"
        )
        executed, seconds = _timed_run(sim, ticks)
        final = sim.sample()
        if sim.tick % sim.cfg.metrics.sample_interval:
            metrics.record(sim.tick, final)  # the engine only samples on the interval
    finally:
        metrics.close()
        events.close()

    snapshot = save_snapshot(sim, out / "snapshot.json")
    tps = executed / seconds if seconds > 0 else 0.0
    summary: dict[str, Any] = {
        "version": __version__,
        "git_commit": _git_commit(),
        "config_source": cfg_source,
        "brain": args.brain,
        "brain_seed": getattr(sim.policy, "sample_seed", None),
        "seed": sim.cfg.seed,
        "pathfinding": sim.cfg.colony.pathfinding,
        "start_tick": start_tick,
        "ticks_run": executed,
        "final_tick": sim.tick,
        "finished_reason": sim.finished_reason,
        "wall_seconds": round(seconds, 3),
        "ticks_per_second": round(tps, 1),
        "state_hash": sim.state_hash(),
        "path_cache": {"hits": sim.navigator.cache.hits, "misses": sim.navigator.cache.misses},
        "event_counts": dict(events.counts),
        "final_metrics": final,
        "config": sim.cfg.model_dump(mode="json"),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (out / "config.json").write_text(
        json.dumps(sim.cfg.model_dump(mode="json"), indent=2), encoding="utf-8"
    )

    print(_fmt(final))
    print(f"{executed} ticks in {seconds:.2f}s = {tps:.0f} TPS · hash {sim.state_hash()}")
    if sim.finished_reason:
        print(f"colony collapsed: {sim.finished_reason}")
    print(f"wrote {out / 'metrics.csv'}, events.jsonl, summary.json, {snapshot.name}")
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    """Time headless runs and compare navigation modes on the same world."""
    modes = ["astar", "greedy"] if args.mode == "both" else [args.mode]
    base = with_overrides(
        load_config(args.config) if args.config else default_config(), seed=args.seed
    )
    ticks = args.ticks if args.ticks is not None else base.engine.max_ticks

    results: list[dict[str, Any]] = []
    print(
        f"bench · seed {base.seed} · {base.colony.initial_workers} ants · "
        f"{base.world.width}x{base.world.height} · {ticks} ticks"
    )
    print(
        f"{'mode':<8}{'seconds':>9}{'TPS':>8}{'collected':>11}{'avg trip':>10}"
        f"{'coverage':>10}{'deaths':>8}"
    )
    for mode in modes:
        sim = Simulation(with_overrides(base, mode=mode))
        executed, seconds = _timed_run(sim, ticks)
        sample = sim.sample()
        row = {
            "mode": mode,
            "ticks": executed,
            "seconds": round(seconds, 3),
            "tps": round(executed / seconds, 1) if seconds else 0.0,
            "food_collected": int(sample["food_collected"]),
            "avg_trip_ticks": round(sample["avg_trip_ticks"], 2),
            "exploration_coverage": round(sample["exploration_coverage"], 4),
            "deaths": int(sample["deaths_total"]),
            "state_hash": sim.state_hash(),
        }
        results.append(row)
        print(
            f"{mode:<8}{row['seconds']:>9.2f}{row['tps']:>8.0f}{row['food_collected']:>11}"
            f"{row['avg_trip_ticks']:>10.1f}{row['exploration_coverage']:>10.0%}"
            f"{row['deaths']:>8}"
        )

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": __version__,
            "git_commit": _git_commit(),
            "seed": base.seed,
            "ticks": ticks,
            "results": results,
        }
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"wrote {out}")
    return 0


def cmd_explain(args: argparse.Namespace) -> int:
    """Print one ant's decision records: what it saw, what it chose, and why."""
    log = MemoryEventLog()
    sim = Simulation(_load(args), events=log, explain_ants=[args.ant])
    if not any(ant.id == args.ant for ant in sim.colony.workers):
        print(f"no worker with id {args.ant} (workers are 1..{len(sim.colony.workers)})")
        return 2
    sim.run(args.ticks)
    shown = 0
    for tick, kind, data in log.events:
        if kind != "DECISION":
            continue
        if args.every and tick % args.every:
            continue
        p = data["perceived"]
        print(
            f"tick {tick} · ant {data['ant']} · {data['action']}"
            + (f" -> {tuple(data['goal'])}" if data["goal"] else "")
            + f" · next task {data['next_task']}"
        )
        print(
            f"  at {tuple(p['position'])}  energy {p['energy_ratio']:.0%}  "
            f"carrying {p['carrying']}  remembered food {p['remembered_food']}"
        )
        if "trail_here" in p:
            print(f"  trail here {p['trail_here']}  uphill {p['trail_step']}")
        for msg in p.get("inbox", []):
            print(f"  heard ant {msg['from']}: {msg['kind']} {msg['payload']}")
        for reason in data["reasons"]:
            print(f"    - {reason}")
        shown += 1
    print(f"({shown} decisions shown)")
    return 0


class MemoryEventLog:
    """Unbounded in-memory event list, for the short `explain` command."""

    def __init__(self) -> None:
        self.events: list[tuple[int, str, dict[str, Any]]] = []

    def emit(self, tick: int, kind: str, data: dict[str, Any]) -> None:
        self.events.append((tick, kind, data))


def cmd_show_world(args: argparse.Namespace) -> int:
    """Print the generated map as text."""
    sim = Simulation(_load(args))
    if args.ticks:
        sim.run(args.ticks)
    ants = [(a.x, a.y) for a in sim.colony.workers if a.alive] if args.ticks else []
    print(render_world(sim.world, ants))
    print(f"seed={sim.cfg.seed}  tick={sim.tick}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Open the graphical viewer."""
    # Imported here so every other command works on machines without a display.
    from antkingdom.render.viewer import Viewer

    explain = _ant_ids(args.explain)
    _reject_overrides_with_load(args)
    if args.load:
        _brain(args, default_config())  # refuses --brain with --load
        sim = load_snapshot(args.load, metrics=MemoryMetricSink(), explain_ants=explain)
    else:
        cfg = _load(args)
        sim = Simulation(
            cfg, metrics=MemoryMetricSink(), explain_ants=explain, policy=_brain(args, cfg)
        )
    viewer = Viewer(
        sim,
        save_path=Path(args.save_path),
        max_frames=args.frames,
        screenshot=Path(args.screenshot) if args.screenshot else None,
    )
    viewer.run()
    return 0


# ------------------------------------------------------------------ parser


def build_parser() -> argparse.ArgumentParser:
    """Define every command and option."""
    parser = argparse.ArgumentParser(
        prog="antkingdom", description="Ant Kingdom AI Sandbox — Phase 1"
    )
    parser.add_argument("--version", action="version", version=f"antkingdom {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def brain_options(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "--brain", help="a learned worker brain (.npz, Phase 4) instead of the rules"
        )
        p.add_argument("--brain-seed", type=int, help="the brain's sampling seed")

    def common(p: argparse.ArgumentParser, ticks: int | None) -> None:
        p.add_argument("--config", help="TOML experiment file (default: the built-in baseline)")
        p.add_argument("--seed", type=int, help="override the config seed")
        p.add_argument("--mode", choices=["astar", "greedy"], help="override the pathfinding mode")
        p.add_argument("--ticks", type=int, default=ticks, help="ticks to simulate")

    run = sub.add_parser("run", help="open the graphical viewer")
    common(run, None)
    run.add_argument("--load", help="start from a snapshot file")
    run.add_argument("--explain", help="comma-separated ant ids to explain in the panel")
    run.add_argument("--save-path", default="saves/quicksave.json", help="file for S / L keys")
    run.add_argument("--frames", type=int, default=0, help="quit after N frames (0 = never)")
    run.add_argument("--screenshot", help="save the final frame as a PNG")
    brain_options(run)
    run.set_defaults(func=cmd_run)

    headless = sub.add_parser("headless", help="run without graphics, write results")
    common(headless, None)
    headless.add_argument("--out", help="output folder (default runs/<timestamp>)")
    headless.add_argument("--load", help="resume from a snapshot file")
    headless.add_argument("--explain", help="comma-separated ant ids to log decisions for")
    brain_options(headless)
    headless.set_defaults(func=cmd_headless)

    bench = sub.add_parser("bench", help="measure speed and compare navigation modes")
    bench.add_argument("--config", help="TOML experiment file (default: built-in baseline)")
    bench.add_argument("--seed", type=int)
    bench.add_argument("--ticks", type=int)
    bench.add_argument("--mode", choices=["astar", "greedy", "both"], default="both")
    bench.add_argument("--out", help="write results as JSON")
    bench.set_defaults(func=cmd_bench)

    explain = sub.add_parser("explain", help="print one ant's decisions with reasons")
    common(explain, 30)
    explain.add_argument("--ant", type=int, default=1, help="worker id")
    explain.add_argument("--every", type=int, default=0, help="only every Nth tick")
    explain.set_defaults(func=cmd_explain)

    show = sub.add_parser("show-world", help="print the map as text")
    common(show, 0)
    show.set_defaults(func=cmd_show_world)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and run the chosen command. Returns the exit code."""
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
