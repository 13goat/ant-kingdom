"""Small, dependency-free statistics for paired experiments (ADR 0011).

Experiments in this project run every condition on the same seeds (maps), so
the right comparison is *paired*: per-seed differences, then a one-sample t
test on those differences. Critical values come from Student's t table, which
keeps the project free of a SciPy dependency for one function.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass

# Two-sided 5% critical values of Student's t, by degrees of freedom.
T_CRIT_05 = {
    1: 12.706,
    2: 4.303,
    3: 3.182,
    4: 2.776,
    5: 2.571,
    6: 2.447,
    7: 2.365,
    8: 2.306,
    9: 2.262,
    10: 2.228,
    12: 2.179,
    15: 2.131,
    20: 2.086,
    25: 2.060,
    30: 2.042,
}


# One-sided 5% critical values (= two-sided 10%), for equivalence tests (TOST).
T_CRIT_ONE_SIDED_05 = {
    1: 6.314,
    2: 2.920,
    3: 2.353,
    4: 2.132,
    5: 2.015,
    6: 1.943,
    7: 1.895,
    8: 1.860,
    9: 1.833,
    10: 1.812,
    12: 1.782,
    15: 1.753,
    20: 1.725,
    25: 1.708,
    30: 1.697,
}


def t_critical(df: int) -> float:
    """5% two-sided critical t. Between table rows, the lower df is used (stricter)."""
    if df < 1:
        raise ValueError(f"degrees of freedom must be >= 1, got {df}")
    return T_CRIT_05[max(k for k in T_CRIT_05 if k <= df)]


@dataclass(frozen=True)
class PairedResult:
    """Outcome of a paired comparison of `treatment` against `control`."""

    n: int  # pairs used
    dropped: int  # pairs with a missing (NaN) value on either side
    mean_diff: float  # mean of (treatment - control)
    sd_diff: float
    t: float
    significant: bool  # |t| above the 5% two-sided critical value
    improved: int  # pairs where treatment < control
    worsened: int = 0  # pairs where treatment > control

    def in_direction(self, expected: str) -> str:
        """How many pairs moved the expected way, as text (e.g. "9/10 lower")."""
        if expected == "lower":
            return f"{self.improved}/{self.n} lower"
        if expected == "higher":
            return f"{self.worsened}/{self.n} higher"
        return f"{self.improved} lower, {self.worsened} higher"

    def verdict(self, expected: str) -> str:
        """'supported', 'contradicted' or 'inconclusive' for an expected direction.

        Args:
            expected: 'lower', 'higher', or 'any'.
        """
        if not self.significant:
            return "inconclusive"
        if expected == "any":
            return "supported"
        went_lower = self.mean_diff < 0
        if (expected == "lower") == went_lower:
            return "supported"
        return "contradicted"


def paired(treatment: Sequence[float], control: Sequence[float]) -> PairedResult:
    """Paired t-test of treatment vs control, matched by position (seed).

    Raises:
        ValueError: if the sequences differ in length.
    """
    if len(treatment) != len(control):
        raise ValueError(f"need matched pairs, got {len(treatment)} and {len(control)}")
    diffs = [
        t - c
        for t, c in zip(treatment, control, strict=True)
        if not (math.isnan(t) or math.isnan(c))
    ]
    dropped = len(treatment) - len(diffs)
    n = len(diffs)
    if n < 2:
        return PairedResult(n, dropped, math.nan, math.nan, math.nan, False, 0)
    mean = statistics.fmean(diffs)
    sd = statistics.stdev(diffs)
    if sd == 0:
        t = 0.0 if mean == 0 else math.copysign(math.inf, mean)
    else:
        t = mean / (sd / math.sqrt(n))
    return PairedResult(
        n=n,
        dropped=dropped,
        mean_diff=mean,
        sd_diff=sd,
        t=t,
        significant=abs(t) > t_critical(n - 1),
        improved=sum(d < 0 for d in diffs),
        worsened=sum(d > 0 for d in diffs),
    )


def mean_sd(values: Sequence[float]) -> tuple[float, float, int]:
    """Mean, sample sd, and count of non-NaN values."""
    clean = [v for v in values if not math.isnan(v)]
    if not clean:
        return math.nan, math.nan, 0
    sd = statistics.stdev(clean) if len(clean) > 1 else 0.0
    return statistics.fmean(clean), sd, len(clean)


@dataclass(frozen=True)
class WelchResult:
    """Outcome of comparing two independent groups (unequal variances allowed)."""

    n_a: int
    n_b: int
    mean_diff: float  # mean(a) - mean(b)
    t: float
    df: float  # Welch-Satterthwaite degrees of freedom
    significant: bool  # |t| above the 5% two-sided critical value at floor(df)

    def verdict(self, expected: str) -> str:
        """'supported', 'contradicted' or 'inconclusive' for 'lower' or 'higher' (a vs b)."""
        if not self.significant:
            return "inconclusive"
        return "supported" if (expected == "lower") == (self.mean_diff < 0) else "contradicted"


def welch(a: Sequence[float], b: Sequence[float]) -> WelchResult:
    """Welch's two-sample t-test: are the means of two independent groups different?

    For groups that are not matched pair by pair - e.g. a measure taken on one
    set of maps against the same measure on a different set of maps.

    Raises:
        ValueError: if either group has fewer than two values.
    """
    if len(a) < 2 or len(b) < 2:
        raise ValueError(f"each group needs at least 2 values, got {len(a)} and {len(b)}")
    diff = statistics.fmean(a) - statistics.fmean(b)
    va, vb = statistics.variance(a) / len(a), statistics.variance(b) / len(b)
    if va + vb == 0:
        t = 0.0 if diff == 0 else math.copysign(math.inf, diff)
        df = float(len(a) + len(b) - 2)
    else:
        t = diff / math.sqrt(va + vb)
        df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    return WelchResult(len(a), len(b), diff, t, df, abs(t) > t_critical(math.floor(df)))


def t_critical_one_sided(df: int) -> float:
    """5% one-sided critical t. Between table rows, the lower df is used (stricter)."""
    if df < 1:
        raise ValueError(f"degrees of freedom must be >= 1, got {df}")
    return T_CRIT_ONE_SIDED_05[max(k for k in T_CRIT_ONE_SIDED_05 if k <= df)]


@dataclass(frozen=True)
class EquivalenceResult:
    """Two one-sided tests (TOST): is the mean difference inside (-margin, +margin)?"""

    n: int
    mean_diff: float
    low: float  # 90% confidence interval of the mean difference
    high: float
    margin: float
    equivalent: bool  # the whole 90% interval lies inside (-margin, +margin)


def equivalence(
    treatment: Sequence[float], control: Sequence[float], margin: float
) -> EquivalenceResult:
    """Paired equivalence test at 5% (TOST), matched by position.

    "Equivalent" means both one-sided tests reject a difference of `margin` or more,
    which is the same as the 90% confidence interval of the mean paired difference
    lying entirely inside (-margin, +margin). A non-significant paired test is *not*
    evidence of no difference; this is.

    Raises:
        ValueError: if the sequences differ in length, or margin <= 0.
    """
    if len(treatment) != len(control):
        raise ValueError(f"need matched pairs, got {len(treatment)} and {len(control)}")
    if margin <= 0:
        raise ValueError(f"margin must be > 0, got {margin}")
    diffs = [
        t - c
        for t, c in zip(treatment, control, strict=True)
        if not (math.isnan(t) or math.isnan(c))
    ]
    n = len(diffs)
    if n < 2:
        return EquivalenceResult(n, math.nan, math.nan, math.nan, margin, False)
    mean = statistics.fmean(diffs)
    half = t_critical_one_sided(n - 1) * statistics.stdev(diffs) / math.sqrt(n)
    low, high = mean - half, mean + half
    return EquivalenceResult(n, mean, low, high, margin, -margin < low and high < margin)
