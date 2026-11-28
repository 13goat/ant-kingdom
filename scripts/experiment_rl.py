"""The pre-registered Phase 4 experiment: does a PPO-trained brain differ from the evolved rules?

ADR 0028 holds the design; the constants below are the same. Stages:

  1. train   - 5 training seeds x 45 PPO updates each (imitation start at T=8, colony
               reward), checkpoints every 5 updates. Resumable: a finished seed is kept.
  2. select  - per training seed, the checkpoint with the best food on validation maps
               331-350. No test map is used.
  3. test    - runs ONCE: the 5 selected brains, the imitation brain, the evolved rules and
               the hand-set rules on test maps 431-460; brains and evolved rules on training
               maps 211-240 (for H15); a 10,000-tick look at one brain on 431-440.
  4. analyse - the verdicts of ADR 0028.

    uv run python scripts/experiment_rl.py              # everything (about 3 h)
    uv run python scripts/experiment_rl.py --stage train
    uv run python scripts/experiment_rl.py --from-csv   # re-analyse saved runs
    uv run python scripts/experiment_rl.py --smoke      # tiny world, end to end
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

from antkingdom import __version__
from antkingdom.config import load_config
from antkingdom.config.models import SimulationConfig
from antkingdom.evolution.fitness import Episode
from antkingdom.learning import load_weights, save_weights
from antkingdom.learning.evaluate import Pool
from antkingdom.learning.network import Weights, with_temperature
from antkingdom.learning.seeds import RL_TRAIN_SEEDS
from antkingdom.stats import PairedResult, equivalence, paired, welch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs" / "rl_experiment"
CONFIG = ROOT / "configs" / "evolved.toml"
HAND = ROOT / "configs" / "default.toml"
IMITATION = ROOT / "docs" / "Project" / "results" / "rl-step2" / "imitation-brain.npz"
IMITATION_DIGEST = "173567289de2f544"

# ---- locked design (ADR 0028) -------------------------------------------------------
TICKS = 1200
LONG_TICKS = 10_000
TEMPERATURE = 8.0
REWARD = "colony"
LR, GAMMA, ENTROPY, WARMUP = 1e-4, 0.995, 0.0, 5
EPISODES_PER_UPDATE = 10
UPDATES = 45
CHECKPOINTS = list(range(10, UPDATES + 1, 5))  # 10..45; up to 5 is critic warm-up only
THREADS = 4
TRAINING_SEEDS = [1, 2, 3, 4, 5]
TRAIN_MAPS = list(RL_TRAIN_SEEDS)  # 211-300, cycled during training
SELECT_MAPS = list(range(331, 351))
TEST_MAPS = list(range(431, 461))
TRAIN_EVAL_MAPS = list(range(211, 241))
LONG_MAPS = list(range(431, 441))
EQUIVALENCE_MARGIN = 0.03  # of the evolved rules' mean food on the test maps
FIELDS = ["brain", "set", "map", "ticks", "food", "alive", "ticks_to_half_food", "state_hash"]
SMOKE_WORLD: dict[str, dict[str, Any]] = {}

_started = time.perf_counter()


def log(message: str) -> None:
    """One progress line: to the terminal and to progress.log."""
    line = (
        f"[{time.strftime('%H:%M:%S')} +{(time.perf_counter() - _started) / 60:6.1f} min] {message}"
    )
    print(line, flush=True)
    with (OUT / "progress.log").open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(line + "\n")


def keep_awake() -> None:
    """Ask Windows not to sleep while this process runs (no system setting is changed)."""
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def load(path: Path) -> SimulationConfig:
    """A world config, shrunk in smoke mode."""
    data = load_config(path).model_dump()
    for section, values in SMOKE_WORLD.items():
        data[section].update(values)
    return SimulationConfig.model_validate(data)


def smoke() -> None:
    """Shrink everything to check the script end to end in a few minutes (own world)."""
    global OUT, TICKS, LONG_TICKS, UPDATES, CHECKPOINTS, TRAINING_SEEDS, EPISODES_PER_UPDATE
    global SELECT_MAPS, TEST_MAPS, TRAIN_EVAL_MAPS, LONG_MAPS, WARMUP
    OUT = ROOT / "runs" / "rl_experiment_smoke"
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
    TICKS, LONG_TICKS, UPDATES, CHECKPOINTS, WARMUP = 200, 400, 4, [2, 4], 1
    TRAINING_SEEDS, EPISODES_PER_UPDATE = [1, 2], 2
    SELECT_MAPS, TEST_MAPS, TRAIN_EVAL_MAPS, LONG_MAPS = (
        [331, 332],
        [431, 432, 433],
        [211, 212],
        [431],
    )


def write_atomic(path: Path, text: str) -> None:
    """A crash leaves either the old file or the new one, never half of one."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def git_commit() -> str:
    """The commit the code runs from."""
    out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return out.stdout.strip()


