"""
Pull a frozen snapshot of the project datasets into CSVs.

    python data/pull_snapshot.py            # from the repo root
    python data/pull_snapshot.py --skip-netixlan   # faster, skips the biggest table

Writes to data/snapshot/:
    peeringdb_fac.csv        facilities (our primary dataset: lat/lon, country,
                             region_continent, net_count, ix_count, carrier_count)
    peeringdb_ix.csv         internet exchanges
    peeringdb_net.csv        networks
    peeringdb_netixlan.csv   network <-> exchange links
    wb_population.csv        World Bank SP.POP.TOTL, every country, 2015 onward
    snapshot_info.json       when the snapshot was taken + row counts

Only active records (status == "ok") are kept from PeeringDB.
Optional: set PEERINGDB_API_KEY to get higher rate limits
(create one at https://www.peeringdb.com/ under your profile).
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

PDB_BASE = os.environ.get("PDB_BASE", "https://www.peeringdb.com/api")
WB_BASE = os.environ.get("WB_BASE", "https://api.worldbank.org/v2")
OUT_DIR = Path(__file__).resolve().parent / "snapshot"
PAGE = 1000          # rows per request when paging
MAX_RETRIES = 6


def session():
    s = requests.Session()
    s.headers["User-Agent"] = "ds4200-student-project/1.0"
    key = os.environ.get("PEERINGDB_API_KEY")
    if key:
        s.headers["Authorization"] = f"Api-Key {key}"
    return s


def get_json(s, url, params):
    """GET with retry on 429 / 5xx, honouring Retry-After."""
    for attempt in range(MAX_RETRIES):
        r = s.get(url, params=params, timeout=120)
        if r.status_code == 429 or r.status_code >= 500:
            wait = r.headers.get("Retry-After")
            wait = float(wait) if wait and wait.isdigit() else 10 * (attempt + 1)
            print(f"    {r.status_code} from server, waiting {wait:.0f}s ...")
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"Gave up on {url} after {MAX_RETRIES} retries")


def fetch_pdb(s, obj):
    """Page through /api/<obj> until an empty page comes back."""
    rows, skip = [], 0
    while True:
        data = get_json(s, f"{PDB_BASE}/{obj}",
                        {"limit": PAGE, "skip": skip, "status": "ok", "depth": 0})["data"]
        rows.extend(data)
        print(f"    {obj}: {len(rows)} rows")
        if len(data) < PAGE:
            break
        skip += PAGE
        time.sleep(3)            # be polite to the anonymous rate limit
    df = pd.DataFrame(rows)
    # list / dict columns (e.g. social_media) -> JSON text so the CSV stays flat
    for col in df.columns:
        if df[col].map(lambda v: isinstance(v, (list, dict))).any():
            df[col] = df[col].map(lambda v: json.dumps(v) if isinstance(v, (list, dict)) else v)
    if "status" in df.columns:
        df = df[df["status"] == "ok"]
    if "id" in df.columns:
        df = df.drop_duplicates("id").sort_values("id")
    return df.reset_index(drop=True)


def fetch_population(s):
    url = f"{WB_BASE}/country/all/indicator/SP.POP.TOTL"
    params = {"format": "json", "date": "2015:2030", "per_page": 20000}
    meta, data = get_json(s, url, params)
    df = pd.DataFrame({
        "iso2": [d["country"]["id"] for d in data],
        "iso3": [d["countryiso3code"] for d in data],
        "country_name": [d["country"]["value"] for d in data],
        "year": [int(d["date"]) for d in data],
        "population": [d["value"] for d in data],
    })
    df = df.dropna(subset=["population"])
    df["population"] = df["population"].astype("int64")
    return df.sort_values(["iso3", "year"]).reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-netixlan", action="store_true",
                    help="skip the largest table (not needed for V1-V5)")
    args = ap.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    s = session()
    info = {"taken_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "files": {}}

    objs = ["fac", "ix", "net"] + ([] if args.skip_netixlan else ["netixlan"])
    for obj in objs:
        print(f"Fetching PeeringDB {obj} ...")
        df = fetch_pdb(s, obj)
        path = OUT_DIR / f"peeringdb_{obj}.csv"
        df.to_csv(path, index=False)
        info["files"][path.name] = {"rows": len(df), "source": f"{PDB_BASE}/{obj}"}
        print(f"  -> {path.name}: {len(df)} rows")

    print("Fetching World Bank population ...")
    pop = fetch_population(s)
    path = OUT_DIR / "wb_population.csv"
    pop.to_csv(path, index=False)
    info["files"][path.name] = {"rows": len(pop),
                                "source": f"{WB_BASE}/country/all/indicator/SP.POP.TOTL"}
    print(f"  -> {path.name}: {len(pop)} rows")

    (OUT_DIR / "snapshot_info.json").write_text(json.dumps(info, indent=2))
    print(f"\nDone. Snapshot written to {OUT_DIR}")


if __name__ == "__main__":
    sys.exit(main())
