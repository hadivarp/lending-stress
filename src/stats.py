"""Small statistics helpers.

With ~26 positive events in the holdout, a difference of a few points between
two methods is often indistinguishable from noise. Every rate we publish is
therefore reported with a Wilson score interval.
"""
import math


def wilson(successes, trials, z=1.96):
    """Wilson score interval for a binomial proportion.

    Preferred over the normal approximation because it stays inside [0, 1] and
    behaves sensibly for the small denominators and extreme rates we have here.
    Returns (point_estimate, low, high); (0.0, 0.0, 1.0) when trials == 0.
    """
    if trials == 0:
        return 0.0, 0.0, 1.0
    p = successes / trials
    denom = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials))
    return p, max(0.0, centre - half), min(1.0, centre + half)


def intervals_overlap(a, b):
    """True when two Wilson intervals overlap, i.e. the difference between the
    two rates is not resolvable at this sample size."""
    (_, a_lo, a_hi), (_, b_lo, b_hi) = a, b
    return a_lo <= b_hi and b_lo <= a_hi


def fmt(ci, pct=True):
    point, lo, hi = ci
    if pct:
        return f"{point:6.1%} [{lo:5.1%}-{hi:5.1%}]"
    return f"{point:.3f} [{lo:.3f}-{hi:.3f}]"
