"""The paired t-test used to judge every experiment."""

from __future__ import annotations

import math

import pytest

from antkingdom.stats import mean_sd, paired, t_critical


def test_t_values_match_a_hand_computation() -> None:
    # diffs = [-2, -4, -6]: mean -4, sd 2, t = -4 / (2 / sqrt 3) = -3.4641
    result = paired([8, 6, 4], [10, 10, 10])
    assert result.n == 3
    assert result.mean_diff == pytest.approx(-4.0)
    assert result.sd_diff == pytest.approx(2.0)
    assert result.t == pytest.approx(-3.4641, abs=1e-4)
    assert t_critical(2) == 4.303
    assert not result.significant  # |t| 3.46 is below the df-2 critical value


def test_significance_uses_the_critical_value() -> None:
    weak = paired([8, 6, 4], [10, 10, 10])  # |t| 3.46 < 4.303 (df 2)
    assert not weak.significant
    strong = paired([1, 2, 3, 4, 5, 6], [11, 12, 13, 14, 15, 17])
    assert strong.significant and strong.verdict("lower") == "supported"


def test_verdict_directions() -> None:
    lower = paired([1.0, 2.0, 3.0, 4.0], [10.0, 12.0, 13.0, 15.0])
    assert lower.verdict("lower") == "supported"
    assert lower.verdict("higher") == "contradicted"
    assert lower.verdict("any") == "supported"
    noise = paired([1.0, 3.0, 2.0, 4.0], [2.0, 2.0, 3.0, 3.0])
    assert noise.verdict("lower") == "inconclusive"


def test_missing_values_are_dropped_and_counted() -> None:
    result = paired([1.0, math.nan, 3.0], [2.0, 2.0, math.nan])
    assert result.dropped == 2 and result.n == 1
    assert result.verdict("lower") == "inconclusive"


def test_unmatched_lengths_are_rejected() -> None:
    with pytest.raises(ValueError):
        paired([1.0], [1.0, 2.0])


def test_table_lookup_is_conservative_between_rows() -> None:
    assert t_critical(9) == 2.262
    assert t_critical(11) == t_critical(10)  # 11 is not in the table: use 10 (stricter)
    with pytest.raises(ValueError):
        t_critical(0)


def test_mean_sd_ignores_nan() -> None:
    assert mean_sd([1.0, math.nan, 3.0]) == (2.0, pytest.approx(1.4142, abs=1e-4), 2)


def test_direction_counts_follow_the_expected_direction() -> None:
    r = paired([12.0, 14.0, 9.0], [10.0, 10.0, 10.0])  # +2, +4, -1
    assert r.in_direction("higher") == "2/3 higher"
    assert r.in_direction("lower") == "1/3 lower"
    assert r.in_direction("any") == "1 lower, 2 higher"
