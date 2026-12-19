"""The bar a model has to clear.

B0 is deliberately written so it cannot cheat. Because evaluation examples
exclude days already inside an episode, B0 cannot answer "it was at 100%
yesterday"; it can only say "this pool has had stress recently", which is a
real, non-trivial claim about recurrence.
"""
RECURRENCE_DAYS = 30
FIXED_UTIL = 0.90
RELATIVE_EXCESS = 0.10


def b0_recurrence(row):
    d = row["features"].get("days_since_onset")
    return d is not None and d <= RECURRENCE_DAYS


def b1_fixed_threshold(row):
    u = row["features"].get("util")
    return u is not None and u >= FIXED_UTIL


def b2_pool_relative(row):
    e = row["features"].get("excess_over_normal")
    return e is not None and e >= RELATIVE_EXCESS


BASELINES = {
    "B0 recurrence (<=30d)": b0_recurrence,
    "B1 fixed util >= 0.90": b1_fixed_threshold,
    "B2 relative +10pp": b2_pool_relative,
}
