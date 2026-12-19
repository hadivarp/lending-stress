"""Assemble the labelled, feature-bearing panel every other step works from."""
from db import connect
from features import build_features
from incidents import incident_near, load_incidents
from labels import build_labels
from taxonomy import tag_onsets


def load():
    """Returns (rows_with_features, tagged_onsets, pool_metadata)."""
    con = connect()
    rows = [tuple(r) for r in con.execute(
        "SELECT pool_id, date, utilization, total_supply_usd FROM pool_days")]
    rate = {(r["pool_id"], r["date"]): r["apy_base_borrow"] for r in con.execute(
        "SELECT pool_id, date, apy_base_borrow FROM pool_days")}
    meta = {r["pool_id"]: dict(r) for r in con.execute(
        "SELECT pool_id, project, chain, symbol FROM pools")}

    labelled = build_labels(rows)
    for r in labelled:
        r["apy_base_borrow"] = rate.get((r["pool_id"], r["date"]))

    feats = build_features(labelled, meta=meta)
    tagged = tag_onsets(labelled, load_incidents(con), meta, incident_near)
    return feats, tagged, meta
