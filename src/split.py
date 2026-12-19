"""The train/holdout boundary, in one place.

The holdout is sealed until the method is frozen. `training_only` is used by
every day-2 and day-3 script; `assert_sealed` makes an accidental peek loud
rather than silent.
"""
TRAIN_END = "2025-12-31"


def training_only(rows, key="date"):
    return [r for r in rows if r[key] <= TRAIN_END]


def holdout_only(rows, key="date"):
    return [r for r in rows if r[key] > TRAIN_END]


def assert_sealed(rows, key="date"):
    latest = max((r[key] for r in rows), default="")
    if latest > TRAIN_END:
        raise AssertionError(
            f"holdout leak: data dated {latest} reached a training-only step")
    return True