def clean_tree() -> bool:
    """True when git reports no modified or untracked files (runs/ is ignored)."""
    out = subprocess.run(
        ["git", "status", "--porcelain"], capture_output=True, text=True, timeout=10
    )
    return not out.stdout.strip()


def start_brain() -> Weights:
    """The imitation brain, checked by digest, softened to T=8."""
    w = load_weights(IMITATION)
    if w.digest() != IMITATION_DIGEST:
        raise SystemExit(f"{IMITATION}: digest {w.digest()} != {IMITATION_DIGEST}")
    return with_temperature(w, TEMPERATURE)


def ppo_settings(seed: int) -> Any:
    """The locked PPO settings for one training seed."""
    from antkingdom.learning.torch_ppo import PPOSettings

    return PPOSettings(lr=LR, gamma=GAMMA, entropy_coef=ENTROPY, seed=seed, warmup_updates=WARMUP)


def stamp() -> dict[str, Any]:
    """Everything a saved training run depends on. A saved run with another stamp is refused."""
    import torch

    ppo = ppo_settings(0).to_dict()
    ppo.pop("seed")

    return {
        "version": __version__,
        "world": load(CONFIG).model_dump(mode="json"),
        "imitation": IMITATION_DIGEST,
        "temperature": TEMPERATURE,
        "reward": REWARD,
        "ppo": ppo,  # every PPO setting except the seed (gate review M3)
        "episodes_per_update": EPISODES_PER_UPDATE,
        "updates": UPDATES,
        "checkpoints": CHECKPOINTS,
        "threads": THREADS,
        "ticks": TICKS,
        "train_maps": TRAIN_MAPS,
        "torch": torch.__version__,
    }


# ---------------------------------------------------------------- 1. train


def train_seed(seed: int, pool: Pool) -> dict[str, Any]:
    """One training run; returns its record (checkpoint digests and curve)."""
    from antkingdom.learning.torch_net import make_deterministic
    from antkingdom.learning.torch_ppo import PPOTrainer

    folder = OUT / "training" / f"seed{seed}"
    folder.mkdir(parents=True, exist_ok=True)
    make_deterministic(seed, THREADS)
    settings = ppo_settings(seed)
    trainer = PPOTrainer(start_brain(), settings)
    cfg = load(CONFIG)
    k = EPISODES_PER_UPDATE
    curve, checkpoints = [], {}
    for update in range(1, UPDATES + 1):
        maps = [TRAIN_MAPS[((update - 1) * k + i) % len(TRAIN_MAPS)] for i in range(k)]
        samples = [seed * 10_000_000 + (update - 1) * k + i for i in range(k)]
        batch = pool.rollouts(cfg, trainer.weights(), maps, samples, TICKS, REWARD)
        stats = trainer.update(batch)
        food = float(np.mean([r.food_collected for r in batch]))
        curve.append({"update": update, "train_food": food, **stats})
        del batch
        log(
            f"train seed {seed}: update {update:2d}/{UPDATES}  train food {food:7.1f}  "
            f"entropy {stats['entropy']:.3f}  kl {stats['kl']:+.4f}"
        )
        if update in CHECKPOINTS:
            checkpoints[update] = save_weights(trainer.weights(), folder / f"u{update:03d}.npz")
    return {
        "stamp": stamp(),
        "seed": seed,
        "settings": settings.to_dict(),
        "commit": git_commit(),
        "checkpoints": checkpoints,
        "curve": curve,
    }


