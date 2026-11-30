"""The scored periods, run once with the frozen rules (BTC and SOL Dec 2022 - Nov 29 2026, SPY 2017 - Nov 27 2026).
Also the CME fill rates over the whole history (2018 - May 2026). Writes results.json.
Usage: nice -n 10 python -I score.py
"""
import json
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

t0 = time.time()
with open(os.path.join(C.HERE, "frozen.json")) as f:
    frozen = json.load(f)
if frozen["code_sha256_16"]["common.py"] != C.file_hash("common.py"):
    sys.exit("common.py changed after frozen.json was written: log an amendment first")

out = {"frozen": frozen}
for asset in ("BTC", "SOL", "SPY"):
    start, end = C.PERIODS[asset]["score"]
    df = C.load_asset(asset)
    df = df[df.index <= pd.Timestamp(end)]
    out[asset] = C.run_daily_asset(asset, df, start, end)
    if asset == "BTC":
        h = C.load_hourly("BTC")
        fut = C.load_yahoo("BTC=F", end=end)
        out["BTC_CME"] = C.run_cme(h, df, fut, start, end)
        # the claim over the whole history: every weekend gap from 2018 to May 2026, fills tracked to Nov 2026
        all_start = C.PERIODS["BTC"]["report"][0]
        we = C.cme_weekends(h, all_start, end)
        fg = [r for r in C.futures_gaps(fut) if r["before"] >= all_start]
        out["CME_all_years"] = {
            "spot_fill": C.fill_summary(C.spot_fill_stats(h, we, end), "spot"),
            "futures_fill": C.fill_summary(fg),
            "futures_fill_no_expiry": C.fill_summary([r for r in fg if not r["expiry_weekend"]]),
            "futures_unfilled": sorted([{k: r[k] for k in ("before", "F", "S", "gap")} for r in fg
                                        if r["fill_date"] is None], key=lambda r: -abs(r["gap"])),
        }
    print(asset, "done", round(time.time() - t0), "s", flush=True)

with open(os.path.join(C.HERE, "results.json"), "w") as f:
    json.dump(C.to_jsonable(out), f, indent=0)
print("written", round(time.time() - t0), "s")
