"""Build the raw panel: one row per (lending pool, day).

Universe note. Pools are discovered from today's DefiLlama snapshot, so pools
that shut down entirely before today cannot appear. That is survivorship bias
we cannot remove with this endpoint, and it is recorded in docs/LIMITATIONS.md.
What we DO remove is lookahead on size: history is fetched for any pool that is
reasonably large today, but a pool-day only becomes scoreable once the pool was
actually large ON THAT DAY (see labels.POINT_IN_TIME_MIN_SUPPLY_USD).
"""
import sys

from db import connect
from sources import CHART_LEND_BORROW, POOLS_BORROW, fetch_json

# Cast a wider net than the scoring threshold so that pools which have since
# shrunk still contribute the days when they were large.
DISCOVERY_MIN_SUPPLY_USD = 25_000_000


def utilization(supply, borrow):
    if not supply or borrow is None or supply <= 0:
        return None
    return borrow / supply


def discover_universe(con):
    fetch_id, payload = fetch_json(POOLS_BORROW, con, cache_key="poolsBorrow")
    rows = []
    for p in payload["data"]:
        supply = p.get("totalSupplyUsd") or 0
        if supply < DISCOVERY_MIN_SUPPLY_USD:
            continue
        rows.append((p["pool"], p["project"], p["chain"], p["symbol"], supply, fetch_id))
    con.executemany(
        "INSERT OR REPLACE INTO pools"
        " (pool_id, project, chain, symbol, snapshot_supply_usd, fetch_id)"
        " VALUES (?,?,?,?,?,?)",
        rows,
    )
    con.commit()
    return [r[0] for r in rows]


def main():
    con = connect()
    pool_ids = discover_universe(con)
    print(f"universe: {len(pool_ids)} pools with >= ${DISCOVERY_MIN_SUPPLY_USD/1e6:.0f}M supply today")

    n_rows = 0
    failures = []
    for i, pool_id in enumerate(pool_ids, 1):
        url = CHART_LEND_BORROW.format(pool_id=pool_id)
        try:
            fetch_id, payload = fetch_json(url, con, cache_key=f"chart_{pool_id}")
        except Exception as err:  # noqa: BLE001
            failures.append((pool_id, repr(err)))
            continue
        rows = []
        for r in payload.get("data", []):
            date = r["timestamp"][:10]
            supply, borrow = r.get("totalSupplyUsd"), r.get("totalBorrowUsd")
            rows.append((pool_id, date, supply, borrow,
                         utilization(supply, borrow), r.get("apyBaseBorrow"), fetch_id))
        con.executemany(
            "INSERT OR REPLACE INTO pool_days (pool_id, date, total_supply_usd,"
            " total_borrow_usd, utilization, apy_base_borrow, fetch_id) VALUES (?,?,?,?,?,?,?)",
            rows,
        )
        con.commit()
        n_rows += len(rows)
        if i % 25 == 0:
            print(f"  {i}/{len(pool_ids)} pools, {n_rows} pool-days")

    print(f"ingested {n_rows} pool-days from {len(pool_ids)-len(failures)} pools")
    if failures:
        print(f"FAILED {len(failures)}:", failures[:5], file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
