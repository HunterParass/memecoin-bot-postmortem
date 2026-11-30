"""Added after the single scored run (descriptive only, no test or verdict): the round trip at $700 as well as
$2,000, so the $700-$2,000 range of the brief is covered. Writes extra.json. Usage: python -I extra.py ROOT"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PERIODS = {"all 2018-2026": ("2018-01-01", "2026-11-29"), "scored 2022-12 to 2026-11": ("2022-12-01", "2026-11-29"),
           "2026 so far": ("2026-01-01", "2026-11-29")}


def main(root):
    cache = {"BTC": C.binance_hourly(root, "BTCUSDT")}
    out = {}
    for coin in ["XRP", "BTC"]:
        cache[coin] = cache.get(coin) if coin in cache else C.binance_hourly(root, f"{coin}USDT")
        p = C.hourly_premium(root, coin, cache)
        P = C.daily_premium(p)
        b = C.binance_usdt_close(root, coin, cache)
        bd = b.groupby(b.index.floor("D")).mean().reindex(P.index)
        out[coin] = {}
        for size in [700, 2000]:
            cost = 0.0125 + C.WIRE_USD / size + C.WFEE[coin] * bd / size
            row = {}
            for name, (a, z) in PERIODS.items():
                m = (P.index >= pd.Timestamp(a, tz="UTC")) & (P.index <= pd.Timestamp(z, tz="UTC"))
                row[name] = {"cost_median": round(float(cost[m].median()), 4),
                             "share_days_above_cost": round(float((P[m] > cost[m]).mean()), 4),
                             "mean_excess_on_those_days": round(float((P[m] - cost[m])[P[m] > cost[m]].mean()), 4)
                             if (P[m] > cost[m]).any() else None}
            out[coin][f"${size}"] = row
    with open(os.path.join(HERE, "extra.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
