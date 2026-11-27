"""M4.3: train a worker brain with PPO in world E1 at full size (200 ants, 1,200 ticks).

Two arms (owner's decision, ADR 0026): `--arm scratch` starts from random weights,
`--arm imitation` from the brain that imitates the evolved rules
(docs/Project/results/rl-step2/imitation-brain.npz). Reward: +1 per unit of food an
ant deposits. Training maps 211-300 (cycled); progress is measured on validation maps
(the sampling brain, fixed seed per map) against the rules on the same maps.
Test maps 431-500 are locked.

    uv run python scripts/rl_train.py --arm imitation --minutes 30 --out runs/rl_train/p1
    uv run python scripts/rl_train.py --smoke

Writes progress.log (also printed), curve.csv, brain_u<N>.npz at every evaluation,
brain.npz (final), summary.json.
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import json
import sys
import time
from pathlib import Path

import numpy as np

from antkingdom.config import load_config
from antkingdom.learning import init_weights, load_weights, save_weights
from antkingdom.learning.evaluate import Pool
from antkingdom.learning.network import with_temperature
from antkingdom.learning.seeds import RL_TRAIN_SEEDS, RL_VALIDATION_SEEDS
from antkingdom.learning.torch_net import make_deterministic
from antkingdom.learning.torch_ppo import PPOSettings, PPOTrainer

ROOT = Path(__file__).resolve().parents[1]
IMITATION = ROOT / "docs" / "Project" / "results" / "rl-step2" / "imitation-brain.npz"
TICKS = 1200


def keep_awake() -> None:
    """Ask Windows not to sleep while this process runs (no system setting is changed)."""
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def main() -> None:
    """Train until the time budget is spent, evaluating on validation maps as it goes."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arm", choices=["scratch", "imitation"], default="imitation")
    p.add_argument("--minutes", type=float, default=30.0, help="training time budget")
    p.add_argument("--episodes-per-update", type=int, default=10)
    p.add_argument("--eval-every", type=int, default=5)
    p.add_argument("--eval-maps", type=int, default=10, help="validation maps 311.. used")
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--threads", type=int, default=4, help="PyTorch threads for updates")
    p.add_argument("--seed", type=int, default=0, help="training seed")
    p.add_argument("--gamma", type=float, default=0.995)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--entropy", type=float, default=0.01)
    p.add_argument("--epochs", type=int, default=4)
    p.add_argument("--minibatch", type=int, default=4096)
    p.add_argument("--warmup", type=int, default=0, help="critic-only updates at the start")
    p.add_argument("--reward", choices=["ant", "colony"], default="ant")
    p.add_argument(
        "--temperature",
        type=float,
        default=8.0,
        help="imitation arm: divide the start brain's scores by this (8 = entropy ~0.3)",
    )
    p.add_argument("--out", type=Path, default=ROOT / "runs" / "rl_train" / "dev")
    p.add_argument("--smoke", action="store_true", help="tiny run to check wiring")
    args = p.parse_args()
    ticks = TICKS
    if args.smoke:
        args.minutes, args.episodes_per_update, args.eval_every, args.eval_maps = 0.5, 2, 1, 2
        ticks = 200
    keep_awake()
    make_deterministic(args.seed, args.threads)
    args.out.mkdir(parents=True, exist_ok=True)
    log_file = (args.out / "progress.log").open("w", encoding="utf-8", newline="\n")
    t0 = time.perf_counter()

    def log(msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')}  {msg}"
        print(line, flush=True)
        log_file.write(line + "\n")
        log_file.flush()

    cfg = load_config(ROOT / "configs" / "evolved.toml")
    train = list(RL_TRAIN_SEEDS)
    valid = list(RL_VALIDATION_SEEDS)[: args.eval_maps]
    settings = PPOSettings(
        lr=args.lr,
        gamma=args.gamma,
        entropy_coef=args.entropy,
        epochs=args.epochs,
        minibatch=args.minibatch,
        seed=args.seed,
        warmup_updates=args.warmup,
    )
    if args.arm == "imitation":
        start = with_temperature(load_weights(IMITATION), args.temperature)
    else:
        start = init_weights(seed=args.seed)
    trainer = PPOTrainer(start, settings)
    run_info = {
        "arm": args.arm,
        "start_digest": start.digest(),
        "temperature": args.temperature if args.arm == "imitation" else None,
        "minutes": args.minutes,
        "episodes_per_update": args.episodes_per_update,
        "reward": args.reward,
        "threads": args.threads,
        "ticks": ticks,
        "valid_maps": valid,
        "settings": settings.to_dict(),
    }
    log(f"M4.3 training | {json.dumps(run_info)}")

    rows: list[dict[str, float]] = []
    with Pool(args.workers) as pool:
        rules = pool.episodes(cfg, None, valid, ticks)
        rules_food = float(np.mean([e.food_collected for e in rules]))
        log(
            f"rules (evolved.toml) on validation maps {valid[0]}-{valid[-1]}: "
            f"mean food {rules_food:.1f}"
        )

        def evaluate(update: int) -> dict[str, float]:
            weights = trainer.weights()
            ev = pool.episodes(cfg, weights, valid, ticks)
            food = float(np.mean([e.food_collected for e in ev]))
            deaths = float(sum(cfg.colony.initial_workers - e.alive for e in ev))
            save_weights(weights, args.out / f"brain_u{update:04d}.npz")
            return {"valid_food": food, "valid_ratio": food / rules_food, "valid_deaths": deaths}

        first = evaluate(0)
        log(
            f"update    0  start brain: VALID {first['valid_food']:7.1f} "
            f"({100 * first['valid_ratio']:5.1f}% of rules)  deaths {first['valid_deaths']:.0f}"
        )
        rows.append({"update": 0, "transitions": 0, "minutes": 0.0, **first})
        update, spent = 0, 0
        k = args.episodes_per_update
        while (time.perf_counter() - t0) / 60 < args.minutes:
            maps = [train[(update * k + i) % len(train)] for i in range(k)]
            samples = [args.seed * 10_000_000 + update * k + i for i in range(k)]
            t = time.perf_counter()
            batch = pool.rollouts(cfg, trainer.weights(), maps, samples, ticks, args.reward)
            rollout_s = time.perf_counter() - t
            t = time.perf_counter()
            stats = trainer.update(batch)
            update_s = time.perf_counter() - t
            update += 1
            spent += int(stats["transitions"])
            row: dict[str, float] = {
                "update": update,
                "transitions": spent,
                "minutes": round((time.perf_counter() - t0) / 60, 2),
                "train_food": float(np.mean([r.food_collected for r in batch])),
                "train_deaths": float(sum(cfg.colony.initial_workers - r.alive for r in batch)),
                "rollout_s": round(rollout_s, 1),
                "update_s": round(update_s, 1),
                **{key: round(v, 5) for key, v in stats.items() if key != "transitions"},
            }
            del batch
            msg = (
                f"update {update:4d}  train food {row['train_food']:7.1f} "
                f"deaths {row['train_deaths']:4.0f}  "
                f"entropy {row['entropy']:.3f} kl {row['kl']:+.4f} clip {row['clipped']:.3f}  "
                f"[{rollout_s:.0f}s + {update_s:.0f}s]"
            )
            if update % args.eval_every == 0:
                row |= evaluate(update)
                msg += (
                    f"  | VALID {row['valid_food']:7.1f} "
                    f"({100 * row['valid_ratio']:5.1f}% of rules)"
                    f" deaths {row['valid_deaths']:.0f}"
                )
            log(msg + f"  {row['minutes']:6.1f} min")
            rows.append(row)
        if rows[-1].get("valid_food") is None:
            rows[-1] |= evaluate(update)
            log(
                f"final evaluation at update {update}: VALID {rows[-1]['valid_food']:7.1f} "
                f"({100 * rows[-1]['valid_ratio']:5.1f}% of rules)"
            )

    digest = save_weights(trainer.weights(), args.out / "brain.npz")
    keys: list[str] = []
    for r in rows:
        keys += [key for key in r if key not in keys]
    with (args.out / "curve.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    evals = [r for r in rows if "valid_food" in r]
    summary = {
        **run_info,
        "rules_valid_mean": rules_food,
        "updates": update,
        "transitions": spent,
        "start_valid": evals[0]["valid_food"],
        "final_valid": evals[-1]["valid_food"],
        "best_valid": max(r["valid_food"] for r in evals),
        "final_digest": digest,
        "wall_minutes": (time.perf_counter() - t0) / 60,
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log(
        f"DONE: {update} updates, {spent / 1e6:.1f}M transitions, "
        f"validation {summary['start_valid']:.1f} -> {summary['final_valid']:.1f} "
        f"(rules {rules_food:.1f}), {summary['wall_minutes']:.1f} min"
    )
    log_file.close()


if __name__ == "__main__":
    main()
