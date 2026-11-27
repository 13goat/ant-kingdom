"""Playing episodes to learn from: sample options, record every transition (ADR 0026).

Training needs the policy to *try* things, so here options are drawn at random
in proportion to the network's softmax probabilities, from this module's own
random stream (never the world's). Evaluation stays greedy (`NetworkPolicy`).

Each ant is one trajectory: the colony shares one network, but every ant's
decisions and rewards are recorded separately (parameter sharing).

    tick t:  ant k sees s, picks option a with probability p(a|s), gets reward r
             -> one transition (s, legal, a, log p, r) for ant k

Reward (per ant, the development default; ADR 0026 discusses the colony variant):
+1 for each unit of food the ant deposits. Nothing else is rewarded or punished.
Dying is not penalised directly; a dead ant simply earns nothing more.

NumPy only: rollouts run in worker processes that never import PyTorch.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from antkingdom.behavior.decision import Decision, Observation
from antkingdom.config.models import SimulationConfig
from antkingdom.core.engine import Simulation
from antkingdom.core.rng import RandomSource
from antkingdom.learning.features import FeatureEncoder
from antkingdom.learning.network import Weights, masked, scores
from antkingdom.learning.options import Option, OptionSet

REWARDS = ("ant", "colony")


def softmax_rows(logits: np.ndarray) -> np.ndarray:
    """Row-wise softmax; -inf entries get probability exactly 0."""
    top = logits.max(axis=1, keepdims=True)
    e = np.exp(logits - top)
    return e / e.sum(axis=1, keepdims=True)


class SamplingPolicy:
    """Draws options from the network's probabilities and records what happened.

    Not pure, on purpose: it is the training-time behaviour policy. It plugs into
    the engine through `decide_batch` only.
    """

    def __init__(self, cfg: SimulationConfig, weights: Weights, seed: int) -> None:
        """Bind weights to a config, with a sampling stream of its own.

        Args:
            cfg: world E1 config.
            weights: the current network.
            seed: seed of the sampling stream (independent of the map seed).
        """
        self.options = OptionSet(cfg)
        self.encoder = FeatureEncoder(cfg, self.options)
        self.weights = weights
        self._gen = RandomSource(seed).gen
        self.records: list[tuple[np.ndarray, ...]] = []

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        """Not supported: a sampling policy decides for the whole colony at once."""
        raise TypeError("SamplingPolicy decides through decide_batch only (no explained ants)")

    def decide_batch(self, observations: Sequence[Observation]) -> list[Decision]:
        """Sample one option per ant and record the transitions of this tick."""
        n = len(observations)
        if n == 0:
            self.records.append(_empty_record())
            return []
        features = self.encoder.encode_batch(observations)
        legal = np.stack([self.options.legal(obs) for obs in observations])
        probs = softmax_rows(masked(scores(self.weights, features), legal))
        cumulative = np.cumsum(probs, axis=1)
        u = self._gen.random(n) * cumulative[:, -1]
        chosen = (cumulative > u[:, None]).argmax(axis=1)
        chosen = np.where(legal[np.arange(n), chosen], chosen, int(Option.EXPLORE))
        logp = np.log(probs[np.arange(n), chosen])
        ants = np.fromiter((obs.ant_id for obs in observations), dtype=np.int64, count=n)
        delivered = np.fromiter((obs.carrying for obs in observations), dtype=np.float64, count=n)
        reward = np.where(chosen == Option.DEPOSIT, delivered, 0.0)
        self.records.append((ants, features, legal, chosen.astype(np.int64), logp, reward))
        compile_option = self.options.compile
        return [
            compile_option(obs, Option(int(o))) for obs, o in zip(observations, chosen, strict=True)
        ]


def _empty_record() -> tuple[np.ndarray, ...]:
    from antkingdom.learning.features import N_FEATURES
    from antkingdom.learning.options import N_OPTIONS

    return (
        np.zeros(0, np.int64),
        np.zeros((0, N_FEATURES)),
        np.zeros((0, N_OPTIONS), bool),
        np.zeros(0, np.int64),
        np.zeros(0),
        np.zeros(0),
    )


@dataclass(frozen=True)
class Rollout:
    """One episode's transitions, grouped by ant and in time order within each ant.

    `end[i]` marks the last transition of an ant's trajectory. At an end, `dead[i]`
    says the ant died (no future: value 0); otherwise the episode was cut off and
    the value of `boot_features[boot_index[i]]` (its next observation) is bootstrapped.
    """

    seed: int
    sample_seed: int
    ant: np.ndarray  # (T,) int
    tick: np.ndarray  # (T,) int
    features: np.ndarray  # (T, F) float64
    legal: np.ndarray  # (T, K) bool
    option: np.ndarray  # (T,) int
    logp: np.ndarray  # (T,) log-probability under the behaviour policy
    reward: np.ndarray  # (T,)
    end: np.ndarray  # (T,) bool
    dead: np.ndarray  # (T,) bool, only meaningful where end
    boot_index: np.ndarray  # (T,) int index into boot_features, -1 if none
    boot_features: np.ndarray  # (B, F)
    food_collected: int
    alive: int

    def __len__(self) -> int:
        return int(self.ant.size)


def run_rollout(
    cfg: SimulationConfig,
    weights: Weights,
    ticks: int,
    sample_seed: int,
    reward: str = "ant",
) -> Rollout:
    """Play one episode with a sampling policy and return its transitions.

    Args:
        cfg: world E1 config; its seed picks the map.
        weights: the network to sample from.
        ticks: episode length.
        sample_seed: seed of the option-sampling stream.
        reward: "ant" (+1 per unit the ant deposits) or "colony" (each tick's total
            deposits shared equally among the ants alive that tick).
    """
    if reward not in REWARDS:
        raise ValueError(f"reward must be one of {REWARDS}, got {reward!r}")
    policy = SamplingPolicy(cfg, weights, sample_seed)
    sim = Simulation(cfg, policy=policy)
    sim.run(ticks)
    # The observation after the last tick, for bootstrapping the cut-off trajectories.
    final = sim._sense()
    final_ids = np.array([obs.ant_id for _, obs in final], dtype=np.int64)
    boot = policy.encoder.encode_batch([obs for _, obs in final])

    recs = policy.records
    ticks_of = np.concatenate([np.full(r[0].size, t, np.int64) for t, r in enumerate(recs)])
    ant = np.concatenate([r[0] for r in recs])
    features = np.concatenate([r[1] for r in recs])
    legal = np.concatenate([r[2] for r in recs])
    option = np.concatenate([r[3] for r in recs])
    logp = np.concatenate([r[4] for r in recs])
    rew = np.concatenate([r[5] for r in recs])
    if reward == "colony":
        totals = np.bincount(ticks_of, weights=rew, minlength=len(recs))
        counts = np.bincount(ticks_of, minlength=len(recs))
        rew = (totals / np.maximum(counts, 1))[ticks_of]

    order = np.lexsort((ticks_of, ant))  # by ant, then by tick
    ant, ticks_of = ant[order], ticks_of[order]
    end = np.ones(ant.size, dtype=bool)
    end[:-1] = ant[1:] != ant[:-1]
    alive_ids = set(final_ids.tolist())
    position = {int(a): i for i, a in enumerate(final_ids)}
    dead = np.zeros(ant.size, dtype=bool)
    boot_index = np.full(ant.size, -1, dtype=np.int64)
    for i in np.flatnonzero(end):
        a = int(ant[i])
        if a in alive_ids:
            boot_index[i] = position[a]
        else:
            dead[i] = True
    return Rollout(
        seed=cfg.seed,
        sample_seed=sample_seed,
        ant=ant,
        tick=ticks_of,
        features=features[order],
        legal=legal[order],
        option=option[order],
        logp=logp[order],
        reward=rew[order],
        end=end,
        dead=dead,
        boot_index=boot_index,
        boot_features=boot,
        food_collected=int(sim.colony.collected_total),
        alive=len(final_ids),
    )
