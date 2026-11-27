"""The NumPy MLP mirrored in PyTorch, for training only (ADR 0024, 0025).

Needs the optional extra: `uv sync --extra rl`. Nothing in `src/` imports this
module (a test enforces it); training scripts and tests do.

The two networks are the same function: `from_weights` copies NumPy weights in,
`to_weights` copies them back out, and a test checks that both forward passes agree.
A trained brain is therefore always saved, loaded and evaluated as NumPy `Weights`.
"""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import torch
from torch import nn

from antkingdom.learning.network import Weights


def make_deterministic(seed: int, threads: int = 1) -> None:
    """Seed PyTorch, fix its thread count and use deterministic kernels.

    Same seed, same thread count, same machine, same PyTorch version -> the same
    training, bit for bit (checked for 1, 4 and 8 threads in M4.3). A different
    thread count gives different (equally valid) weights, so it is recorded.
    Across machines or versions nothing is guaranteed (ADR 0025).
    """
    torch.manual_seed(seed)
    torch.set_num_threads(threads)
    torch.use_deterministic_algorithms(True)


class TorchMLP(nn.Module):
    """tanh hidden layers, linear output: the same layout as `network.scores`."""

    def __init__(self, sizes: tuple[int, ...]) -> None:
        """Layers for widths `sizes` (input first), float64."""
        super().__init__()
        self.sizes = tuple(sizes)
        self.layers = nn.ModuleList(
            nn.Linear(n_in, n_out, dtype=torch.float64) for n_in, n_out in pairwise(sizes)
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """(n, features) -> (n, options) scores."""
        last = len(self.layers) - 1
        for i, layer in enumerate(self.layers):
            x = layer(x)
            if i < last:
                x = torch.tanh(x)
        return x


def from_weights(weights: Weights) -> TorchMLP:
    """A PyTorch network holding exactly these weights."""
    model = TorchMLP(weights.sizes)
    with torch.no_grad():
        for layer, m, b in zip(model.layers, weights.matrices, weights.biases, strict=True):
            layer.weight.copy_(torch.from_numpy(np.array(m.T)))
            layer.bias.copy_(torch.from_numpy(np.array(b)))
    return model


def to_weights(model: TorchMLP) -> Weights:
    """The network's current weights as NumPy `Weights` (copies)."""
    with torch.no_grad():
        matrices = tuple(layer.weight.detach().numpy().T.copy() for layer in model.layers)
        biases = tuple(layer.bias.detach().numpy().copy() for layer in model.layers)
    return Weights(matrices, biases)
