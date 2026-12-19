"""Frozen definition of a lending-pool stress episode.

Plain-language version
----------------------
"Utilization" is the share of deposited money that is currently lent out. At
100%, a lender who wants their deposit back cannot withdraw it. That is the
event worth predicting.

A flat "98% = stress" rule mislabels pools that sit near the cap by design, so
an episode must be high *for that pool*: at least 10 percentage points above
the pool's own recent normal. The "recent normal" is the median of the previous
90 days only -- never the current day, never a future day.

Changing anything in LABEL_SPEC changes LABEL_VERSION, which is recorded with
every result table so no figure can be silently re-based.
"""
import hashlib
import json
import statistics
from collections import defaultdict

LABEL_SPEC = {
    # A day is "in stress" when utilization is at least this high ...
    "stress_utilization": 0.98,
    # ... AND at least this far above the pool's own trailing median.
    "min_excess_over_own_normal": 0.10,
    # Window used to define the pool's own normal (trailing, exclusive of today).
    "normal_lookback_days": 90,
    # A pool needs this much prior history before any of its days are usable.
    "min_prior_days": 90,
    # Pools whose own normal is already this tight are structurally tight and
    # are excluded rather than labelled.
    "structurally_tight_median": 0.95,
    # A pool-day is only scoreable if the pool was actually large on that day.
    # Applied point-in-time, so the universe carries no lookahead on size.
    "point_in_time_min_supply_usd": 50_000_000,
}

LABEL_VERSION = hashlib.sha256(
    json.dumps(LABEL_SPEC, sort_keys=True).encode()
).hexdigest()[:12]


def _trailing_median(values):
    return statistics.median(values) if values else None


def build_labels(rows):
    """rows: iterable of (pool_id, date, utilization, total_supply_usd), any order.

    Returns a list of per-pool-day dicts with:
      in_episode  -- the pool is inside a stress episode on this day
      onset       -- this day is the first day of an episode
      scoreable   -- this day may be used as an evaluation example

    `scoreable` deliberately excludes days where the pool is ALREADY in an
    episode. Without that mask, "it was at 100% yesterday" trivially predicts
    "it is at 100% today" and every method's scores are inflated.
    """
    by_pool = defaultdict(list)
    for pool_id, date, util, supply in rows:
        if util is None:
            continue
        by_pool[pool_id].append((date, util, supply))

    spec = LABEL_SPEC
    out = []
    for pool_id, series in by_pool.items():
        series.sort(key=lambda r: r[0])
        utils = [u for _, u, _ in series]
        # State carried INTO the current day, derived only from earlier days.
        in_episode_entering = False

        for i, (date, util, supply) in enumerate(series):
            prior = utils[max(0, i - spec["normal_lookback_days"]):i]
            own_normal = _trailing_median(prior)

            has_history = len(prior) >= spec["min_prior_days"]
            big_enough = (supply or 0) >= spec["point_in_time_min_supply_usd"]
            structurally_tight = (
                own_normal is not None and own_normal >= spec["structurally_tight_median"]
            )

            qualifies = (
                has_history
                and not structurally_tight
                and util >= spec["stress_utilization"]
                and (util - own_normal) >= spec["min_excess_over_own_normal"]
            )
            onset = qualifies and not in_episode_entering

            out.append({
                "pool_id": pool_id,
                "date": date,
                "utilization": util,
                "own_normal": own_normal,
                "total_supply_usd": supply,
                "in_episode_entering": in_episode_entering,
                "onset": onset,
                # The event we actually care about: an onset in a pool that was
                # materially large on the day it happened.
                "material_onset": bool(onset and big_enough),
                # Usable as an evaluation example only if the pool was NOT
                # already in an episode when the day began. Without this mask,
                # "it was at 100% yesterday" trivially predicts today.
                "scoreable": bool(
                    has_history and big_enough
                    and not structurally_tight and not in_episode_entering
                ),
            })

            # Advance the state for tomorrow. An episode continues while
            # utilization stays at the stress level, and ends when it drops.
            if in_episode_entering:
                in_episode_entering = util >= spec["stress_utilization"]
            else:
                in_episode_entering = qualifies

    out.sort(key=lambda r: (r["pool_id"], r["date"]))
    return out
