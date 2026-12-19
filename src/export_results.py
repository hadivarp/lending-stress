"""Emit every published figure to data/results.json.

The page is built from this file, so no number on it is typed by hand. Each
entry carries the source URL that the figure ultimately came from.
"""
import json
from pathlib import Path

from db import connect
from evaluate import build_examples, score_at_budget
from labels import LABEL_SPEC, LABEL_VERSION
from model import predict_proba
from run_day3 import load
from split import TRAIN_END, holdout_only, training_only
from taxonomy import cluster_onsets

OUT = Path(__file__).resolve().parent.parent / "data" / "results.json"
FROZEN = Path(__file__).resolve().parent.parent / "data" / "frozen_model.json"
BUDGETS = (250, 1000, 3000)
HORIZON = 3

SOURCES = {
    "pools": "https://yields.llama.fi/poolsBorrow",
    "history": "https://yields.llama.fi/chartLendBorrow/{pool_id}",
    "aave_api": "https://api.v3.aave.com/graphql",
    "hacks": "https://api.llama.fi/hacks",
    "aave_incident": "https://governance.aave.com/t/rseth-incident-2026-04-18/24481",
    "aave_report": "https://governance.aave.com/t/rseth-incident-report-april-20-2026/24580",
    "aave_deficit": "https://governance.aave.com/t/direct-to-aip-closing-the-weth-deficit-on-aave-v3-ethereum-core/26798",
}


def arm(rows, ex, scorer, budget, clusters, kind, onsets):
    ev = score_at_budget(rows, ex, scorer, budget, HORIZON, clusters=clusters)
    out = {
        "caught": ev["caught"], "missed": ev["missed"],
        "recall": ev["recall"], "cluster_recall": ev["cluster_recall"],
        "clusters_caught": ev["clusters_caught"], "clusters": ev["clusters"],
        "lead_counts": ev["lead_counts"], "lead_median": ev["lead_median"],
    }
    for k in ("grind", "shock"):
        sub = [r for r in onsets if kind.get((r["pool_id"], r["date"])) == k]
        e = score_at_budget(sub, ex, scorer, budget, HORIZON)
        out[k] = [e["caught"], e["caught"] + e["missed"]]
    return out


def main():
    con = connect()
    frozen = json.loads(FROZEN.read_text())
    model = frozen["model"]
    feats, tagged, meta = load()

    scorers = {
        "B0": lambda r: -(r["features"].get("days_since_onset") or 9999),
        "B1": lambda r: (r["features"].get("util") or -9),
        "B2": lambda r: (r["features"].get("excess_over_normal") or -9),
        "C1": lambda r: predict_proba(model, r),
    }

    periods = {}
    for period, rows_, tagged_ in (
        ("train", training_only(feats), training_only(tagged)),
        ("holdout", holdout_only(feats), holdout_only(tagged)),
    ):
        kind = {(t["pool_id"], t["date"]): t["kind"] for t in tagged_}
        onsets = [r for r in rows_ if r["material_onset"]]
        clusters = cluster_onsets(tagged_)
        ex = build_examples(rows_, horizon=HORIZON)
        periods[period] = {
            "scoreable_days": len(ex),
            "onsets": len(onsets),
            "clusters": len(clusters),
            "grind": sum(1 for v in kind.values() if v == "grind"),
            "shock": sum(1 for v in kind.values() if v == "shock"),
            "budgets": {str(b): {n: arm(rows_, ex, s, b, clusters, kind, onsets)
                                 for n, s in scorers.items()} for b in BUDGETS},
        }

    counts = dict(con.execute(
        "SELECT 'pool_days', COUNT(*) FROM pool_days").fetchone()) if False else {}
    counts = {
        "pools": con.execute("SELECT COUNT(*) FROM pools").fetchone()[0],
        "pool_days": con.execute("SELECT COUNT(*) FROM pool_days").fetchone()[0],
        "fetches": con.execute("SELECT COUNT(*) FROM fetch_log").fetchone()[0],
        "date_min": con.execute("SELECT MIN(date) FROM pool_days").fetchone()[0],
        "date_max": con.execute("SELECT MAX(date) FROM pool_days").fetchone()[0],
    }

    # The April 2026 case-study series, straight from the stored panel.
    weth = con.execute("""
        SELECT p.pool_id FROM pools p WHERE p.project='aave-v3'
          AND p.chain='Ethereum' AND p.symbol='WETH' LIMIT 1""").fetchone()[0]
    series = [dict(r) for r in con.execute("""
        SELECT date, total_supply_usd, total_borrow_usd, utilization
        FROM pool_days WHERE pool_id=? AND date BETWEEN '2026-04-10' AND '2026-05-05'
        ORDER BY date""", (weth,))]

    payload = {
        "label_version": LABEL_VERSION,
        "label_spec": LABEL_SPEC,
        "model_sha": frozen["sha256"],
        "model_weights": dict(zip(model["features"], model["w"])),
        "train_end": TRAIN_END,
        "horizon": HORIZON,
        "counts": counts,
        "periods": periods,
        "april_2026": {"pool_id": weth, "series": series,
                       "source": SOURCES["history"].format(pool_id=weth)},
        "sources": SOURCES,
    }
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str))
    print(f"wrote {OUT}")
    h = periods["holdout"]["budgets"]["1000"]
    t = periods["train"]["budgets"]["3000"]
    print(f"  B1 train@3000 {t['B1']['recall'][0]:.1%} | holdout@1000 {h['B1']['recall'][0]:.1%}")
    print(f"  C1 holdout@1000 {h['C1']['recall'][0]:.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