def stage_train(pool: Pool) -> dict[int, dict[str, Any]]:
    """Train every seed not already finished with the current stamp."""
    done: dict[int, dict[str, Any]] = {}
    for seed in TRAINING_SEEDS:
        path = OUT / "training" / f"seed{seed}" / "done.json"
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["stamp"] != json.loads(json.dumps(stamp())):
                raise SystemExit(f"{path}: made with other settings; move it away to retrain")
            for update, digest in saved["checkpoints"].items():
                got = load_weights(path.parent / f"u{int(update):03d}.npz").digest()
                if got != digest:
                    raise SystemExit(f"{path.parent}/u{int(update):03d}.npz: digest changed")
            log(f"train seed {seed}: already finished, kept")
            done[seed] = saved
            continue
        log(f"train seed {seed}: starting ({UPDATES} updates)")
        record = train_seed(seed, pool)
        write_atomic(path, json.dumps(record, indent=1) + "\n")
        done[seed] = json.loads(path.read_text(encoding="utf-8"))
    return done


# --------------------------------------------------------------- 2. select


def stage_select(trained: dict[int, dict[str, Any]], pool: Pool) -> dict[str, Any]:
    """Per seed, the checkpoint with the highest mean food on SELECT_MAPS (ties: earliest)."""
    path = OUT / "selection.json"
    if path.exists():
        log("selection: already done, kept")
        return json.loads(path.read_text(encoding="utf-8"))
    cfg = load(CONFIG)
    rules = float(np.mean([e.food_collected for e in pool.episodes(cfg, None, SELECT_MAPS, TICKS)]))
    log(f"selection maps {SELECT_MAPS[0]}-{SELECT_MAPS[-1]}: evolved rules {rules:.1f}")
    chosen: dict[str, Any] = {"commit": git_commit(), "rules_on_select_maps": rules, "seeds": {}}
    for seed in TRAINING_SEEDS:
        scores = {}
        for update in CHECKPOINTS:
            w = load_weights(OUT / "training" / f"seed{seed}" / f"u{update:03d}.npz")
            eps = pool.episodes(cfg, w, SELECT_MAPS, TICKS)
            scores[update] = float(np.mean([e.food_collected for e in eps]))
        best = max(CHECKPOINTS, key=lambda u: (scores[u], -u))
        chosen["seeds"][str(seed)] = {
            "scores": {str(u): v for u, v in scores.items()},
            "chosen_update": best,
            "digest": trained[seed]["checkpoints"][str(best)],
        }
        log(
            f"selection seed {seed}: "
            + "  ".join(f"u{u} {100 * v / rules:5.1f}%" for u, v in scores.items())
            + f"  -> u{best}"
        )
    write_atomic(path, json.dumps(chosen, indent=1) + "\n")
    return chosen


# ----------------------------------------------------------------- 3. test


def rows_for(brain: str, which: str, ticks: int, eps: list[Episode]) -> list[dict[str, Any]]:
    """One CSV row per episode."""
    return [
        {
            "brain": brain,
            "set": which,
            "map": e.seed,
            "ticks": ticks,
            "food": e.food_collected,
            "alive": e.alive,
            "ticks_to_half_food": e.ticks_to_half_food,
            "state_hash": e.state_hash,
        }
        for e in eps
    ]


