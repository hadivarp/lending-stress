"""Day 3: fit the challenger on training data and compare at matched budgets."""
from db import connect
from evaluate import build_examples, score_at_budget, score_events
from features import build_features
from incidents import incident_near, load_incidents
from labels import build_labels
from model import FEATURES, describe, fit, predict_proba
from split import TRAIN_END, assert_sealed, training_only
from stats import fmt, intervals_overlap
from taxonomy import cluster_onsets, tag_onsets

BUDGETS = (250, 1000, 3000)


def load():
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


def main():
    feats, tagged, meta = load()
    tr = training_only(feats)
    tr_tagged = training_only(tagged)
    assert_sealed(tr); assert_sealed(tr_tagged)
    clusters = cluster_onsets(tr_tagged)
    kind = {(t["pool_id"], t["date"]): t["kind"] for t in tr_tagged}

    horizon = 3
    ex = build_examples(tr, horizon=horizon)
    model = fit(ex)
    print(f"challenger fitted on training only (<= {TRAIN_END})")
    print(f"  features: {', '.join(FEATURES)}")
    print(f"  coefficients (standardised): {describe(model)}\n")

    scorers = {
        "B0 recurrence":   lambda r: -(r["features"].get("days_since_onset") or 9999),
        "B1 util level":   lambda r: (r["features"].get("util") or -9),
        "B2 rel. excess":  lambda r: (r["features"].get("excess_over_normal") or -9),
        "C1 challenger":   lambda r: predict_proba(model, r),
    }

    print(f"MATCHED FLAG BUDGETS, horizon T+{horizon}, training only")
    print(f"  {len(ex):,} scoreable days | "
          f"{sum(1 for r in tr if r['material_onset'])} onsets | {len(clusters)} clusters\n")
    results = {}
    for budget in BUDGETS:
        print(f"  --- budget {budget:,} flag-days ---")
        for name, sc in scorers.items():
            ev = score_at_budget(tr, ex, sc, budget, horizon, clusters=clusters)
            g = score_at_budget([r for r in tr if r["material_onset"]
                                 and kind.get((r["pool_id"], r["date"])) == "grind"],
                                ex, sc, budget, horizon)
            s = score_at_budget([r for r in tr if r["material_onset"]
                                 and kind.get((r["pool_id"], r["date"])) == "shock"],
                                ex, sc, budget, horizon)
            results[(budget, name)] = ev
            print(f"    {name:16s} events {ev['caught']:>2}/{ev['caught']+ev['missed']:<2}"
                  f" recall {fmt(ev['recall'])}  clusters {ev['clusters_caught']}/{ev['clusters']}"
                  f"  | grind {g['caught']}/{g['caught']+g['missed']}"
                  f"  shock {s['caught']}/{s['caught']+s['missed']}")
        base = results[(budget, "B1 util level")]["recall"]
        chal = results[(budget, "C1 challenger")]["recall"]
        verdict = ("indistinguishable from B1 at this sample size"
                   if intervals_overlap(base, chal)
                   else ("BEATS B1" if chal[0] > base[0] else "LOSES to B1"))
        print(f"    -> challenger {verdict}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
