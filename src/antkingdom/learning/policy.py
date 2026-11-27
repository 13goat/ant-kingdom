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
from antkingdom.learning.features import FeatureEncoder
from antkingdom.learning.network import Weights, best_options, masked, scores
from antkingdom.learning.options import Option, OptionSet


class NetworkPolicy:
    """The learned worker brain, acting greedily: the best legal option, every tick.

    Greedy means deterministic, so this is a pure policy like the rules. (Training
    samples options instead; that happens in the trainer, with its own random stream.)
    """

    def __init__(self, cfg: SimulationConfig, weights: Weights) -> None:
        """Bind a set of weights to one simulation's config (world E1)."""
        self.options = OptionSet(cfg)
        self.encoder = FeatureEncoder(cfg, self.options)
        self.weights = weights

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        """One ant's choice. Same as `decide_batch([obs])[0]`."""
        return self.decide_batch([obs], explain=explain)[0]

    def decide_batch(
        self, observations: Sequence[Observation], explain: bool = False
    ) -> list[Decision]:
        """Every ant's choice from one forward pass."""
        if not observations:
            return []
        features = self.encoder.encode_batch(observations)
        legal = np.stack([self.options.legal(obs) for obs in observations])
        chosen = best_options(self.weights, features, legal)
        compile_option = self.options.compile
        decisions = [
            compile_option(obs, Option(int(o))) for obs, o in zip(observations, chosen, strict=True)
        ]
        if explain:
            decisions = [
                self._explained(d, f, m) for d, f, m in zip(decisions, features, legal, strict=True)
            ]
        return decisions

    def _explained(self, decision: Decision, features: np.ndarray, legal: np.ndarray) -> Decision:
        row = masked(scores(self.weights, features[None, :]), legal[None, :])[0]
        ranked = sorted((float(s), Option(i).name) for i, s in enumerate(row) if np.isfinite(s))[
            ::-1
        ]
        return replace(
            decision,
            reasons=("network scores (legal options):", *(f"{n} {s:+.3f}" for s, n in ranked)),
        )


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
