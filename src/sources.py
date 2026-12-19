"""HTTP clients for the free, keyless endpoints this study uses.

Every call is written to fetch_log with its URL and timestamp, so any number on
the published page can be traced to the exact request that produced it.
"""
import gzip
import hashlib
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent.parent / "raw"
USER_AGENT = "lending-stress-research/0.1 (+https://github.com/hadivarp)"

POOLS_BORROW = "https://yields.llama.fi/poolsBorrow"
CHART_LEND_BORROW = "https://yields.llama.fi/chartLendBorrow/{pool_id}"


def fetch_json(url, con, *, cache_key=None, retries=4, backoff=2.0):
    """GET url, log provenance, cache the raw body on disk, return parsed JSON."""
    cache_key = cache_key or hashlib.sha1(url.encode()).hexdigest()
    cache_path = RAW_DIR / f"{cache_key}.json.gz"
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read()
                status = resp.status
            break
        except (urllib.error.URLError, TimeoutError) as err:
            last_err = err
            if attempt == retries - 1:
                raise
            time.sleep(backoff * (2 ** attempt))
    else:  # pragma: no cover
        raise last_err

    with gzip.open(cache_path, "wb") as fh:
        fh.write(body)

    cur = con.execute(
        "INSERT INTO fetch_log (url, fetched_at, http_status, n_bytes, sha256)"
        " VALUES (?,?,?,?,?)",
        (
            url,
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            status,
            len(body),
            hashlib.sha256(body).hexdigest(),
        ),
    )
    return cur.lastrowid, json.loads(body)
