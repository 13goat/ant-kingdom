"""A small multilayer perceptron in plain NumPy: the learned brain's weights (ADR 0025).

Why NumPy and not PyTorch here? Running a trained brain needs only matrix
products, and keeping that in NumPy means:

- the simulation, the viewer and the acceptance check run without PyTorch;
- evaluation is float64 and exactly reproducible on one machine;
- PyTorch is needed only to *train* (for gradients), in `learning/torch_*.py`,
  which converts to and from `Weights`.

    features (n, F) ─▶ [W0, b0] ─tanh─▶ [W1, b1] ─tanh─▶ … ─▶ [Wk, bk] ─▶ scores (n, options)

Scores for illegal options are set to -inf before choosing, so a masked option
can never be picked.

The products use `np.einsum`, not `@`. With `@`, BLAS picks a different kernel
for a different number of rows, so one ant's scores changed in the last bits with
the number of ants alive (M4.1 review). `einsum` computes each row the same way
whatever the batch: an ant's choice depends on its own observation only.
Bit-exactness across different CPUs is still not promised (`tanh` and SIMD differ).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

import numpy as np
from numpy.random import Generator

from antkingdom.core.rng import RandomSource
from antkingdom.learning.features import FEATURE_NAMES, FEATURE_VERSION, N_FEATURES
from antkingdom.learning.options import N_OPTIONS, OPTION_NAMES

FORMAT = "antkingdom-mlp-1"


@dataclass(frozen=True)
class Weights:
    """The parameters of one MLP: matrices (in, out) and bias vectors (out,), float64."""

    matrices: tuple[np.ndarray, ...]
    biases: tuple[np.ndarray, ...]

    def __post_init__(self) -> None:
        # Keep private read-only copies: a brain must not change after it is built.
        object.__setattr__(self, "matrices", tuple(_frozen(m) for m in self.matrices))
        object.__setattr__(self, "biases", tuple(_frozen(b) for b in self.biases))
        if len(self.matrices) != len(self.biases) or not self.matrices:
            raise ValueError("need one bias per matrix, and at least one layer")
        for i, (m, b) in enumerate(zip(self.matrices, self.biases, strict=True)):
            if m.ndim != 2 or b.shape != (m.shape[1],):
                raise ValueError(f"layer {i}: matrix {m.shape} does not fit bias {b.shape}")
            if i and m.shape[0] != self.matrices[i - 1].shape[1]:
                raise ValueError(f"layer {i} input {m.shape[0]} != previous output")
        for i, (m, b) in enumerate(zip(self.matrices, self.biases, strict=True)):
            if m.dtype != np.float64 or b.dtype != np.float64:
                raise ValueError(f"layer {i}: weights must be float64")
            if not (np.isfinite(m).all() and np.isfinite(b).all()):
                raise ValueError(f"layer {i}: weights must be finite (no NaN or inf)")
        if self.sizes[0] != N_FEATURES or self.sizes[-1] != N_OPTIONS:
            raise ValueError(
                f"network must map {N_FEATURES} features to {N_OPTIONS} options, got {self.sizes}"
            )

    @property
    def sizes(self) -> tuple[int, ...]:
        """Layer widths, input first: e.g. (28, 64, 64, 9)."""
        return (self.matrices[0].shape[0], *(m.shape[1] for m in self.matrices))

    @property
    def parameter_count(self) -> int:
        """Total number of learned numbers."""
        return sum(m.size + b.size for m, b in zip(self.matrices, self.biases, strict=True))

    def digest(self) -> str:
        """Short content hash of the exact weights (and the layout they assume)."""
        h = hashlib.sha256(_metadata(self.sizes).encode())
        for m, b in zip(self.matrices, self.biases, strict=True):
            h.update(np.ascontiguousarray(m, dtype=np.float64).tobytes())
            h.update(np.ascontiguousarray(b, dtype=np.float64).tobytes())
        return h.hexdigest()[:16]


def _frozen(a: np.ndarray) -> np.ndarray:
    copy = np.array(a, copy=True)
    copy.flags.writeable = False
    return copy


def init_weights(hidden: tuple[int, ...] = (64, 64), seed: int = 0) -> Weights:
    """Random weights: scaled Gaussian, the last layer near zero.

    A near-zero last layer gives every legal option almost the same score, so an
    untrained policy starts out close to uniformly random, not confidently wrong.

    Args:
        hidden: widths of the hidden layers.
        seed: the initialisation's own seed (independent of any world seed).
    """
    gen = RandomSource(seed).gen
    sizes = (N_FEATURES, *hidden, N_OPTIONS)
    matrices, biases = [], []
    for i, (n_in, n_out) in enumerate(pairwise(sizes)):
        scale = 0.01 if i == len(sizes) - 2 else 1.0
        matrices.append(gen.standard_normal((n_in, n_out)) * (scale / np.sqrt(n_in)))
        biases.append(np.zeros(n_out))
    return Weights(tuple(matrices), tuple(biases))


def with_temperature(weights: Weights, temperature: float) -> Weights:
    """The same network with every score divided by `temperature`.

    The ranking of options is unchanged; only how sure the brain is changes. Used to
    soften the imitation brain before RL (M4.3): cloned to near-certainty, it gave
    PPO no gradient and never tried anything else.
    """
    if temperature <= 0:
        raise ValueError(f"temperature must be > 0, got {temperature}")
    return Weights(
        (*weights.matrices[:-1], weights.matrices[-1] / temperature),
        (*weights.biases[:-1], weights.biases[-1] / temperature),
    )


def scores(weights: Weights, features: np.ndarray) -> np.ndarray:
    """Forward pass: (n, N_FEATURES) -> (n, N_OPTIONS) raw scores (logits)."""
    x = features
    last = len(weights.matrices) - 1
    for i, (m, b) in enumerate(zip(weights.matrices, weights.biases, strict=True)):
        x = np.einsum("ni,io->no", x, m) + b
        if i < last:
            x = np.tanh(x)
    return x


def masked(logits: np.ndarray, legal: np.ndarray) -> np.ndarray:
    """Scores with illegal options set to -inf."""
    return np.where(legal, logits, -np.inf)


def best_options(weights: Weights, features: np.ndarray, legal: np.ndarray) -> np.ndarray:
    """Greedy choice: the legal option with the highest score (first on ties)."""
    return np.argmax(masked(scores(weights, features), legal), axis=1)


def softmax_rows(logits: np.ndarray) -> np.ndarray:
    """Row-wise softmax; -inf entries get probability exactly 0."""
    top = logits.max(axis=1, keepdims=True)
    e = np.exp(logits - top)
    return e / e.sum(axis=1, keepdims=True)


def probabilities(weights: Weights, features: np.ndarray, legal: np.ndarray) -> np.ndarray:
    """The policy's probability of each option (0 for illegal ones)."""
    return softmax_rows(masked(scores(weights, features), legal))


