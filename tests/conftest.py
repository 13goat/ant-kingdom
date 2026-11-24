"""Shared fixtures. Plain helpers live in tests/helpers.py (importable as `helpers`)."""

from __future__ import annotations

import pytest

from antkingdom.config import SimulationConfig
from helpers import make_config


@pytest.fixture
def small_cfg() -> SimulationConfig:
    """The default small config."""
    return make_config()
