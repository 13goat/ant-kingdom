"""Training a network to choose what the rules choose (cross-entropy). Needs PyTorch.

Loss = mean over states of -log p(rule's option | state), the softmax taken over
legal options only. This is ordinary supervised classification.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch

from antkingdom.core.rng import RandomSource
from antkingdom.learning.imitation import Labelled
from antkingdom.learning.network import Weights, best_options
from antkingdom.learning.torch_net import from_weights, to_weights
from antkingdom.learning.torch_ppo import masked_log_probs


@dataclass(frozen=True)
class ImitationSettings:
    """Hyperparameters of one cloning fit."""

    lr: float = 1e-3
    epochs: int = 10
    minibatch: int = 2048
    seed: int = 0


def agreement(weights: Weights, data: Labelled) -> float:
    """Share of states where the greedy network picks the rules' option."""
    if len(data) == 0:
        return float("nan")
    return float((best_options(weights, data.features, data.legal) == data.label).mean())


def fit(weights: Weights, data: Labelled, settings: ImitationSettings | None = None) -> Weights:
    """Continue training `weights` on `data`; returns the new weights."""
    s = settings or ImitationSettings()
    torch.manual_seed(s.seed)
    gen = RandomSource(s.seed).gen
    model = from_weights(weights)
    optimizer = torch.optim.Adam(model.parameters(), lr=s.lr)
    x = torch.from_numpy(data.features)
    m = torch.from_numpy(data.legal)
    y = torch.from_numpy(data.label)
    n = len(data)
    for _ in range(s.epochs):
        order = torch.from_numpy(gen.permutation(n))
        for start in range(0, n, s.minibatch):
            idx = order[start : start + s.minibatch]
            logps = masked_log_probs(model(x[idx]), m[idx])
            loss = -logps.gather(1, y[idx, None]).mean()
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    return to_weights(model)


def class_balance(data: Labelled) -> np.ndarray:
    """How often each option is the rules' choice (for reports)."""
    from antkingdom.learning.options import N_OPTIONS

    return np.bincount(data.label, minlength=N_OPTIONS) / max(len(data), 1)
