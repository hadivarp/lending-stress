"""Point-in-time features.

Every feature for day t uses observations up to and including day t, and never
beyond. `leaky=True` deliberately breaks that rule and is used only to show, by
comparison, that the honest pipeline scores lower.
"""
import statistics

NORMAL_LOOKBACK = 90


def _safe_delta(series, i, lag):
    if i - lag < 0:
        return None
    a, b = series[i], series[i - lag]
    if a is None or b is None:
        return None
    return a - b


def _pct_change(series, i, lag):
    if i - lag < 0:
        return None
    a, b = series[i], series[i - lag]
    if a is None or b is None or not b:
        return None
    return (a - b) / b


def _contagion_index(labelled, meta):
    """date -> {(project, chain): [pool_id, ...]} for pools that onset that day.

    Known at the end of day T for day T, so using T and T-1 is point-in-time
    safe. The pool being scored is always excluded from its own count.
    """
    idx = {}
    for r in labelled:
        if not r["material_onset"]:
            continue
        m = meta.get(r["pool_id"])
        if not m:
            continue
        key = (m["project"], m["chain"])
        idx.setdefault(r["date"], {}).setdefault(key, []).append(r["pool_id"])
    return idx


def _peers_in_stress(contagion, rows, i, peer_key, pool_id):
    """Other pools on the SAME protocol and chain that entered stress today or
    yesterday. In April 2026 Aave WETH broke first and USDC/USDT followed a day
    later, so a pool's siblings are a plausible early signal for shocks.
    """
    if peer_key == (None, None):
        return None
    total = 0
    for back in (0, 1):
        j = i - back
        if j < 0:
            continue
        peers = contagion.get(rows[j]["date"], {}).get(peer_key, [])
        total += sum(1 for q in peers if q != pool_id)
    return total


def build_features(labelled, meta=None, leaky=False):
    """labelled: output of labels.build_labels, any order.

    Returns the same rows with a `features` dict attached.
    """
    by_pool = {}
    for r in labelled:
        by_pool.setdefault(r["pool_id"], []).append(r)

    meta = meta or {}
    contagion = _contagion_index(labelled, meta)

    out = []
    for pool_id, rows in by_pool.items():
        m = meta.get(pool_id) or {}
        peer_key = (m.get("project"), m.get("chain"))
        rows.sort(key=lambda r: r["date"])
        utils = [r["utilization"] for r in rows]
        supply = [r["total_supply_usd"] for r in rows]
        rate = [r["apy_base_borrow"] for r in rows]
        last_onset_idx = None

        for i, r in enumerate(rows):
            if leaky:
                # WRONG ON PURPOSE: centres the pool's "normal" on a window that
                # includes the future, and peeks at tomorrow's utilization.
                window = utils[max(0, i - NORMAL_LOOKBACK // 2): i + NORMAL_LOOKBACK // 2]
                normal = statistics.median([u for u in window if u is not None] or [0])
                peek = utils[i + 1] if i + 1 < len(utils) else None
            else:
                window = [u for u in utils[max(0, i - NORMAL_LOOKBACK):i] if u is not None]
                normal = statistics.median(window) if window else None
                peek = None

            trailing30 = [u for u in utils[max(0, i - 30):i] if u is not None]
            feats = {
                "util": utils[i],
                "excess_over_normal": (utils[i] - normal) if (utils[i] is not None and normal is not None) else None,
                "d_util_1d": _safe_delta(utils, i, 1),
                "d_util_3d": _safe_delta(utils, i, 3),
                "d_util_7d": _safe_delta(utils, i, 7),
                "supply_chg_3d": _pct_change(supply, i, 3),
                "supply_chg_7d": _pct_change(supply, i, 7),
                "borrow_rate": rate[i],
                "d_rate_3d": _safe_delta(rate, i, 3),
                "util_vol_30d": statistics.pstdev(trailing30) if len(trailing30) >= 10 else None,
                "days_since_onset": (i - last_onset_idx) if last_onset_idx is not None else None,
                "contagion_2d": _peers_in_stress(contagion, rows, i, peer_key, pool_id),
            }
            if leaky:
                feats["tomorrow_util"] = peek

            out.append({**r, "features": feats})
            if r["onset"]:
                last_onset_idx = i

    out.sort(key=lambda r: (r["pool_id"], r["date"]))
    return out
