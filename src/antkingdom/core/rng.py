"""The one only source of randomness in the simulation.

Nothing else in `src/antkingdom/` may import `random` or call `np.random.*`.
`tests/test_architecture.py` enforces that; this module is the sole exemption.

Why wrap numpy's Generator instead of passing it around directly?
Because a snapshot must save and restore the *exact* position in the random
stream. Loading a save and continuing has to produce the same future as never
having saved at all, and that is impossible unless the stream position travels
with the snapshot.
"""

from __future__ import annotations

import copy
from typing import Any

from numpy.random import PCG64, Generator


class RandomSource:
    """Owns one seeded bit generator for an entire simulation run."""

    def __init__(self, seed: int) -> None:
        """Create a reproducible source from an integer seed."""
        self._seed = int(seed)
        self._gen = Generator(PCG64(self._seed))

    @property
    def seed(self) -> int:
        """The seed this source was created with."""
        return self._seed

    @property
    def gen(self) -> Generator:
        """The underlying numpy Generator, for callers that need it"""
        return self._gen

    def get_state(self) -> dict[str, Any]:
        """Return a snapshot of the exact position in the random stream."""
        return copy.deepcopy(self._gen.bit_generator.state)

    def set_state(self, state: dict[str, Any]) -> None:
        """Restore a previously captured stream position."""
        self._gen.bit_generator.state = copy.deepcopy(state)
