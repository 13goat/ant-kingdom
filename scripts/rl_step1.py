"""M4.2 step 1: can PPO teach one ant to forage in a small world? (ADR 0026 section 3)

World: evolved.toml shrunk to 20 x 20, one worker, 120 food, no pheromone or signals.
Train on seeds 1001-1100, validate on 2001-2020 (this toy world's own seeds).
Pass (run 4 on, ADR 0026): the learned ant, sampling its options with the fixed
evaluation seed of each map, collects >= 90% of the rules' mean food on validation,
with no deaths. The greedy score is reported alongside.

    uv run python scripts/rl_step1.py --gamma 0.99 --out runs/rl_step1/g099
    uv run python scripts/rl_step1.py --smoke        # a few iterations, to check wiring

Writes progress.log (also printed), curve.csv, brain.npz, summary.json.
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
from antkingdom.config.models import SimulationConfig
from antkingdom.learning import init_weights, save_weights
from antkingdom.learning.evaluate import Pool
from antkingdom.learning.network import Weights
from antkingdom.learning.torch_net import make_deterministic
from antkingdom.learning.torch_ppo import PPOSettings, PPOTrainer

ROOT = Path(__file__).resolve().parents[1]
TRAIN = list(range(1001, 1101))
VALID = list(range(2001, 2021))
TICKS = 1200


def keep_awake() -> None:
    """Ask Windows not to sleep while this process runs (no system setting is changed)."""
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def toy_config() -> SimulationConfig:
    """The step-1 world."""
    data = load_config(ROOT / "configs" / "evolved.toml").model_dump()
    data["world"].update(
        width=20,
        height=20,
        nest_position=[10, 10],
        obstacle_density=0.08,
        food_cluster_count=3,
        food_per_cluster=40,
    )
    data["colony"].update(initial_workers=1, max_population=1)
    data["pheromone"]["enabled"] = False
    data["signals"]["enabled"] = False
    return SimulationConfig.model_validate(data)


def uniform_weights() -> Weights:
    """All scores zero: sampling from it is a uniform choice among legal options."""
    w = init_weights(seed=0)
    return Weights(
        (*w.matrices[:-1], np.zeros_like(w.matrices[-1])),
        (*w.biases[:-1], np.zeros_like(w.biases[-1])),
    )


def main() -> None:
    """Train, logging a learning curve, then judge against the pre-set criterion."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gamma", type=float, default=0.99)
    p.add_argument("--anneal", action="store_true", help="decay lr and entropy bonus to 0")
    p.add_argument(
        "--seed", type=int, default=0, help="training seed (init, sampling, minibatches)"
    )
    p.add_argument("--episodes-per-update", type=int, default=16)
    p.add_argument("--budget", type=int, default=2_000_000, help="max transitions")
    p.add_argument("--eval-every", type=int, default=5)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--out", type=Path, default=ROOT / "runs" / "rl_step1" / "dev")
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    if args.smoke:
        args.budget, args.eval_every = 3 * args.episodes_per_update * TICKS, 1
    keep_awake()
    make_deterministic(args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    log_file = (args.out / "progress.log").open("w", encoding="utf-8")

    def log(msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')}  {msg}"
        print(line, flush=True)
        log_file.write(line + "\n")
        log_file.flush()

    cfg = toy_config()
    settings = PPOSettings(gamma=args.gamma, seed=args.seed, anneal=args.anneal)
    log(f"step 1: one ant, 20x20, 120 food, {TICKS} ticks | {settings.to_dict()}")
    with Pool(args.workers, check=False) as pool:
        rules = [e.food_collected for e in pool.episodes(cfg, None, VALID, TICKS)]
        floor = pool.rollouts(cfg, uniform_weights(), VALID, [7] * len(VALID), TICKS)
        floor_food = [r.food_collected for r in floor]
        log(
            f"rules on validation: mean {np.mean(rules):.1f}  |  "
            f"uniform random: mean {np.mean(floor_food):.1f}"
        )

        trainer = PPOTrainer(init_weights(seed=args.seed), settings)
        rows: list[dict[str, float]] = []
        spent, update, best = 0, 0, (-1.0, None)
        start = time.perf_counter()
        while spent < args.budget:
            k = args.episodes_per_update
            maps = [TRAIN[(update * k + i) % len(TRAIN)] for i in range(k)]
            samples = [args.seed * 1_000_000 + update * k + i for i in range(k)]
            batch = pool.rollouts(cfg, trainer.weights(), maps, samples, TICKS)
            stats = trainer.update(batch, progress=spent / args.budget)
            spent += int(stats["transitions"])
            update += 1
            row = {
                "update": update,
                "transitions": spent,
                "train_food": float(np.mean([r.food_collected for r in batch])),
                **{k2: round(v, 5) for k2, v in stats.items() if k2 != "transitions"},
            }
            if update % args.eval_every == 0 or spent >= args.budget:
                ev = pool.episodes(cfg, trainer.weights(), VALID, TICKS)  # sampling brain
                row["valid_food"] = float(np.mean([e.food_collected for e in ev]))
                row["valid_deaths"] = float(sum(1 - e.alive for e in ev))
                greedy = pool.episodes(cfg, trainer.weights(), VALID, TICKS, greedy=True)
                row["valid_greedy"] = float(np.mean([e.food_collected for e in greedy]))
                if row["valid_food"] > best[0]:
                    best = (row["valid_food"], trainer.weights())
                log(
                    f"update {update:4d}  {spent / 1e6:5.2f}M transitions  "
                    f"train {row['train_food']:6.1f}  VALID {row['valid_food']:6.1f} "
                    f"({100 * row['valid_food'] / np.mean(rules):5.1f}% of rules)  "
                    f"deaths {row['valid_deaths']:.0f}  greedy {row['valid_greedy']:6.1f}  "
                    f"entropy {row['entropy']:.3f}  "
                    f"{(time.perf_counter() - start) / 60:5.1f} min"
                )
            rows.append(row)

        final = trainer.weights()
        ev = pool.episodes(cfg, final, VALID, TICKS)  # sampling brain: the criterion
        greedy_food = [
            e.food_collected for e in pool.episodes(cfg, final, VALID, TICKS, greedy=True)
        ]
    final_food = [e.food_collected for e in ev]
    deaths = sum(1 - e.alive for e in ev)
    ratio = float(np.mean(final_food) / np.mean(rules))
    passed = ratio >= 0.90 and deaths == 0
    digest = save_weights(final, args.out / "brain.npz")
    with (args.out / "curve.csv").open("w", newline="", encoding="utf-8") as fh:
        keys = sorted(
            {k for r in rows for k in r},
            key=lambda k: list(rows[-1]).index(k) if k in rows[-1] else 99,
        )
        writer = csv.DictWriter(fh, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "settings": settings.to_dict(),
        "transitions": spent,
        "updates": update,
        "rules_mean": float(np.mean(rules)),
        "uniform_mean": float(np.mean(floor_food)),
        "final_mean": float(np.mean(final_food)),
        "final_ratio": ratio,
        "final_deaths": int(deaths),
        "final_greedy_mean": float(np.mean(greedy_food)),
        "evaluation": "sampling brain, seed eval_sample_seed(map) (ADR 0025 rev 2)",
        "best_valid_seen": best[0],
        "pass": passed,
        "brain_digest": digest,
        "rules_per_map": rules,
        "final_per_map": final_food,
        "minutes": (time.perf_counter() - start) / 60,
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log(
        f"FINAL: learned {np.mean(final_food):.1f} vs rules {np.mean(rules):.1f} "
        f"= {100 * ratio:.1f}%  deaths {deaths}  (greedy {np.mean(greedy_food):.1f})  ->  "
        f"{'PASS' if passed else 'FAIL'} "
        "(criterion >= 90%, 0 deaths)"
    )
    log_file.close()


if __name__ == "__main__":
    main()
