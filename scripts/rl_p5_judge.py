"""Judge pilot P5 exactly as ADR 0027 section 8 fixed before it ran.

Brains: the final one, and the checkpoint with the best score on maps 311-320
during training. Both re-measured on validation maps 311-330 (sampling brain,
eval_sample_seed), against the imitation brain at T=4 and T=1 and the rules.
"Clear improvement" = at least +3% over the better imitation reference.

    uv run python scripts/rl_p5_judge.py [--run runs/rl_train/p5_colony_3h]
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

import numpy as np

from antkingdom.config import load_config
from antkingdom.learning import load_weights
from antkingdom.learning.evaluate import Pool
from antkingdom.learning.network import with_temperature

ROOT = Path(__file__).resolve().parents[1]
IMITATION = ROOT / "docs" / "Project" / "results" / "rl-step2" / "imitation-brain.npz"
MAPS = list(range(311, 331))
TICKS = 1200
CLEAR = 0.03


def main() -> None:
    """Measure, compare, print and save the verdict."""
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, default=ROOT / "runs" / "rl_train" / "p5_colony_3h")
    args = p.parse_args()
    curve = args.run / "curve.csv"
    if curve.exists():
        with curve.open(encoding="utf-8") as fh:
            evals = [
                (int(r["update"]), float(r["valid_food"]))
                for r in csv.DictReader(fh)
                if r.get("valid_food")
            ]
        final_path, final_name = args.run / "brain.npz", "final"
    else:  # the run was stopped early: read the log, judge its last checkpoint as "final"
        found = re.findall(
            r"update +(\d+) .*VALID +([0-9.]+)", (args.run / "progress.log").read_text("utf-8")
        )
        evals = [(int(u), float(v)) for u, v in found]
        last = max(u for u, _ in evals)
        final_path, final_name = (
            args.run / f"brain_u{last:04d}.npz",
            f"last checkpoint (update {last}, run stopped)",
        )
    best_update = max(evals, key=lambda e: e[1])[0]
    imitation = load_weights(IMITATION)
    brains = {
        final_name: load_weights(final_path),
        f"best checkpoint (update {best_update})": load_weights(
            args.run / f"brain_u{best_update:04d}.npz"
        ),
        "imitation T=4 (reference)": with_temperature(imitation, 4.0),
        "imitation T=1 (reference)": imitation,
    }
    cfg = load_config(ROOT / "configs" / "evolved.toml")
    results: dict[str, dict[str, float | list[int]]] = {}
    with Pool(10) as pool:
        rules = [e.food_collected for e in pool.episodes(cfg, None, MAPS, TICKS)]
        results["rules (evolved.toml)"] = {"mean": float(np.mean(rules)), "per_map": rules}
        for name, w in brains.items():
            ev = pool.episodes(cfg, w, MAPS, TICKS)
            food = [e.food_collected for e in ev]
            results[name] = {
                "mean": float(np.mean(food)),
                "deaths": float(sum(cfg.colony.initial_workers - e.alive for e in ev)),
                "per_map": food,
            }
    rule_mean = results["rules (evolved.toml)"]["mean"]
    reference = max(
        results["imitation T=4 (reference)"]["mean"], results["imitation T=1 (reference)"]["mean"]
    )
    lines = [f"P5 judgement on validation maps {MAPS[0]}-{MAPS[-1]} (ADR 0027 section 8)"]
    for name, r in results.items():
        lines.append(
            f"  {name:34} {r['mean']:7.1f}  = {100 * r['mean'] / rule_mean:5.1f}% of rules"
            + (f"  deaths {r['deaths']:.0f}" if "deaths" in r else "")
        )
    verdicts = {}
    for name in brains:
        if "reference" in name:
            continue
        gain = results[name]["mean"] / reference - 1
        verdicts[name] = gain
        lines.append(
            f"  {name}: {100 * gain:+.1f}% over the better imitation reference -> "
            + ("CLEAR IMPROVEMENT" if gain >= CLEAR else "no clear improvement")
        )
    print("\n".join(lines))
    out = {"maps": MAPS, "results": results, "reference": reference, "gain_vs_reference": verdicts}
    (args.run / "judgement.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    (args.run / "judgement.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
