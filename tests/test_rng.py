"""The random source must be reproducible and snapshot-able."""

from __future__ import annotations

from antkingdom.core.rng import RandomSource


def test_same_seed_gives_same_numbers() -> None:
    a = RandomSource(42)
    b = RandomSource(42)
    assert [a.gen.random() for _ in range(20)] == [b.gen.random() for _ in range(20)]


def test_different_seed_gives_different_numbers() -> None:
    a = RandomSource(42)
    b = RandomSource(43)
    assert [a.gen.random() for _ in range(20)] != [b.gen.random() for _ in range(20)]


def test_state_round_trip_resumes_the_same_stream() -> None:
    src = RandomSource(7)
    _ = [src.gen.random() for _ in range(10)]

    saved = src.get_state()
    expected = [src.gen.random() for _ in range(5)]

    src.set_state(saved)
    assert [src.gen.random() for _ in range(5)] == expected


def test_saved_state_is_not_mutated_by_later_draws() -> None:
    """A snapshot must be a copy, or save/load silently diverges in M1.6."""
    src = RandomSource(7)
    saved = src.get_state()
    before = str(saved)

    _ = [src.gen.random() for _ in range(100)]

    assert str(saved) == before
