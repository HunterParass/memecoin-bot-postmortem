"""Print the CBOE file paths of the monthly VIX futures contracts in CBOE's product list (JSON), oldest first."""
import json
import sys

rows = [r for v in json.load(open(sys.argv[1])).values() for r in v
        if r.get("duration_type") == "M" and r.get("futures_root") == "VX"]
for r in sorted(rows, key=lambda r: r["expire_date"]):
    p = r["path"]
    if p.startswith("data/us/futures/market_statistics/historical_data/VX/VX_") and p.endswith(".csv"):
        print(p)
