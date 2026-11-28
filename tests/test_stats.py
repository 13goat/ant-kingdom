"""The paired t-test used to judge every experiment."""

from __future__ import annotations

import math

import pytest

from antkingdom.stats import mean_sd, paired, t_critical, welch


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


def test_welch_matches_a_hand_computation() -> None:
    """a = 1..5 (mean 3, var 2.5), b = 2,4,..,12 (mean 7, var 14)."""
    r = welch([1, 2, 3, 4, 5], [2, 4, 6, 8, 10, 12])
    assert r.mean_diff == -4
    assert r.t == pytest.approx(-4 / math.sqrt(2.5 / 5 + 14 / 6))
    assert r.df == pytest.approx((0.5 + 14 / 6) ** 2 / (0.5**2 / 4 + (14 / 6) ** 2 / 5))
    assert r.significant == (abs(r.t) > t_critical(math.floor(r.df)))
    assert (r.n_a, r.n_b) == (5, 6)


def test_welch_verdicts_and_edges() -> None:
    high = welch([10, 11, 12, 13], [1, 2, 3, 4])
    assert high.significant
    assert high.verdict("higher") == "supported"
    assert high.verdict("lower") == "contradicted"
    assert welch([1, 2, 3, 4], [1.1, 2, 3, 3.9]).verdict("higher") == "inconclusive"
    assert welch([5, 5], [5, 5]).t == 0.0
    assert welch([6, 6], [5, 5]).t == math.inf
    with pytest.raises(ValueError, match="at least 2"):
        welch([1], [1, 2])


def test_equivalence_matches_a_hand_computation() -> None:
    from antkingdom.stats import equivalence

    treatment = [10.0, 12.0, 11.0, 9.0, 13.0]
    control = [10.0, 10.0, 10.0, 10.0, 10.0]
    # diffs 0, 2, 1, -1, 3: mean 1.0, sd 1.5811, n 5, one-sided t(4) = 2.132
    r = equivalence(treatment, control, margin=3.0)
    half = 2.132 * 1.5811388300841898 / math.sqrt(5)
    assert r.mean_diff == pytest.approx(1.0)
    assert r.low == pytest.approx(1.0 - half) and r.high == pytest.approx(1.0 + half)
    assert r.equivalent  # (-0.51, 2.51) inside (-3, 3)
    assert not equivalence(treatment, control, margin=2.0).equivalent  # 2.51 > 2


def test_equivalence_edges() -> None:
    from antkingdom.stats import equivalence, t_critical_one_sided

    assert t_critical_one_sided(29) == 1.708  # df rounded down to the table's 25: stricter
    with pytest.raises(ValueError):
        equivalence([1.0], [1.0, 2.0], 1.0)
    with pytest.raises(ValueError):
        equivalence([1.0, 2.0], [1.0, 2.0], 0.0)
    assert not equivalence([1.0], [1.0], 1.0).equivalent  # too few pairs
