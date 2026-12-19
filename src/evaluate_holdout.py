"""Step 4: the holdout. Run once, against artefacts frozen in step 3.

The model is LOADED from data/frozen_model.json. It is never refitted here.
"""
import json
from pathlib import Path

from evaluate import build_examples, score_at_budget
from model import predict_proba
from dataset import load
from split import TRAIN_END, holdout_only, training_only
from stats import fmt, intervals_overlap
from taxonomy import cluster_onsets

BUDGETS = (250, 1000, 3000)
HORIZON = 3
FROZEN = Path(__file__).resolve().parent.parent / "data" / "frozen_model.json"


def scorers(model):
    return {
        "B0 recurrence":  lambda r: -(r["features"].get("days_since_onset") or 9999),
        "B1 util level":  lambda r: (r["features"].get("util") or -9),
        "B2 rel. excess": lambda r: (r["features"].get("excess_over_normal") or -9),
        "C1 challenger":  lambda r: predict_proba(model, r),
    }


def main():
    frozen = json.loads(FROZEN.read_text())
    model = frozen["model"]
    print(f"frozen model sha256 {frozen['sha256']} fitted {frozen['fitted_at']}")
    print(f"  w = {[round(x, 4) for x in model['w']]}\n")

    feats, tagged, meta = load()
    ho = holdout_only(feats)
    ho_tagged = holdout_only(tagged)
    clusters = cluster_onsets(ho_tagged)
    kind = {(t["pool_id"], t["date"]): t["kind"] for t in ho_tagged}

    ex = build_examples(ho, horizon=HORIZON)
    onsets = [r for r in ho if r["material_onset"]]
    tr_days = len(build_examples(training_only(feats), horizon=HORIZON))
    print(f"HOLDOUT (> {TRAIN_END}): {len(ex):,} scoreable days "
          f"(training had {tr_days:,}), {len(onsets)} onsets, {len(clusters)} clusters")
    print(f"  grind {sum(1 for v in kind.values() if v=='grind')} | "
          f"shock {sum(1 for v in kind.values() if v=='shock')}\n")

    results = {}
    for budget in BUDGETS:
        print(f"  --- budget {budget:,} flag-days "
              f"({budget/len(ex):.1%} of scoreable days) ---")
        for name, sc in scorers(model).items():
            ev = score_at_budget(ho, ex, sc, budget, HORIZON, clusters=clusters)
            g = score_at_budget([r for r in onsets
                                 if kind.get((r["pool_id"], r["date"])) == "grind"],
                                ex, sc, budget, HORIZON)
            s = score_at_budget([r for r in onsets
                                 if kind.get((r["pool_id"], r["date"])) == "shock"],
                                ex, sc, budget, HORIZON)
            results[(budget, name)] = ev
            lead = (f"lead {ev['lead_median']}d med, {ev['lead_max']}d max "
                    f"{ev['lead_counts']}" if ev["lead_median"] else "lead n/a")
            print(f"    {name:16s} events {ev['caught']:>2}/{ev['caught']+ev['missed']:<2}"
                  f" recall {fmt(ev['recall'])}  clusters {ev['clusters_caught']}/{ev['clusters']}"
                  f" {fmt(ev['cluster_recall'])}")
            print(f"    {'':16s}   grind {g['caught']}/{g['caught']+g['missed']}"
                  f"  shock {s['caught']}/{s['caught']+s['missed']}  | {lead}")
        print()

    # ---- the pre-registered verdict -----------------------------------------
    b1 = results[(1000, "B1 util level")]["recall"]
    c1 = results[(1000, "C1 challenger")]["recall"]
    overlap = intervals_overlap(b1, c1)
    higher = c1[0] > b1[0]
    verdict = "C1 BEATS B1" if (higher and not overlap) else "TIE"
    print("=" * 72)
    print("PRE-REGISTERED DECISION RULE (docs/PREREGISTRATION.md)")
    print("  'C1 counts as beating B1 only if its event recall at budget 1,000")
    print("   is higher AND the Wilson intervals do not overlap.'")
    print(f"    B1 recall {fmt(b1)}")
    print(f"    C1 recall {fmt(c1)}")
    print(f"    higher: {higher} | intervals overlap: {overlap}")
    print(f"  VERDICT: {verdict}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