def stage_test(selection: dict[str, Any], pool: Pool) -> list[dict[str, Any]]:
    """The only code that unlocks the test maps. Runs once."""
    sentinel = OUT / "test_stage_started.json"
    if sentinel.exists() or (OUT / "runs.csv").exists():
        raise SystemExit(
            f"{sentinel} or runs.csv exists: the test stage runs once only (ADR 0028). "
            "Use --from-csv to re-analyse; a crashed test stage is a deviation to record."
        )
    # Training, selection and test must all come from one commit (gate review M3).
    commit = git_commit()
    used = {selection["commit"]}
    for seed in TRAINING_SEEDS:
        done = OUT / "training" / f"seed{seed}" / "done.json"
        used.add(json.loads(done.read_text(encoding="utf-8"))["commit"])
    if used != {commit}:
        raise SystemExit(
            f"training/selection ran at {sorted(used)}, the test would run at {commit}"
        )
    cfg, hand = load(CONFIG), load(HAND)
    brains: dict[str, Weights] = {}
    for seed in TRAINING_SEEDS:
        info = selection["seeds"][str(seed)]
        w = load_weights(OUT / "training" / f"seed{seed}" / f"u{info['chosen_update']:03d}.npz")
        if w.digest() != info["digest"]:
            raise SystemExit(f"seed {seed}: selected checkpoint digest changed")
        brains[f"rl_{seed}"] = w
    imitation = load_weights(IMITATION)

    def selected_score(seed: int) -> float:
        info = selection["seeds"][str(seed)]
        return info["scores"][str(info["chosen_update"])]

    # The long look: the best selection score; ties -> the lowest training seed.
    long_brain = f"rl_{max(TRAINING_SEEDS, key=lambda s: (selected_score(s), -s))}"
    write_atomic(
        sentinel,
        json.dumps(
            {
                "started": time.strftime("%Y-%m-%d %H:%M:%S"),
                "commit": git_commit(),
                "version": __version__,
                "long_look_brain": long_brain,
            },
            indent=1,
        )
        + "\n",
    )
    rows: list[dict[str, Any]] = []
    partial = OUT / "runs.partial.csv"  # every batch is kept as it finishes (gate review M2)
    with partial.open("w", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n").writeheader()

    def add(new: list[dict[str, Any]]) -> None:
        rows.extend(new)
        with partial.open("a", newline="", encoding="utf-8") as fh:
            csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n").writerows(new)

    log(f"training maps {TRAIN_EVAL_MAPS[0]}-{TRAIN_EVAL_MAPS[-1]}: brains and evolved rules (H15)")
    add(rows_for("evolved", "train", TICKS, pool.episodes(cfg, None, TRAIN_EVAL_MAPS, TICKS)))
    for name, w in brains.items():
        add(rows_for(name, "train", TICKS, pool.episodes(cfg, w, TRAIN_EVAL_MAPS, TICKS)))

    pool.unlock_test = True
    log(f"TEST maps {TEST_MAPS[0]}-{TEST_MAPS[-1]}: unlocked")
    add(rows_for("evolved", "test", TICKS, pool.episodes(cfg, None, TEST_MAPS, TICKS)))
    add(rows_for("hand", "test", TICKS, pool.episodes(hand, None, TEST_MAPS, TICKS)))
    add(rows_for("imitation", "test", TICKS, pool.episodes(cfg, imitation, TEST_MAPS, TICKS)))
    for name, w in brains.items():
        add(rows_for(name, "test", TICKS, pool.episodes(cfg, w, TEST_MAPS, TICKS)))
        log(f"TEST {name}: mean food {np.mean([r['food'] for r in rows[-len(TEST_MAPS) :]]):.1f}")
    log(
        f"TEST long look: {long_brain} and evolved rules, {LONG_TICKS:,} ticks "
        f"on {LONG_MAPS[0]}-{LONG_MAPS[-1]}"
    )
    add(
        rows_for(
            "evolved", "test_long", LONG_TICKS, pool.episodes(cfg, None, LONG_MAPS, LONG_TICKS)
        )
    )
    add(
        rows_for(
            long_brain,
            "test_long",
            LONG_TICKS,
            pool.episodes(cfg, brains[long_brain], LONG_MAPS, LONG_TICKS),
        )
    )
    pool.unlock_test = False
    tmp = OUT / "runs.csv.tmp"
    with tmp.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, OUT / "runs.csv")
    log(f"all test runs finished: {len(rows)} rows -> runs.csv")
    return rows


