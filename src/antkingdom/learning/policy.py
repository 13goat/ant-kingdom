"""Brains that choose options: the learned network, and the rules routed through options.

Both satisfy the engine's `Policy` contract (pure `Observation -> Decision`) and
also offer `decide_batch`, which the engine uses when present: one forward pass
for the whole colony per tick instead of one per ant.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

import numpy as np

from antkingdom.behavior.decision import Decision, Observation
from antkingdom.behavior.policy import RuleBasedPolicy
from antkingdom.config.models import SimulationConfig
from antkingdom.core.rng import RandomSource
from antkingdom.learning.features import FeatureEncoder
from antkingdom.learning.network import (
    Weights,
    best_options,
    masked,
    probabilities,
    sample_options,
    scores,
)
from antkingdom.learning.options import Option, OptionSet


class NetworkPolicy:
    """The learned worker brain.

    Two ways to act (ADR 0025 rev 2, chosen by the owner after M4.2 step 1):

    - **sampling** (`sample_seed` given; the default for the experiment): draw each
      ant's option in proportion to the network's probabilities, from the brain's own
      random stream. This is the policy PPO trains. Same weights + same seed + same map
      = the same run, bit for bit (on one machine).
    - **greedy** (`sample_seed=None`): always the highest-scoring legal option. Pure,
      but it can loop forever in states training only ever left by chance.
    """

    def __init__(
        self, cfg: SimulationConfig, weights: Weights, sample_seed: int | None = None
    ) -> None:
        """Bind a set of weights to one simulation's config (world E1).

        Args:
            cfg: the simulation config.
            weights: the network.
            sample_seed: seed of the brain's sampling stream; None = act greedily.
        """
        self.options = OptionSet(cfg)
        self.encoder = FeatureEncoder(cfg, self.options)
        self.weights = weights
        self.sample_seed = sample_seed
        self._gen = RandomSource(sample_seed).gen if sample_seed is not None else None

    @property
    def sampling(self) -> bool:
        """True if options are drawn at random (from the brain's own stream)."""
        return self._gen is not None

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        """One ant's choice (draws from the stream when sampling)."""
        decision = self.decide_batch([obs])[0]
        return self.explain(obs, decision) if explain else decision

    def choose(self, features: np.ndarray, legal: np.ndarray) -> np.ndarray:
        """Option per row: sampled or greedy."""
        if self._gen is None:
            return best_options(self.weights, features, legal)
        return sample_options(probabilities(self.weights, features, legal), legal, self._gen)

    def decide_batch(self, observations: Sequence[Observation]) -> list[Decision]:
        """Every ant's choice from one forward pass."""
        if not observations:
            return []
        features = self.encoder.encode_batch(observations)
        legal = np.stack([self.options.legal(obs) for obs in observations])
        chosen = self.choose(features, legal)
        compile_option = self.options.compile
        return [
            compile_option(obs, Option(int(o))) for obs, o in zip(observations, chosen, strict=True)
        ]

    def explain(self, obs: Observation, decision: Decision) -> Decision:
        """The applied decision with the network's view of it as reasons.

        The engine calls this for explained ants instead of deciding again, so the
        log describes the choice actually made and no random number is drawn.
        """
        features = self.encoder.encode(obs)[None, :]
        legal = self.options.legal(obs)[None, :]
        made = self.options.label(obs, decision).name
        if self._gen is None:
            row = masked(scores(self.weights, features), legal)[0]
            head, fmt = (f"greedy: chose {made}", "scores of legal options:"), "{:+.3f}"
        else:
            row = probabilities(self.weights, features, legal)[0]
            head, fmt = (f"sampled: chose {made}", "probabilities of legal options:"), "{:.1%}"
        ranked = sorted(
            ((float(v), Option(i).name) for i, v in enumerate(row) if legal[0, i]), reverse=True
        )
        return replace(decision, reasons=(*head, *(f"{n} {fmt.format(v)}" for v, n in ranked)))


class RulesThroughOptions:
    """The rule-based policy, forced through the option set.

    Each rule decision is labelled as an option and compiled back. If the option
    set loses nothing, this reproduces the rule-based run bit for bit; the parity
    test checks exactly that. Later it also provides imitation targets.
    """

    def __init__(self, cfg: SimulationConfig) -> None:
        """Wrap the rules for one simulation's config (world E1)."""
        self.options = OptionSet(cfg)
        self.rules = RuleBasedPolicy(cfg.colony, cfg.pheromone, cfg.roles, cfg.danger)

    def choose(self, obs: Observation) -> Option:
        """The option the rules pick for this observation."""
        return self.options.label(obs, self.rules.decide(obs))

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        """The rules' choice, rebuilt from its option (with the rules' reasons if asked)."""
        rule = self.rules.decide(obs, explain)
        rebuilt = self.options.compile(obs, self.options.label(obs, rule))
        return replace(rebuilt, reasons=rule.reasons) if explain else rebuilt
