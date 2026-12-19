"""Classify each stress onset as a grind or a shock.

The split uses only what was observable on the onset day:
  grind  -- utilization was already high, or had been climbing, beforehand
  shock  -- it jumped to the stress level from a normal one

Reported separately because they are different problems. A grind is something a
monitor can genuinely warn about. A shock is a bet on an exogenous event, and
pretending otherwise is how backtests flatter themselves.

Nearby incidents are recorded as an ANNOTATION, not as part of the test. The
original plan folded "a dated incident landed" into the shock definition, but
measuring it killed it: an incident >= $10M falls within 2 days of 17.7% of ALL
training days, and because almost every large hack lists Ethereum among its
chains, chain-matching does not separate a Curve exploit (plausible cause of
lending stress) from a centralised-exchange breach (no causal path at all).
A test that fires on one day in six is not evidence, so it does not get a vote.
"""
from datetime import datetime, timedelta

ALREADY_HIGH = 0.90      # utilization the day before
RAMP_3D = 0.05           # rise over the three days before onset
CLUSTER_DAYS = 3         # onsets within this many days are one event


def tag_onsets(labelled, incidents, meta, incident_near):
    by_pool = {}
    for r in labelled:
        by_pool.setdefault(r["pool_id"], []).append(r)
    for rows in by_pool.values():
        rows.sort(key=lambda r: r["date"])

    tagged = []
    for pool_id, rows in by_pool.items():
        idx = {r["date"]: i for i, r in enumerate(rows)}
        for r in rows:
            if not r["material_onset"]:
                continue
            i = idx[r["date"]]
            prev_util = rows[i - 1]["utilization"] if i >= 1 else None
            ramp_3d = (
                rows[i - 1]["utilization"] - rows[i - 4]["utilization"]
                if i >= 4 else None
            )
            cold_jump = not (
                (prev_util is not None and prev_util >= ALREADY_HIGH)
                or (ramp_3d is not None and ramp_3d >= RAMP_3D)
            )
            chain = meta[pool_id]["chain"] if pool_id in meta else None
            inc = incident_near(incidents, r["date"], chain=chain)
            tagged.append({
                **r,
                "prev_util": prev_util,
                "ramp_3d": ramp_3d,
                "cold_jump": cold_jump,
                "incident": inc,
                # Dynamics only. See module docstring for why `inc` does not vote.
                "kind": "shock" if cold_jump else "grind",
            })
    tagged.sort(key=lambda r: r["date"])
    return tagged


def cluster_onsets(tagged, window_days=CLUSTER_DAYS):
    """Group onsets that happen within `window_days` of each other, across all
    pools, into one event. April 2026 then counts once rather than twelve times.
    """
    if not tagged:
        return []
    clusters = []
    current = [tagged[0]]
    for prev, this in zip(tagged, tagged[1:]):
        gap = (datetime.strptime(this["date"], "%Y-%m-%d")
               - datetime.strptime(prev["date"], "%Y-%m-%d")).days
        if gap <= window_days:
            current.append(this)
        else:
            clusters.append(current)
            current = [this]
    clusters.append(current)
    return clusters
