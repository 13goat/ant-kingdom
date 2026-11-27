"""Collecting imitation data: what the rules would choose in the states a brain visits.

Behavioural cloning learns from states the *rules* visit. A cloned network that
makes one small mistake drifts into states the rules never reached, where it was
never taught. DAgger (dataset aggregation) fixes that: let the network drive,
ask the rules what they would have done in each state it reaches, add those
labels to the data, retrain, repeat.

    driver = rules     -> behavioural cloning data
    driver = network   -> DAgger data (the network acts, the rules label)

NumPy only. The training step itself is in `torch_imitation.py`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from antkingdom.behavior.decision import Decision, Observation
from antkingdom.config.models import SimulationConfig
from antkingdom.core.engine import Simulation
from antkingdom.learning.features import FeatureEncoder
from antkingdom.learning.network import Weights
from antkingdom.learning.options import OptionSet
from antkingdom.learning.policy import NetworkPolicy, RulesThroughOptions
from antkingdom.learning.seeds import refuse_test_seeds


@dataclass(frozen=True)
class Labelled:
    """States with the rules' choice in each."""

    features: np.ndarray  # (n, F)
    legal: np.ndarray  # (n, K) bool
    label: np.ndarray  # (n,) the rules' option
    driver_choice: np.ndarray  # (n,) what the driving policy actually did

    def __len__(self) -> int:
        return int(self.label.size)

    @staticmethod
    def concat(parts: Sequence[Labelled]) -> Labelled:
        """Join several datasets."""
        return Labelled(
            np.concatenate([p.features for p in parts]),
            np.concatenate([p.legal for p in parts]),
            np.concatenate([p.label for p in parts]),
            np.concatenate([p.driver_choice for p in parts]),
        )


class _Labeller:
    """Lets `driver` act; records features, masks and the rules' label every `every` ticks."""

    def __init__(
        self,
        cfg: SimulationConfig,
        driver: Weights | None,
        every: int,
        sample_seed: int | None = None,
    ) -> None:
        self.options = OptionSet(cfg)
        self.encoder = FeatureEncoder(cfg, self.options)
        self.rules = RulesThroughOptions(cfg)
        self.network = NetworkPolicy(cfg, driver, sample_seed) if driver is not None else None
        self.every = every
        self.calls = 0
        self.parts: list[tuple[np.ndarray, ...]] = []

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        return self.decide_batch([obs])[0]

    def decide_batch(self, observations: Sequence[Observation]) -> list[Decision]:
        labels = [self.rules.choose(obs) for obs in observations]
        if self.network is not None:
            decisions = self.network.decide_batch(observations)
            driven = [
                self.options.label(o, d) for o, d in zip(observations, decisions, strict=True)
            ]
        else:
            decisions = [
                self.options.compile(o, a) for o, a in zip(observations, labels, strict=True)
            ]
            driven = labels
        if observations and self.calls % self.every == 0:
            self.parts.append(
                (
                    self.encoder.encode_batch(observations),
                    np.stack([self.options.legal(o) for o in observations]),
                    np.array(labels, dtype=np.int64),
                    np.array(driven, dtype=np.int64),
                )
            )
        self.calls += 1
        return decisions


def collect(
    cfg: SimulationConfig,
    ticks: int,
    driver: Weights | None = None,
    every: int = 1,
    sample_seed: int | None = None,
) -> Labelled:
    """One episode of labelled states.

    Args:
        cfg: world E1 config (its seed picks the map).
        ticks: episode length.
        driver: None = the rules act (cloning); weights = that network acts (DAgger).
        every: keep the states of every n-th tick (neighbouring ticks are near copies).
        sample_seed: with a driver, the network samples from this seed (None = greedy).
    """
    refuse_test_seeds([cfg.seed])  # imitation never learns from a test map
    labeller = _Labeller(cfg, driver, every, sample_seed)
    Simulation(cfg, policy=labeller).run(ticks)
    f, m, y, d = (np.concatenate([p[i] for p in labeller.parts]) for i in range(4))
    return Labelled(f, m, y, d)
