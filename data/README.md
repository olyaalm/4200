# Data

## 1. Get the PeeringDB snapshot (run once, ~2–5 min)

```
pip install pandas requests
python data/pull_snapshot.py                  # everything
python data/pull_snapshot.py --skip-netixlan  # faster; netixlan isn't needed for V1–V5
```

Writes to `data/snapshot/`:

| File | What it is |
|---|---|
| `peeringdb_fac.csv` | **Primary dataset**: one row per interconnection facility (lat/lon, city, country, `region_continent`, `net_count`, `ix_count`, `carrier_count`) |
| `peeringdb_ix.csv` | Internet exchanges |
| `peeringdb_net.csv` | Networks |
| `peeringdb_netixlan.csv` | Network ↔ exchange links |
| `wb_population.csv` | World Bank population (SP.POP.TOTL), 2015 onward |
| `snapshot_info.json` | Timestamp + row counts, to cite which snapshot we used |

Only active records (`status == "ok"`) are kept, and duplicate IDs are dropped.
If you hit rate limits, set `PEERINGDB_API_KEY` (free, from your PeeringDB profile).

## 2. Reference tables (already included)

| File | What it is |
|---|---|
| `reference/country_regions.csv` | ISO-2 ↔ ISO-3 codes + UN region / sub-region, for the population join and the region check. Source: [lukes/ISO-3166-Countries-with-Regional-Codes](https://github.com/lukes/ISO-3166-Countries-with-Regional-Codes). Taiwan's region was blank and has been filled as Asia / Eastern Asia. |
| `reference/wb_population.csv` | World Bank population 2015–2025, countries only (aggregates removed), via [datasets/population](https://github.com/datasets/population). It's a backup in case the World Bank API is down. Taiwan isn't in World Bank data, so it'll need flagging as missing. |

**Gotcha:** Namibia's ISO-2 code is `NA`, which pandas reads as missing by default. Load with:

```python
pd.read_csv(path, keep_default_na=False, na_values=[""])
```

## 3. Older files

`PEERING_DB_CONN_DATA_CENT*.csv` are the World Bank Data360 country-level counts (2023), which give one number per country. The facility-level snapshot above is what V1–V5 need.
