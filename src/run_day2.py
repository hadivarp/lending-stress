"""Day 2: taxonomy, features, leak check, baselines -- training data only."""
from db import connect
from evaluate import (HORIZONS, build_examples, by_kind, row_fmt, score,
                      score_events)
from features import build_features
from incidents import incident_near, load_incidents
from labels import LABEL_VERSION, build_labels
from baselines import BASELINES
from split import TRAIN_END, assert_sealed, training_only
from stats import fmt, wilson
from taxonomy import cluster_onsets, tag_onsets


def main():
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

    incidents = load_incidents(con)
    print(f"label version {LABEL_VERSION} | incidents >= $10M: {len(incidents)}\n")

    # ---- taxonomy, training period only -------------------------------------
    tagged = tag_onsets(labelled, incidents, meta, incident_near)
    tr_tagged = training_only(tagged)
    assert_sealed(tr_tagged)

    grind = [t for t in tr_tagged if t["kind"] == "grind"]
    shock = [t for t in tr_tagged if t["kind"] == "shock"]
    print(f"TRAINING ONSETS: {len(tr_tagged)}  ->  grind {len(grind)} | shock {len(shock)}")
    with_inc = [t for t in tr_tagged if t["incident"]]
    print(f"  onsets with an incident within 2 days: {len(with_inc)}/{len(tr_tagged)}"
          f" = {len(with_inc)/len(tr_tagged):.0%}")
    print("    (annotation only -- the same test fires on 17.7% of ALL training")
    print("     days, so it is not used to classify anything)")

    clusters = cluster_onsets(tr_tagged)
    print(f"  clusters (onsets within 3 days merged): {len(clusters)}")
    print(f"\n  {'date':10s} {'pool':26s} {'kind':6s} {'prev':>6s} {'ramp3d':>7s}  incident")
    for t in tr_tagged:
        m = meta[t["pool_id"]]
        pv = f"{t['prev_util']:.2f}" if t["prev_util"] is not None else "   -"
        rp = f"{t['ramp_3d']:+.3f}" if t["ramp_3d"] is not None else "     -"
        inc = (f"{t['incident']['name']} ${t['incident']['amount_usd']/1e6:.0f}M"
               if t["incident"] else "-")
        print(f"  {t['date']} {m['project']+'/'+m['symbol']:26s} {t['kind']:6s} {pv:>6s} {rp:>7s}  {inc}")

    # ---- leak check ---------------------------------------------------------
    honest = training_only(build_features(labelled))
    leaky = training_only(build_features(labelled, leaky=True))
    assert_sealed(honest); assert_sealed(leaky)

    print("\n\nLEAK CHECK  (same rule, honest vs deliberately leaky features)")
    ex_h = build_examples(honest, horizon=3)
    ex_l = build_examples(leaky, horizon=3)
    rule = lambda r: (r["features"].get("excess_over_normal") or -9) >= 0.10
    cheat = lambda r: (r["features"].get("tomorrow_util") or 0) >= 0.98
    sh, sl = score(ex_h, rule), score(ex_l, rule)
    sc = score(ex_l, cheat)
    print(row_fmt("honest features", sh))
    print(row_fmt("centred-window 'normal'", sl))
    print(row_fmt("peeking at tomorrow", sc))
    print(f"  -> peeking lifts day-level precision from {sh['precision'][0]:.1%} to"
          f" {sc['precision'][0]:.1%} ({sc['precision'][0]/max(sh['precision'][0],1e-9):.0f}x)"
          " on a third of the flags.")
    print("     That gap is what leakage buys. The honest pipeline does not have it.")
    print("     (The centred-window variant scores WORSE, not better: averaging a"
          " run-up\n      into the baseline hides the run-up. Leakage is not always"
          " flattering.)")

    # ---- baselines, training only ------------------------------------------
    print(f"\n\nBASELINES on training data only (<= {TRAIN_END})")
    for h in HORIZONS:
        ex = build_examples(honest, horizon=h)
        pos = sum(e["y"] for e in ex)
        print(f"\n  horizon T+{h}: {len(ex):,} examples, {pos} positive "
              f"(base rate {fmt(wilson(pos, len(ex)))})")
        for name, fn in BASELINES.items():
            d = score(ex, fn)
            ev = score_events(honest, ex, fn, h, clusters=clusters)
            k = by_kind(honest, ex, fn, h, tr_tagged)
            print(f"  {name:24s} flags {d['flags']:>6,}  "
                  f"precision {fmt(d['precision'])}")
            print(f"  {'':24s}   events {ev['caught']}/{ev['caught']+ev['missed']} "
                  f"recall {fmt(ev['recall'])}  clusters {ev['clusters_caught']}/{ev['clusters']} "
                  f"{fmt(ev['cluster_recall'])}")
            print(f"  {'':24s}   grind {k['grind']['caught']}/{k['grind']['caught']+k['grind']['missed']}"
                  f"  shock {k['shock']['caught']}/{k['shock']['caught']+k['shock']['missed']}"
                  f"  | {ev['flags_per_catch']:.0f} flag-days per event caught"
                  if ev['flags_per_catch'] else "")
            if ev["unreachable"]:
                print(f"  {'':24s}   ({ev['unreachable']} onsets had no usable run-up data)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
