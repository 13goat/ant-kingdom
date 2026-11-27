"""Phase 4: a learned worker brain (ADR 0024, 0025).

This package never imports PyTorch at module level. Running a trained brain needs
NumPy only; PyTorch (the optional `rl` extra) is used for training, in
`learning/torch_*.py` modules that nothing else imports.
"""

from antkingdom.learning.features import FEATURE_NAMES, FEATURE_VERSION, N_FEATURES, FeatureEncoder
from antkingdom.learning.network import (
    Weights,
    best_options,
    init_weights,
    load_weights,
    save_weights,
    scores,
)
from antkingdom.learning.options import N_OPTIONS, Option, OptionSet, check_supported
from antkingdom.learning.policy import NetworkPolicy, RulesThroughOptions

__all__ = [
    "FEATURE_NAMES",
    "FEATURE_VERSION",
    "N_FEATURES",
    "N_OPTIONS",
    "FeatureEncoder",
    "NetworkPolicy",
    "Option",
    "OptionSet",
    "RulesThroughOptions",
    "Weights",
    "best_options",
    "check_supported",
    "init_weights",
    "load_weights",
    "save_weights",
    "scores",
]