def sample_options(probs: np.ndarray, legal: np.ndarray, gen: Generator) -> np.ndarray:
    """Draw one option per row in proportion to `probs`, one uniform number per row.

    The single definition of sampling, used both in training and by a sampling brain
    (ADR 0025 rev 2), so the brain evaluated is exactly the brain trained.
    """
    n = probs.shape[0]
    cumulative = np.cumsum(probs, axis=1)
    u = gen.random(n) * cumulative[:, -1]
    chosen = (cumulative > u[:, None]).argmax(axis=1)
    # Rounding can never land on an illegal option, but make it impossible anyway.
    return np.where(legal[np.arange(n), chosen], chosen, 0)


# ------------------------------------------------------------------- files


def _metadata(sizes: tuple[int, ...]) -> str:
    return json.dumps(
        {
            "format": FORMAT,
            "sizes": list(sizes),
            "activation": "tanh",
            "feature_version": FEATURE_VERSION,
            "features": list(FEATURE_NAMES),
            "options": list(OPTION_NAMES),
        },
        sort_keys=True,
    )


def save_weights(weights: Weights, path: str | Path) -> str:
    """Write weights to a .npz file (no pickle). Returns the weights' digest."""
    arrays = {f"W{i}": m for i, m in enumerate(weights.matrices)}
    arrays |= {f"b{i}": b for i, b in enumerate(weights.biases)}
    arrays["metadata"] = np.array(_metadata(weights.sizes))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fh:
        np.savez(fh, **arrays)
    return weights.digest()


def load_weights(path: str | Path) -> Weights:
    """Read weights saved by `save_weights`.

    Raises:
        ValueError: if the file was made for another feature list or option set.
    """
    with np.load(Path(path), allow_pickle=False) as data:
        try:
            meta = json.loads(str(data["metadata"]))
            n = len(meta["sizes"]) - 1
            weights = Weights(
                tuple(np.array(data[f"W{i}"], dtype=np.float64) for i in range(n)),
                tuple(np.array(data[f"b{i}"], dtype=np.float64) for i in range(n)),
            )
        except (KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError(f"{path}: not a brain file ({exc})") from exc
    expected = json.loads(_metadata(weights.sizes))
    if meta != expected:
        diff = sorted(k for k in expected if meta.get(k) != expected[k])
        raise ValueError(f"{path}: made for a different brain layout (differs in {diff})")
    return weights
