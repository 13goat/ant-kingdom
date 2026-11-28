"""v1.5.0 acceptance: a learned worker brain (Phase 4, ADR 0024-0028).

Usage:
    uv run python scripts/acceptance_v1_5.py      # writes runs/acceptance_v1_5.md
"""

from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import ModuleType

from antkingdom import __version__
from antkingdom.cli import _git_commit
from antkingdom.config import load_config
from antkingdom.core.engine import Simulation
from antkingdom.evolution.fitness import run_episode
from antkingdom.learning import NetworkPolicy, RulesThroughOptions, load_weights
from antkingdom.learning.evaluate import Pool, eval_sample_seed

results: list[tuple[str, str, bool, str]] = []
RESULTS = Path("docs/Project/results/rl-experiment")
PREREG_COMMIT = "cba0426"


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
    """Import scripts/<name>.py as a module."""
    spec = importlib.util.spec_from_file_location(name, Path("scripts") / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    """Run every check and write the report."""
    evolved = load_config("configs/evolved.toml")

    code_t, last_t = sh("uv", "run", "pytest", "-q", "-o", "addopts=")
    code_r, last_r = sh("uv", "run", "ruff", "check", ".")
    record(
        "1",
        "pytest passes (incl. every pinned hash since v1.0.0) and ruff is clean",
        code_t == 0 and code_r == 0,
        f"pytest: `{last_t}` · ruff: `{last_r}`",
    )

    # The interface loses nothing: the rules through the 9 options = the rules, full size.
    plain = Simulation(evolved)
    routed = Simulation(evolved, policy=RulesThroughOptions(evolved))
    plain.run(1200)
    routed.run(1200)
    record(
        "2",
        "the rules routed through the 9 options reproduce the evolved rules (1,200 ticks)",
        plain.state_hash() == routed.state_hash(),
        f"hash {plain.state_hash()} = {routed.state_hash()} · food {plain.colony.collected_total}",
    )

    # A published brain runs without PyTorch.
    brain = RESULTS / "brain-seed2-u040.npz"
    code = (
        "import sys; sys.modules['torch'] = None\n"
        "from antkingdom.config import load_config\n"
        "from antkingdom.core.engine import Simulation\n"
        "from antkingdom.learning import NetworkPolicy, load_weights\n"
        "cfg = load_config('configs/evolved.toml')\n"
        f"w = load_weights(r'{brain}')\n"
        "s = Simulation(cfg, policy=NetworkPolicy(cfg, w, 1_000_042)); s.run(200)\n"
        "print(w.digest(), s.colony.collected_total)\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    record(
        "3",
        "a published brain runs with PyTorch blocked (the viewer and deploy need no torch)",
        proc.returncode == 0 and proc.stdout.startswith("c0bd240ca8bd8357"),
        f"exit {proc.returncode} · `{proc.stdout.strip() or proc.stderr.strip()[-120:]}`",
    )

    # The published experiment re-runs exactly: rules, hand-set rules and a brain, on test maps.
    with (RESULTS / "runs.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    selection = json.loads((RESULTS / "selection.json").read_text(encoding="utf-8"))

    def row(brain_name: str, which: str, seed: int) -> dict[str, str]:
        return next(
            r for r in rows if (r["brain"], r["set"], int(r["map"])) == (brain_name, which, seed)
        )

    checks = []
    for name, seed in (("evolved", 437), ("hand", 445), ("rl_3", 452), ("imitation", 440)):
        cfg = load_config(f"configs/{'default' if name == 'hand' else 'evolved'}.toml")
        cfg = cfg.model_copy(update={"seed": seed})
        policy = None
        if name.startswith("rl_"):
            s = name[3:]
            u = selection["seeds"][s]["chosen_update"]
            policy = NetworkPolicy(
                cfg, load_weights(RESULTS / f"brain-seed{s}-u{u:03d}.npz"), eval_sample_seed(seed)
            )
        elif name == "imitation":
            w = load_weights("docs/Project/results/rl-step2/imitation-brain.npz")
            policy = NetworkPolicy(cfg, w, eval_sample_seed(seed))
        e = run_episode(cfg, 1200, policy=policy)
        want = row(name, "test", seed)
        checks.append((name, seed, e.state_hash == want["state_hash"], e.food_collected))
    record(
        "4",
        "published test episodes re-run bit for bit (evolved, hand-set, an RL brain, imitation)",
        all(ok for _, _, ok, _ in checks),
        " · ".join(f"{n}@{s}: {'=' if ok else '≠'} ({f})" for n, s, ok, f in checks),
    )

    # Every selected brain is the one the experiment chose.
    digests = []
    for s, info in selection["seeds"].items():
        w = load_weights(RESULTS / f"brain-seed{s}-u{info['chosen_update']:03d}.npz")
        digests.append(w.digest() == info["digest"])
    imitation_ok = (
        load_weights("docs/Project/results/rl-step2/imitation-brain.npz").digest()
        == "173567289de2f544"
    )
    record(
        "5",
        "the 5 published brains and the imitation brain match their recorded digests",
        all(digests) and imitation_ok,
        f"selected brains {sum(digests)}/5 · imitation {imitation_ok}",
    )

    # The summary is what the pre-registered analysis gives from the published data.
    exp = script("experiment_rl")
    exp.OUT = RESULTS
    again = exp.analyse(rows, selection)
    published = (RESULTS / "summary.md").read_text(encoding="utf-8")
    verdicts = [line for line in again.splitlines() if line.startswith("| H1")]
    record(
        "6",
        "re-analysing runs.csv reproduces the published summary and verdicts",
        again == published,
        " / ".join(v.split("|")[-2].strip() for v in verdicts)
        + f" · {'equivalent' if 'equivalent within' in again else 'not equivalent'}",
    )

    # Pre-registered before the test stage, which ran at that commit.
    started = json.loads((RESULTS / "test_stage_started.json").read_text(encoding="utf-8"))
    out = subprocess.run(
        ["git", "show", "-s", "--format=%ci", PREREG_COMMIT], capture_output=True, text=True
    )
    files = subprocess.run(
        ["git", "show", "--name-only", "--format=", PREREG_COMMIT], capture_output=True, text=True
    ).stdout
    record(
        "7",
        "ADR 0028 committed before the test stage, which ran at that commit",
        started["commit"] == PREREG_COMMIT
        and "0028-rl-experiment-preregistration.md" in files
        and out.stdout.strip()[:19] < started["started"],
        f"prereg {PREREG_COMMIT} at {out.stdout.strip()[:19]} · test stage {started['started']}"
        f" at {started['commit']}",
    )

    # Test maps stay locked outside the pre-registered stage.
    locked = []
    try:
        with Pool(1, check=False) as pool:
            pool.episodes(evolved, None, [433], 5)
    except PermissionError:
        locked.append(True)
    record(
        "8",
        "test maps 431-500 are refused unless the experiment unlocks them (even with checks off)",
        locked == [True],
        "Pool(check=False).episodes(map 433) -> PermissionError",
    )

    # The CLI runs and records a learned brain.
    with tempfile.TemporaryDirectory() as tmp:
        code_h, _ = sh(
            "uv",
            "run",
            "antkingdom",
            "headless",
            "--config",
            "configs/evolved.toml",
            "--ticks",
            "60",
            "--out",
            tmp,
            "--brain",
            str(brain),
        )
        summary = json.loads((Path(tmp) / "summary.json").read_text(encoding="utf-8"))
    record(
        "9",
        "`antkingdom headless --brain` runs a published brain and records it",
        code_h == 0
        and summary.get("brain") == str(brain)
        and summary.get("brain_seed") == 1_000_042,
        f"exit {code_h} · brain {summary.get('brain')} · seed {summary.get('brain_seed')}",
    )

    adrs = {
        n: list(Path("docs/decisions").glob(f"{n}-*.md"))
        for n in ("0024", "0025", "0026", "0027", "0028")
    }
    report = Path("docs/Project/REPORT.md").read_text(encoding="utf-8")
    lesson = Path("docs/Learn/StepByStep/07-reinforcement-learning.html")
    record(
        "10",
        "ADR 0024-0028 recorded; REPORT Part VI and lesson 07 written",
        all(adrs.values()) and "# Part VI" in report and lesson.exists(),
        f"ADRs present: {[n for n, p in adrs.items() if p]} · Part VI: {'# Part VI' in report}"
        f" · lesson 07: {lesson.exists()}",
    )

    passed = sum(ok for *_, ok, _ in results)
    lines = [
        "# v1.5.0 acceptance (a learned worker brain, Phase 4)",
        "",
        f"antkingdom {__version__} · commit {_git_commit()} · {time.strftime('%Y-%m-%d %H:%M')}"
        f" · **{passed}/{len(results)} passed**",
        "",
        "| # | criterion | result | evidence |",
        "|---|---|---|---|",
    ]
    lines += [f"| {n} | {c} | {'✅ PASS' if ok else '❌ FAIL'} | {e} |" for n, c, ok, e in results]
    out_file = Path("runs/acceptance_v1_5.md")
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{passed}/{len(results)} passed -> {out_file}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
