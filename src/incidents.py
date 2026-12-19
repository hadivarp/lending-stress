"""Dated incident records, used to tell shock-driven episodes from slow ones.

Source: https://api.llama.fi/hacks (free, keyless). Only the incident's date,
size and chains are used -- never anything about its aftermath -- so the tag is
information a person could have had on the day.
"""
from datetime import datetime, timedelta, timezone

from sources import fetch_json

HACKS_URL = "https://api.llama.fi/hacks"
MIN_INCIDENT_USD = 10_000_000
# A cross-chain incident must be this large to count, because any dated-incident
# test is only as good as how often it fires by chance. Measured on training
# days: an "any incident >= $10M within 2 days" test fires on 17.7% of ALL days,
# so it is close to meaningless. Requiring the same chain, or $100M+ across
# chains, brings that to roughly 4%.
CROSS_CHAIN_MIN_USD = 100_000_000
# An incident is linked to an onset if it is dated within this many days BEFORE
# the onset, or on the onset day itself. Never after: that would be hindsight.
LOOKBACK_DAYS = 2


def _to_date(value):
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, timezone.utc).strftime("%Y-%m-%d")
    return str(value)[:10]


def load_incidents(con, min_usd=MIN_INCIDENT_USD):
    _, payload = fetch_json(HACKS_URL, con, cache_key="hacks")
    out = []
    for r in payload:
        amount = r.get("amount") or 0
        if amount < min_usd:
            continue
        out.append({
            "date": _to_date(r.get("date")),
            "name": r.get("name"),
            "amount_usd": amount,
            "chains": r.get("chain") or [],
        })
    out.sort(key=lambda r: r["date"])
    return out


def incident_near(incidents, date, chain=None, lookback=LOOKBACK_DAYS):
    """Largest qualifying incident dated in [date - lookback, date], or None.

    If `chain` is given, same-chain incidents are preferred but a cross-chain
    incident still counts: contagion crosses chains, as April 2026 showed.
    """
    day = datetime.strptime(date, "%Y-%m-%d")
    window = {(day - timedelta(days=d)).strftime("%Y-%m-%d") for d in range(lookback + 1)}
    hits = [i for i in incidents if i["date"] in window]
    if not hits:
        return None
    if chain:
        same = [i for i in hits if any(c.lower() == chain.lower() for c in i["chains"])]
        if same:
            return max(same, key=lambda i: i["amount_usd"])
        # Different chain: only a very large incident is plausibly the cause.
        big = [i for i in hits if i["amount_usd"] >= CROSS_CHAIN_MIN_USD]
        return max(big, key=lambda i: i["amount_usd"]) if big else None
    return max(hits, key=lambda i: i["amount_usd"])
