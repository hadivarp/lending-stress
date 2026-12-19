"""Evaluation harness.

An example is one scoreable pool-day t. It is positive when a material onset
happens in t+1 .. t+horizon. Days already inside an episode are not examples,
so "it was stressed yesterday" cannot trivially predict "it is stressed today".
"""
from datetime import datetime, timedelta

from stats import wilson

HORIZONS = (1, 3, 7)


def build_examples(rows, horizon):
    """rows: feature-bearing rows from features.build_features."""
    by_pool = {}
    for r in rows:
        by_pool.setdefault(r["pool_id"], []).append(r)
    examples = []
    for pool_id, series in by_pool.items():
        series.sort(key=lambda r: r["date"])
        onset_dates = {r["date"] for r in series if r["material_onset"]}
        for r in series:
            if not r["scoreable"]:
                continue
            day = datetime.strptime(r["date"], "%Y-%m-%d")
            future = {(day + timedelta(days=k)).strftime("%Y-%m-%d")
                      for k in range(1, horizon + 1)}
            examples.append({**r, "y": int(bool(future & onset_dates))})
    examples.sort(key=lambda r: (r["date"], r["pool_id"]))
    return examples


def score(examples, predict):
    """predict: row -> bool. Returns counts and Wilson-bounded rates."""
    tp = fp = fn = tn = 0
    caught, missed = [], []
    for ex in examples:
        yhat = bool(predict(ex))
        if ex["y"] and yhat:
            tp += 1; caught.append(ex)
        elif ex["y"] and not yhat:
            fn += 1; missed.append(ex)
        elif not ex["y"] and yhat:
            fp += 1
        else:
            tn += 1
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "n": len(examples),
        "positives": tp + fn,
        "flags": tp + fp,
        "precision": wilson(tp, tp + fp),
        "recall": wilson(tp, tp + fn),
        "caught": caught, "missed": missed,
    }


def row_fmt(name, s):
    from stats import fmt
    return (f"  {name:28s} flags {s['flags']:>6,}  "
            f"precision {fmt(s['precision'])}  recall {fmt(s['recall'])}")


def score_events(rows, examples, predict, horizon, clusters=None):
    """Event-level recall: was an onset flagged on ANY scoreable day in the
    `horizon` days before it?

    Day-level recall counts one onset many times (an onset generates up to
    `horizon` positive pool-days), which flatters long horizons. Operationally
    the question is per event, so that is what we report.
    """
    from datetime import datetime, timedelta

    flagged = {(e["pool_id"], e["date"]) for e in examples if predict(e)}
    scoreable = {(e["pool_id"], e["date"]) for e in examples}

    onsets = [r for r in rows if r["material_onset"]]
    caught, missed, unreachable = [], [], []
    for o in onsets:
        day = datetime.strptime(o["date"], "%Y-%m-%d")
        window = [(day - timedelta(days=k)).strftime("%Y-%m-%d")
                  for k in range(1, horizon + 1)]
        keys = [(o["pool_id"], d) for d in window]
        # window[k-1] is the day k days BEFORE the onset. The onset day itself
        # is never in the window: a flag raised on the day the pool hits 100%
        # is not a warning, so it cannot count as one.
        lead = max((k for k in range(1, horizon + 1)
                    if (o["pool_id"], window[k - 1]) in flagged), default=None)
        o = {**o, "lead_days": lead}
        if not any(k in scoreable for k in keys):
            # No usable observation in the run-up: data gap, or the pool was
            # mid-episode. Not a fair miss, so reported separately.
            unreachable.append(o)
        elif any(k in flagged for k in keys):
            caught.append(o)
        else:
            missed.append(o)

    leads = [c["lead_days"] for c in caught if c.get("lead_days")]
    leads.sort()
    res = {
        "lead_days": leads,
        "lead_median": leads[len(leads) // 2] if leads else None,
        "lead_max": max(leads) if leads else None,
        "lead_counts": {k: leads.count(k) for k in sorted(set(leads))},
        "events": len(onsets),
        "caught": len(caught),
        "missed": len(missed),
        "unreachable": len(unreachable),
        "recall": wilson(len(caught), len(caught) + len(missed)),
        "caught_rows": caught, "missed_rows": missed,
        "unreachable_rows": unreachable,
        "flags": len(flagged),
        "flags_per_catch": (len(flagged) / len(caught)) if caught else None,
    }
    if clusters:
        cl_caught = cl_total = 0
        caught_keys = {(c["pool_id"], c["date"]) for c in caught}
        for cl in clusters:
            keys = {(o["pool_id"], o["date"]) for o in cl}
            if not keys:
                continue
            cl_total += 1
            if keys & caught_keys:
                cl_caught += 1
        res["clusters"] = cl_total
        res["clusters_caught"] = cl_caught
        res["cluster_recall"] = wilson(cl_caught, cl_total)
    return res


def by_kind(rows, examples, predict, horizon, tagged):
    """Event recall split into grind and shock."""
    kind = {(t["pool_id"], t["date"]): t["kind"] for t in tagged}
    out = {}
    for k in ("grind", "shock"):
        subset = [r for r in rows
                  if r["material_onset"] and kind.get((r["pool_id"], r["date"])) == k]
        out[k] = score_events(subset, examples, predict, horizon)
    return out


def score_at_budget(rows, examples, scorer, budget, horizon, clusters=None):
    """Compare methods at the SAME number of flags.

    Comparing a rule that flags 2,963 pool-days against one that flags 293 is
    not a comparison. Each method ranks every scoreable day by its own score;
    the top `budget` days become its flags.
    """
    ranked = sorted(examples, key=lambda r: scorer(r), reverse=True)
    chosen = {(r["pool_id"], r["date"]) for r in ranked[:budget]}
    return score_events(rows, examples, lambda r: (r["pool_id"], r["date"]) in chosen,
                        horizon, clusters=clusters)
