"""M4.2 step 2: can a network imitate the evolved rules? (ADR 0026 section 4)

World E1 at full size (configs/evolved.toml, 200 ants, 1,200 ticks).
Cloning on training maps 211-220, then 3 DAgger rounds; measured after every stage
on validation maps 311-330. Pass (final stage): agreement >= 98% and the sampling
brain collects >= 97% of the rules' food.

    uv run python scripts/rl_step2.py [--out runs/rl_step2/dev]
    uv run python scripts/rl_step2.py --smoke

Writes progress.log (also printed), stages.csv, brain.npz, summary.json.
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
from antkingdom.learning import init_weights, save_weights
from antkingdom.learning.evaluate import Pool
from antkingdom.learning.imitation import Labelled
from antkingdom.learning.options import OPTION_NAMES
from antkingdom.learning.torch_imitation import ImitationSettings, agreement, class_balance, fit
from antkingdom.learning.torch_net import make_deterministic

ROOT = Path(__file__).resolve().parents[1]
TRAIN = list(range(211, 221))
VALID = list(range(311, 331))
TICKS = 1200
EVERY = 4
DAGGER_ROUNDS = 3


def keep_awake() -> None:
    """Ask Windows not to sleep while this process runs (no system setting is changed)."""
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def main() -> None:
    """Clone, DAgger, measure every stage, judge the last."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--out", type=Path, default=ROOT / "runs" / "rl_step2" / "dev")
    p.add_argument("--smoke", action="store_true", help="2 maps, 200 ticks, 1 DAgger round")
    args = p.parse_args()
    train, valid, ticks, rounds = TRAIN, VALID, TICKS, DAGGER_ROUNDS
    if args.smoke:
        train, valid, ticks, rounds = TRAIN[:2], VALID[:2], 200, 1
    keep_awake()
    make_deterministic(0)
    args.out.mkdir(parents=True, exist_ok=True)
    log_file = (args.out / "progress.log").open("w", encoding="utf-8")
    start = time.perf_counter()

    def log(msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')}  {msg}"
        print(line, flush=True)
        log_file.write(line + "\n")
        log_file.flush()

    cfg = load_config(ROOT / "configs" / "evolved.toml")
    settings = ImitationSettings()
    log(f"step 2: imitate evolved.toml | {ticks} ticks | fit {settings} | every {EVERY}th tick")
    rows: list[dict[str, object]] = []
    with Pool(args.workers) as pool:
        rules = pool.episodes(cfg, None, valid, ticks)
        rules_food = np.array([e.food_collected for e in rules], dtype=float)
        rule_deaths = sum(200 - e.alive for e in rules)
        log(f"rules on validation: mean food {rules_food.mean():.1f}, deaths {rule_deaths}")

        data = Labelled.concat(pool.labelled(cfg, None, train, ticks, EVERY))
        balance = class_balance(data)
        log(
            f"cloning data: {len(data):,} states | rules' choices: "
            + ", ".join(f"{n} {b:.1%}" for n, b in zip(OPTION_NAMES, balance, strict=True) if b > 0)
        )
        weights = init_weights(seed=0)
        for stage in range(rounds + 1):
            name = "cloning" if stage == 0 else f"DAgger {stage}"
            if stage > 0:
                more = Labelled.concat(pool.labelled(cfg, weights, train, ticks, EVERY))
                drove_right = float((more.driver_choice == more.label).mean())
                data = Labelled.concat([data, more])
                log(
                    f"{name}: +{len(more):,} states where the brain drove "
                    f"(it matched the rules {drove_right:.1%}); total {len(data):,}"
                )
            t = time.perf_counter()
            weights = fit(weights, data, settings)
            fit_s = time.perf_counter() - t
            seen = Labelled.concat(pool.labelled(cfg, weights, valid, ticks, EVERY))
            agree = agreement(weights, seen)
            sampled_agree = float((seen.driver_choice == seen.label).mean())
            ev = pool.episodes(cfg, weights, valid, ticks)
            gr = pool.episodes(cfg, weights, valid, ticks, greedy=True)
            food = np.array([e.food_collected for e in ev], dtype=float)
            greedy = np.array([e.food_collected for e in gr], dtype=float)
            row = {
                "stage": name,
                "states": len(data),
                "train_agreement": round(agreement(weights, data), 5),
                "valid_agreement": round(agree, 5),
                "valid_sampled_agreement": round(sampled_agree, 5),
                "food": float(food.mean()),
                "food_ratio": float(food.mean() / rules_food.mean()),
                "deaths": int(sum(200 - e.alive for e in ev)),
                "greedy_food": float(greedy.mean()),
                "greedy_ratio": float(greedy.mean() / rules_food.mean()),
                "fit_seconds": round(fit_s, 1),
            }
            rows.append(row)
            log(
                f"{name:9}: agreement {100 * agree:5.2f}% "
                f"(sampled choices {100 * sampled_agree:5.2f}%)  "
                f"food {food.mean():7.1f} = {100 * row['food_ratio']:5.1f}% of rules  "
                f"deaths {row['deaths']}  | greedy {greedy.mean():7.1f} = "
                f"{100 * row['greedy_ratio']:5.1f}%  | fit {fit_s:.0f}s  "
                f"{(time.perf_counter() - start) / 60:5.1f} min"
            )

    final = rows[-1]
    passed = final["valid_agreement"] >= 0.98 and final["food_ratio"] >= 0.97
    digest = save_weights(weights, args.out / "brain.npz")
    with (args.out / "stages.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "stages": rows,
        "rules_mean": float(rules_food.mean()),
        "rules_per_map": rules_food.tolist(),
        "final_per_map": food.tolist(),
        "pass": bool(passed),
        "brain_digest": digest,
        "minutes": (time.perf_counter() - start) / 60,
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log(
        f"FINAL ({final['stage']}): agreement {100 * final['valid_agreement']:.2f}% (need 98%)  "
        f"food {100 * final['food_ratio']:.1f}% of rules (need 97%)  ->  "
        f"{'PASS' if passed else 'FAIL'}"
    )
    log_file.close()


if __name__ == "__main__":
    main()
