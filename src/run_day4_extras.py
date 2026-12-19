"""Day 4 addenda: the exploratory contagion note and the label-robustness table.

Both were declared in docs/PREREGISTRATION.md before the holdout was opened.
"""
import json
from pathlib import Path

from db import connect
from evaluate import build_examples, score_at_budget, score_events
from features import build_features
from incidents import incident_near, load_incidents
from labels import LABEL_SPEC, build_labels
from model import predict_proba
from run_day3 import load
from split import holdout_only
from stats import fmt, intervals_overlap
from taxonomy import cluster_onsets, tag_onsets

FROZEN = Path(__file__).resolve().parent.parent / "data" / "frozen_model.json"


def contagion_note():
    feats, tagged, meta = load()
    ho = holdout_only(feats)
    ho_tagged = holdout_only(tagged)
    kind = {(t["pool_id"], t["date"]): t["kind"] for t in ho_tagged}
    onsets = [r for r in ho if r["material_onset"]]
    ex = build_examples(ho, horizon=3)

    print("EXPLORATORY ONLY -- NOT VALIDATION")
    print("  The contagion hypothesis was formed from April 2026, which is in")
    print("  this holdout. A good result here is circular and proves nothing.\n")
    pred = lambda r: (r["features"].get("contagion_2d") or 0) > 0
    ev = score_events(ho, ex, pred, 3)
    print(f"  contagion>0 standalone, T+3: flags {ev['flags']}  "
          f"events {ev['caught']}/{ev['caught']+ev['missed']} recall {fmt(ev['recall'])}")
    for k in ("grind", "shock"):
        sub = [r for r in onsets if kind.get((r["pool_id"], r["date"])) == k]
        e = score_events(sub, ex, pred, 3)
        print(f"    {k}: {e['caught']}/{e['caught']+e['missed']}")
    apr = [r for r in onsets if r["date"][:7] == "2026-04"]
    e = score_events(apr, ex, pred, 3)
    print(f"    April 2026 alone: {e['caught']}/{e['caught']+e['missed']}"
          "   <- the event the idea came from")


def robustness():
    """Repeat the headline under the flat 98% label."""
    con = connect()
    rows = [tuple(r) for r in con.execute(
        "SELECT pool_id, date, utilization, total_supply_usd FROM pool_days")]
    rate = {(r["pool_id"], r["date"]): r["apy_base_borrow"] for r in con.execute(
        "SELECT pool_id, date, apy_base_borrow FROM pool_days")}
    meta = {r["pool_id"]: dict(r) for r in con.execute(
        "SELECT pool_id, project, chain, symbol FROM pools")}
    model = json.loads(FROZEN.read_text())["model"]

    variants = {
        "pool-relative (headline)": dict(LABEL_SPEC),
        "flat 98% (robustness)": {**LABEL_SPEC,
                                  "min_excess_over_own_normal": 0.0,
                                  "structurally_tight_median": 2.0},
    }
    original = dict(LABEL_SPEC)
    for name, spec in variants.items():
        LABEL_SPEC.clear(); LABEL_SPEC.update(spec)
        lab = build_labels(rows)
        for r in lab:
            r["apy_base_borrow"] = rate.get((r["pool_id"], r["date"]))
        feats = build_features(lab, meta=meta)
        ho = holdout_only(feats)
        tagged = holdout_only(tag_onsets(lab, load_incidents(con), meta, incident_near))
        clusters = cluster_onsets(tagged)
        ex = build_examples(ho, horizon=3)
        b1 = score_at_budget(ho, ex, lambda r: (r["features"].get("util") or -9),
                             1000, 3, clusters=clusters)
        c1 = score_at_budget(ho, ex, lambda r: predict_proba(model, r),
                             1000, 3, clusters=clusters)
        print(f"\n  {name}: {len([r for r in ho if r['material_onset']])} holdout onsets")
        print(f"    B1 {b1['caught']}/{b1['caught']+b1['missed']} recall {fmt(b1['recall'])}")
        print(f"    C1 {c1['caught']}/{c1['caught']+c1['missed']} recall {fmt(c1['recall'])}")
        print(f"    verdict: {'TIE' if intervals_overlap(b1['recall'], c1['recall']) else 'DIFFERENT'}")
    LABEL_SPEC.clear(); LABEL_SPEC.update(original)


if __name__ == "__main__":
    contagion_note()
    print("\n" + "=" * 72)
    print("ROBUSTNESS: does the labelling choice drive the conclusion?")
    robustness()
