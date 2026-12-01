"""TREND read on made-up prices (no download). Usage: python -I selftest.py

1. A slow crash: the 200-day line steps aside, so its worst fall is much smaller than holding's; the trade comes a
   day after the signal; each switch costs 4 bps; out of the market it earns the cash rate.
2. Volatility targeting: with a steady daily move of 2%, the weight is 10% / (2% x sqrt 252) from the day after the
   next trade; costs 4 bps x the change in weight.
3. The read refuses a historical window that reaches 2026-12-01 and any read before its date.
"""
import datetime as dt
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import common as C  # noqa: E402
import rules as R  # noqa: E402
from read import evaluate  # noqa: E402

import fwcommon as fw  # noqa: E402


def frame(ret, cash=0.0001):
    idx = pd.bdate_range("2010-01-04", periods=len(ret))
    level = np.cumprod(1 + np.asarray(ret))
    return R._frame(idx, ret, level, np.full(len(ret), cash), 252, "stock", C.STOCK_SIDE, C.STOCK_SIDE)


def main():
    # 1. the 200-day line through a slow crash
    ret = np.r_[np.full(400, 0.0005), np.full(150, -0.004), np.full(300, 0.001)]
    a = frame(ret)
    s, e = a.index[260].date(), a.index[-1].date()
    x = evaluate("MA", {"n": 200}, a, s, e, b=200)
    assert x["rule"]["max_dd"] > x["hold"]["max_dd"] + 0.2, (x["rule"]["max_dd"], x["hold"]["max_dd"])
    o = R.run("MA", {"n": 200}, a)
    sig = C.sig_sma(a["level"].values, 200)
    k = int(np.where((sig[:-1] == 1) & (sig[1:] == 0))[0][0]) + 1      # the first close below the line
    assert o["held"][k + 1] == 1 and o["held"][k + 2] == 0              # traded at the next close
    pr = R.period_returns("MA", a, o, a.index[k - 5], a.index[k + 10])
    j = list(pr["dates"]).index(a.index[k + 1])
    assert abs(pr["net"][j] - (ret[k + 1] - 0.0004)) < 1e-12           # 2 bps out of SPY + 2 bps into T-bills
    assert abs(pr["net"][j + 3] - 0.0001) < 1e-12                       # in cash: the cash rate
    # 2. volatility targeting with a steady 2% daily move
    ret = np.tile([0.02, -0.02], 200)
    a = frame(ret)
    o = R.run("VOL", {"window": 21, "target": 0.10}, a)
    w = 0.10 / (0.02 * np.sqrt(252))
    assert abs(np.nanmax(o["held"]) - w) < 1e-12 and abs(np.nanmin(o["held"][~np.isnan(o["held"])]) - w) < 1e-12
    first = int(np.argmax(~np.isnan(o["held"])))
    x = evaluate("VOL", {"window": 21, "target": 0.10}, a, a.index[first].date(), a.index[-1].date(), b=100)
    assert abs(x["rule"]["time_in"] - w) < 1e-9
    # 3. the date lock
    p = subprocess.run([sys.executable, "-I", str(HERE / "read.py"), "--historical", "2026-01-01", "2026-12-01"],
                       capture_output=True, text=True)
    assert p.returncode != 0 and "refused" in p.stdout + p.stderr
    if fw.today_utc() < dt.date(2027, 12, 10):
        p = subprocess.run([sys.executable, "-I", str(HERE / "read.py"), "--read", "1"], capture_output=True,
                           text=True)
        assert p.returncode != 0 and "refused" in p.stdout + p.stderr
    print("selftest ok")


if __name__ == "__main__":
    main()
