"""How fast is one episode with each brain? (M4.1, ADR 0025)

Times a 1,200-tick episode of world E1 (configs/evolved.toml, 200 ants, seed 42)
with the rule-based policy, the rules routed through the option set, and an
untrained network. The training budget in M4.2-M4.3 is sized from these numbers.

    uv run python scripts/bench_brain.py [--repeat 3]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from antkingdom.config import load_config
from antkingdom.core.engine import Simulation
from antkingdom.learning import NetworkPolicy, RulesThroughOptions, init_weights

ROOT = Path(__file__).resolve().parents[1]
TICKS = 1200


def main() -> None:
    """Print one row per brain: best-of-N seconds per episode, food collected."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()

    cfg = load_config(ROOT / "configs" / "evolved.toml")
    brains = {
        "rules (evolved.toml)": lambda: None,
        "rules through options": lambda: RulesThroughOptions(cfg),
        "untrained network 28-64-64-9": lambda: NetworkPolicy(cfg, init_weights(seed=0)),
        "untrained network 28-128-128-9": lambda: NetworkPolicy(
            cfg, init_weights(hidden=(128, 128), seed=0)
        ),
    }
    print(f"{'brain':32} {'s/episode':>10} {'food':>6} {'alive':>6}")
    for name, make in brains.items():
        best = float("inf")
        for _ in range(args.repeat):
            sim = Simulation(cfg, policy=make())
            start = time.perf_counter()
            sim.run(TICKS)
            best = min(best, time.perf_counter() - start)
        alive = sum(1 for ant in sim.colony.workers if ant.alive)
        print(f"{name:32} {best:10.2f} {sim.colony.collected_total:6d} {alive:6d}")


if __name__ == "__main__":
    main()
