"""Step 1 sanity report: what the frozen label definition produces."""
from collections import Counter

from db import connect
from labels import LABEL_SPEC, LABEL_VERSION, build_labels
from stats import fmt, wilson

TRAIN_END = "2025-12-31"   # holdout is everything after this; untouched until day 4


def main():
    con = connect()
    rows = con.execute(
        "SELECT pool_id, date, utilization, total_supply_usd FROM pool_days"
    ).fetchall()
    meta = {r["pool_id"]: r for r in con.execute(
        "SELECT pool_id, project, chain, symbol FROM pools").fetchall()}

    labelled = build_labels([tuple(r) for r in rows])

    total = len(labelled)
    scoreable = [r for r in labelled if r["scoreable"]]
    onsets = [r for r in labelled if r["onset"]]
    scoreable_onsets = [r for r in labelled if r["material_onset"]]

    print(f"label version {LABEL_VERSION}")
    print(f"spec: {LABEL_SPEC}\n")
    print(f"pool-days ingested      {total:>8,}")
    print(f"pool-days scoreable     {len(scoreable):>8,}   "
          f"({len(scoreable)/total:.1%} - rest fail history/size, or are mid-episode)")
    print(f"onsets (all)            {len(onsets):>8,}")
    print(f"onsets (material)      {len(scoreable_onsets):>8,}")

    tr = [r for r in scoreable_onsets if r["date"] <= TRAIN_END]
    ho = [r for r in scoreable_onsets if r["date"] > TRAIN_END]
    print(f"\n  train (<= {TRAIN_END})   {len(tr):>4}")
    print(f"  holdout (>  {TRAIN_END})  {len(ho):>4}   [NOT evaluated until day 4]")

    tr_days = [r for r in scoreable if r["date"] <= TRAIN_END]
    br = wilson(len(tr), len(tr_days))
    print(f"\ntrain base rate: {len(tr)}/{len(tr_days):,} scoreable days = {fmt(br)}")

    print(f"\nonsets by year: {dict(sorted(Counter(r['date'][:4] for r in scoreable_onsets).items()))}")

    print("\n--- why pool-days are not scoreable ---")
    reasons = Counter()
    for r in labelled:
        if r["scoreable"]:
            continue
        if r["own_normal"] is None:
            pass
        if r["in_episode_entering"]:
            reasons["already inside an episode"] += 1
        elif (r["total_supply_usd"] or 0) < LABEL_SPEC["point_in_time_min_supply_usd"]:
            reasons["pool under $50M that day"] += 1
        else:
            reasons["under 90 days of prior history"] += 1
    for k, v in reasons.most_common():
        print(f"  {k:32s} {v:>8,}")

    print("\n--- train-period onsets (the 'what we learn from' set) ---")
    for r in sorted(tr, key=lambda x: x["date"]):
        m = meta[r["pool_id"]]
        print(f"  {r['date']}  {m['project']:15s} {m['symbol']:10s} {m['chain']:10s}"
              f"  util {r['utilization']:.3f}  own-normal {r['own_normal']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
