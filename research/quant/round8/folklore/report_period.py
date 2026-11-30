"""The report periods only (BTC 2018 - Nov 2022, SOL Oct 2020 - Nov 2022, SPY May 1993 - 2016). Every input is cut
at the report period's end before anything is computed, so nothing after it can be seen. Writes report_period.json
and frozen.json. Usage: nice -n 10 python -I report_period.py
"""
import json
import os
import sys
import time

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

t0 = time.time()
out = {}
for asset in ("BTC", "SOL", "SPY"):
    start, end = C.PERIODS[asset]["report"]
    df = C.load_asset(asset)
    df = df[df.index <= pd.Timestamp(end)]
    out[asset] = C.run_daily_asset(asset, df, start, end)
    if asset == "BTC":
        h = C.load_hourly("BTC")
        h = h[h.index < pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)]
        fut = C.load_yahoo("BTC=F", end=end)
        out["BTC_CME"] = C.run_cme(h, df, fut, start, end)
    print(asset, "done", round(time.time() - t0), "s", flush=True)

with open(os.path.join(C.HERE, "report_period.json"), "w") as f:
    json.dump(C.to_jsonable(out), f, indent=0)

frozen = {
    "written": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
    "note": "Every choice was fixed in PLAN.md before any data; nothing was tuned on the report period.",
    "rules": {"CME": "toward the gap (long below / short above Friday 16:00 Chicago), exit at the gap or next Friday",
              "RSI": "RSI(14) < 30 buy, > 70 sell", "MACD": "MACD(12,26,9) signal-line crosses",
              "BB": "close below BB(20,2) lower band buy, close >= middle band sell",
              "DIP": "close <= 90% of the 52-week high buy, close >= that high sell"},
    "variants_no_verdict": C.VARIANTS + ["CME long", "CME notime", "CME min1"],
    "costs_each_side": {"crypto": C.CRYPTO_SIDE, "SPY": C.SPY_SIDE},
    "periods": C.PERIODS, "cme_last_friday": C.CME_LAST_FRIDAY,
    "spy_next_close_years": list(C.SPY_NEXT_CLOSE_YEARS),
    "k_tests": C.K_TESTS, "alpha": C.ALPHA, "bootstrap": {"resamples": C.NBOOT, "block_weeks": C.BLOCK_WEEKS},
    "random_placements": C.NRAND,
    "code_sha256_16": {"common.py": C.file_hash("common.py"), "score.py": C.file_hash("score.py")},
}
with open(os.path.join(C.HERE, "frozen.json"), "w") as f:
    json.dump(C.to_jsonable(frozen), f, indent=1)
print("written", round(time.time() - t0), "s")
