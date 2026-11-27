"""M4.3 pilot diagnostic: a few network ants among rule ants (validation maps 311-320).

Question: under per-ant reward, did PPO learn behaviour that pays for the ant that
does it but harms the colony when every ant does it (a tragedy of the commons)?

For each pilot brain, three colonies on the same maps:
    0%   network ants  - the rules alone (evolved.toml)
    10%  network ants  - 20 network ants among 180 rule ants: food per ant, per group
    100% network ants  - the brain alone

    uv run python scripts/rl_mixed_colony.py
"""

from __future__ import annotations

from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from antkingdom.behavior.decision import Action, Decision, Observation
from antkingdom.config import load_config
from antkingdom.config.models import SimulationConfig
from antkingdom.core.engine import Simulation
from antkingdom.learning import load_weights
from antkingdom.learning.evaluate import eval_sample_seed
from antkingdom.learning.network import Weights
from antkingdom.learning.policy import NetworkPolicy, RulesThroughOptions

ROOT = Path(__file__).resolve().parents[1]
BRAINS = ROOT / "docs" / "Project" / "results" / "rl-pilot"
MAPS = range(311, 321)
TICKS = 1200


class Mixed:
    """Ants in `network_ids` use the brain (sampling); every other ant uses the rules."""

    def __init__(
        self, cfg: SimulationConfig, weights: Weights, network_ids: set[int], seed: int
    ) -> None:
        self.net = NetworkPolicy(cfg, weights, sample_seed=seed)
        self.rules = RulesThroughOptions(cfg)
        self.ids = network_ids
        self.delivered: dict[int, int] = {}

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        return self.decide_batch([obs])[0]

    def decide_batch(self, observations: Sequence[Observation]) -> list[Decision]:
        picked = [i for i, o in enumerate(observations) if o.ant_id in self.ids]
        by_brain = self.net.decide_batch([observations[i] for i in picked]) if picked else []
        out = {i: d for i, d in zip(picked, by_brain, strict=True)}
        decisions = [out.get(i) or self.rules.decide(o) for i, o in enumerate(observations)]
        for obs, d in zip(observations, decisions, strict=True):
            if d.action is Action.DEPOSIT:
                self.delivered[obs.ant_id] = self.delivered.get(obs.ant_id, 0) + obs.carrying
        return decisions


def colony(job: tuple[str, float, int]) -> tuple[str, float, int, float, float]:
    """One episode; returns colony food, food per network ant, food per rule ant."""
    brain, share, map_seed = job
    cfg = load_config(ROOT / "configs" / "evolved.toml").model_copy(update={"seed": map_seed})
    workers = [a.id for a in Simulation(cfg).colony.workers]
    n = round(share * len(workers))
    chosen = set(workers[:: len(workers) // n][:n]) if n else set()
    policy = Mixed(cfg, load_weights(BRAINS / f"{brain}.npz"), chosen, eval_sample_seed(map_seed))
    sim = Simulation(cfg, policy=policy)
    sim.run(TICKS)
    net = [policy.delivered.get(i, 0) for i in workers if i in chosen]
    rule = [policy.delivered.get(i, 0) for i in workers if i not in chosen]
    per_net = float(np.mean(net)) if net else float("nan")
    per_rule = float(np.mean(rule)) if rule else float("nan")
    return brain, share, sim.colony.collected_total, per_net, per_rule


def main() -> None:
    """Print one line per (brain, share): colony food and food per ant by group."""
    jobs = [("p3-brain-u0030", 0.0, m) for m in MAPS]
    jobs += [
        (b, s, m) for b in ("p3-brain-u0030", "p3-brain-u0045") for s in (0.1, 1.0) for m in MAPS
    ]
    with ProcessPoolExecutor(10) as ex:
        results = list(ex.map(colony, jobs))
    groups: dict[tuple[str, float], list[tuple[float, float, float]]] = {}
    for brain, share, total, per_net, per_rule in results:
        groups.setdefault((brain, share), []).append((total, per_net, per_rule))
    for (brain, share), rows in sorted(groups.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        a = np.array(rows, dtype=float)
        net = f"{a[:, 1].mean():5.2f}" if share > 0 else "    -"
        rule = f"{a[:, 2].mean():5.2f}" if share < 1 else "    -"
        print(
            f"{brain} with {share:4.0%} network ants: colony food {a[:, 0].mean():7.1f} | "
            f"per network ant {net} | per rule ant {rule}"
        )


if __name__ == "__main__":
    main()