# --------------------------------------------------------------- 4. analyse


def analyse(rows: list[dict[str, Any]], selection: dict[str, Any]) -> str:
    """The summary and the pre-registered verdicts (ADR 0028)."""

    def food(brain: str, which: str) -> dict[int, float]:
        return {
            int(r["map"]): float(r["food"])
            for r in rows
            if (r["brain"], r["set"]) == (brain, which)
        }

    rl = [f"rl_{s}" for s in TRAINING_SEEDS]
    test_maps = sorted(food("evolved", "test"))
    train_maps = sorted(food("evolved", "train"))

    def mean(brain: str, which: str) -> float:
        return float(np.mean(list(food(brain, which).values())))

    def rl_by_map(which: str, maps: list[int]) -> list[float]:
        return [float(np.mean([food(b, which)[m] for b in rl])) for m in maps]

    evolved_test = [food("evolved", "test")[m] for m in test_maps]
    hand_test = [food("hand", "test")[m] for m in test_maps]
    rl_test_by_map = rl_by_map("test", test_maps)
    rl_means = [mean(b, "test") for b in rl]

    def both(by_seed: PairedResult, by_map: PairedResult) -> str:
        if (
            by_seed.significant
            and by_map.significant
            and (by_seed.mean_diff > 0) == (by_map.mean_diff > 0)
        ):
            return "RL higher" if by_map.mean_diff > 0 else "RL lower"
        return "no detectable difference"

    h13_seed = paired(rl_means, [mean("evolved", "test")] * len(rl))
    h13_map = paired(rl_test_by_map, evolved_test)
    h13 = both(h13_seed, h13_map)
    margin = EQUIVALENCE_MARGIN * mean("evolved", "test")
    eq = equivalence(rl_test_by_map, evolved_test, margin)  # by map (n = 30)
    eq_seed = equivalence(rl_means, [mean("evolved", "test")] * len(rl), margin)  # by seed (n = 5)
    equivalent = eq.equivalent and eq_seed.equivalent
    h14_seed = paired(rl_means, [mean("hand", "test")] * len(rl))
    h14_map = paired(rl_test_by_map, hand_test)
    h14_raw = both(h14_seed, h14_map)
    h14 = {"RL higher": "supported", "RL lower": "contradicted"}.get(h14_raw, "inconclusive")
    lead_train = [
        a - b
        for a, b in zip(
            rl_by_map("train", train_maps),
            [food("evolved", "train")[m] for m in train_maps],
            strict=True,
        )
    ]
    lead_test = [a - b for a, b in zip(rl_test_by_map, evolved_test, strict=True)]
    h15 = welch(lead_train, lead_test)
    imit = paired([food("imitation", "test")[m] for m in test_maps], evolved_test)

    def cell(r: PairedResult) -> str:
        return f"{r.mean_diff:+.1f}, t = {r.t:.2f} ({r.improved} lower / {r.worsened} higher)"

    marker = OUT / "test_stage_started.json"
    started = json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else {}
    lines = [
        "# Phase 4 experiment — summary (ADR 0028)",
        "",
        f"Test stage started {started.get('started', '?')} "
        f"at commit `{started.get('commit', '?')}`.",
        "",
        "## Selected brains (validation maps 331-350; optimistic: the best of 8 checkpoints)",
        "",
        "| Training seed | Chosen update | Food on selection maps | % of rules |",
        "|---|---:|---:|---:|",
    ]
    rules_sel = selection["rules_on_select_maps"]
    for s in TRAINING_SEEDS:
        info = selection["seeds"][str(s)]
        v = info["scores"][str(info["chosen_update"])]
        lines.append(f"| {s} | {info['chosen_update']} | {v:.1f} | {100 * v / rules_sel:.1f}% |")
    lines += [
        "",
        f"## Test maps {test_maps[0]}-{test_maps[-1]} (mean food per 1,200-tick episode)",
        "",
        "| Brain | Food | % of evolved rules | Min alive |",
        "|---|---:|---:|---:|",
    ]
    ev = mean("evolved", "test")
    for b in ["evolved", "hand", "imitation", *rl]:
        alive = min(int(r["alive"]) for r in rows if (r["brain"], r["set"]) == (b, "test"))
        lines.append(
            f"| {b} | {mean(b, 'test'):.1f} | {100 * mean(b, 'test') / ev:.1f}% | {alive} |"
        )
    lines += [
        "",
        "## Verdicts",
        "",
        "| ID | By training seed (n = 5) | By map (n = 30) | Verdict |",
        "|---|---|---|---|",
        f"| H13 RL vs evolved rules (two-sided) | {cell(h13_seed)} | {cell(h13_map)} | **{h13}** |",
        f"| H14 RL beats hand-set rules | {cell(h14_seed)} | {cell(h14_map)} | **{h14}** |",
        f"| H15 lead larger on training maps | — | Welch: {h15.mean_diff:+.1f}, "
        f"t = {h15.t:.2f}, df {h15.df:.1f} | **{h15.verdict('higher')}** |",
        "",
        f"Equivalence (secondary; both TOSTs must pass): margin ±{margin:.1f} "
        f"(3% of the evolved rules). By map: 90% CI [{eq.low:+.1f}, {eq.high:+.1f}] "
        f"({'inside' if eq.equivalent else 'not inside'}). By training seed: 90% CI "
        f"[{eq_seed.low:+.1f}, {eq_seed.high:+.1f}] "
        f"({'inside' if eq_seed.equivalent else 'not inside'}) "
        f"-> **{'equivalent within ±3%' if equivalent else 'not shown equivalent'}**",
        "",
        f"Imitation brain vs evolved rules (secondary): {cell(imit)}",
        "",
        "## Long look (10,000 ticks)",
        "",
        "| Brain | Maps | Mean food | Min alive | Mean tick of half the food |",
        "|---|---|---:|---:|---:|",
    ]
    for b in sorted({r["brain"] for r in rows if r["set"] == "test_long"}):
        sel = [r for r in rows if (r["brain"], r["set"]) == (b, "test_long")]
        half = [float(r["ticks_to_half_food"]) for r in sel]
        lines.append(
            f"| {b} | {len(sel)} | {np.mean([float(r['food']) for r in sel]):.1f} | "
            f"{min(int(r['alive']) for r in sel)} | {np.nanmean(half):.0f} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run the stages asked for and write the summary."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--stage", choices=("train", "select", "all"), default="all")
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--from-csv", action="store_true")
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    if args.smoke:
        smoke()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.from_csv:
        selection = json.loads((OUT / "selection.json").read_text(encoding="utf-8"))
        with (OUT / "runs.csv").open(encoding="utf-8") as fh:
            rows: list[dict[str, Any]] = list(csv.DictReader(fh))
    else:
        if not args.smoke and not clean_tree():
            raise SystemExit(
                "uncommitted changes: commit first, so results cite exact code (ADR 0028)"
            )
        keep_awake()
        log(
            f"experiment started: stage {args.stage}, {args.workers} workers, commit {git_commit()}"
        )
        with Pool(args.workers) as pool:
            trained = stage_train(pool)
            if args.stage == "train":
                log("train stage finished; test maps untouched")
                return
            selection = stage_select(trained, pool)
            if args.stage == "select":
                log("select stage finished; test maps untouched")
                return
            rows = stage_test(selection, pool)
    summary = analyse(rows, selection)
    write_atomic(OUT / "summary.md", summary)
    print(summary)


if __name__ == "__main__":
    main()
