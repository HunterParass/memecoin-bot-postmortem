"""The forward parts of the SHORTNEW read on made-up data (no download). Usage: python -I selftest.py
(The short engine itself: selftest_engine.py, shortnew's own self-test copied unchanged.)

1. Blinding by name: shortnew's pump.fun decisions stand; any new ticker shared with a pump-mint coin is out as a
   listing; a null coin shortnew kept after its check stays.
2. The entry: perp already trading -> the spot day-2 close; perp from day 5 -> the close of its first full day;
   an old perp under a reused ticker (a gap over 7 days) is not the new coin's; too late (> D + 30) -> no entry.
3. The rename check: a first price equal to an ended pair's last price x 1, x 1000 (within 5%) is a rename;
   x 24,000 is not.
4. A whole short through shortnew's engine on a made-up perp, and the summary with its stop rules.
5. The date lock refuses a historical window reaching 2026-12-01 and any read before its date; tickers with an AI
   model's name are masked.
"""
import datetime as dt
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from engine import Perp, short_trade  # noqa: E402
from read import entry_day, is_pump, rename_match  # noqa: E402
from study import summarize  # noqa: E402

import fwcommon as fw  # noqa: E402


def candles(days, closes=None):
    c = np.full(len(days), 100.0) if closes is None else np.asarray(closes, float)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "quote_volume": 50e6}, index=days)


def main():
    # 1. blinding by name
    pumps = {"NEWPUMPY", "DOT", "AI"}
    assert is_pump("PNUT", set()) and is_pump("PUMP", set()) and is_pump("FARTCOIN", set())
    assert is_pump("NEWPUMPY", pumps) and not is_pump("SOMECOIN", pumps)
    assert is_pump("DOT", pumps) and not is_pump("DOT", pumps, listing=False)   # kept by shortnew as a null coin
    # 2. the entry rule
    D = date(2027, 3, 10)
    k = candles([D - timedelta(days=20) + timedelta(days=i) for i in range(60)])
    start, when, e = entry_day(k, D)
    assert when == "before" and e == D + timedelta(days=1)
    k = candles([D + timedelta(days=4 + i) for i in range(40)])
    start, when, e = entry_day(k, D)
    assert when == "within 30 days" and start == D + timedelta(days=4) and e == D + timedelta(days=5)
    old = [D - timedelta(days=400) + timedelta(days=i) for i in range(100)]
    new = [D + timedelta(days=2 + i) for i in range(40)]
    start, when, e = entry_day(candles(old + new), D)
    assert start == D + timedelta(days=2) and e == D + timedelta(days=3)
    start, when, e = entry_day(candles([D + timedelta(days=35 + i) for i in range(10)]), D)
    assert e is None and when == "later"
    # 3. renames
    assert rename_match(1.02, 1.0) == 0 and rename_match(0.00103, 1.0) == -3 and rename_match(24000.0, 1.0) is None
    assert rename_match(1.2, 1.0) is None
    # 4. a whole short: the coin falls 20% over the week
    days = [D - timedelta(days=5) + timedelta(days=i) for i in range(30)]
    closes = [100.0] * 7 + [80.0] * 23
    p = Perp(candles(days, closes), None, days[0])
    t = short_trade(p, D + timedelta(days=1), 7)
    assert t["reason"] == "time" and abs(t["x_exit"] - 0.8) < 1e-12 and t["ret"] > 0.19
    recs = []
    for i in range(40):
        r = dict(t, symbol=f"C{i}", day=f"2027-{1 + i % 12:02d}-10", entry_day=f"2027-{1 + i % 12:02d}-11",
                 month=f"2027-{1 + i % 12:02d}", tbill=0.001)
        recs.append(r)
    s = summarize(recs, np.full((40, 10), 0.0), 12, k_tests=1)
    assert s["trades"] == 40 and s["passes"] is False or s["P_net_vs_tbill"] is not None
    # 5. the date lock and the name filter
    py = sys.executable
    q = subprocess.run([py, "-I", str(HERE / "read.py"), "--historical", "2026-01-01", "2026-12-01"],
                       capture_output=True, text=True)
    assert q.returncode != 0 and "refused" in q.stdout + q.stderr
    if fw.today_utc() < dt.date(2027, 12, 10):
        q = subprocess.run([py, "-I", str(HERE / "read.py"), "--read", "1"], capture_output=True, text=True)
        assert q.returncode != 0 and "refused" in q.stdout + q.stderr
    w = fw.BANNED[0].upper()
    assert fw.safe(w + "USDT").startswith("MASKED-") and fw.safe("BTCUSDT") == "BTCUSDT"
    print("selftest ok")


if __name__ == "__main__":
    main()
