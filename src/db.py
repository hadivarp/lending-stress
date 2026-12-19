"""SQLite schema. One file, no server, so the whole study is reproducible by
cloning the repo and running the pipeline."""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "lending.db"

SCHEMA = """
-- Provenance: every row of market data traces back to one logged HTTP call.
CREATE TABLE IF NOT EXISTS fetch_log (
    fetch_id    INTEGER PRIMARY KEY,
    url         TEXT NOT NULL,
    fetched_at  TEXT NOT NULL,
    http_status INTEGER,
    n_bytes     INTEGER,
    sha256      TEXT
);

CREATE TABLE IF NOT EXISTS pools (
    pool_id     TEXT PRIMARY KEY,
    project     TEXT NOT NULL,
    chain       TEXT NOT NULL,
    symbol      TEXT NOT NULL,
    snapshot_supply_usd REAL,
    fetch_id    INTEGER REFERENCES fetch_log(fetch_id)
);

CREATE TABLE IF NOT EXISTS pool_days (
    pool_id          TEXT NOT NULL REFERENCES pools(pool_id),
    date             TEXT NOT NULL,
    total_supply_usd REAL,
    total_borrow_usd REAL,
    utilization      REAL,
    apy_base_borrow  REAL,
    fetch_id         INTEGER REFERENCES fetch_log(fetch_id),
    PRIMARY KEY (pool_id, date)
);

CREATE INDEX IF NOT EXISTS idx_pool_days_date ON pool_days(date);
"""


def connect(path=DB_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con
