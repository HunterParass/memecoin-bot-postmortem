"""The CEF read on made-up snapshots (no download). Usage: python -I selftest.py

14 funds, snapshots Nov 2026 (from Sep 1) to Mar 2027, constant prices and NAVs (so every discount is fixed):
1. the picks are the 10 widest discounts among eligible funds; a fund at $1.50 as traded (the widest discount) and a
   fund trading $20,000 a day are never picked;
2. the first month costs exactly the volume tiers (9 funds at 0.35% + 0.05% slippage, F05 at $150,000 a day
   0.50% + 0.05%) and earns nothing else;
3. a 1-for-5 reverse split (Nasdaq-style: past prices adjusted, past NAVs not; Yahoo lists the split) makes no
   fake return or discount jump, and does not trip the as-traded $2 screen ($3 as traded);
4. a distribution with the price and NAV dropping by its amount gives a 0% total return (price and NAV);
5. a fund that stops trading mid-month earns its last return, then T-bills;
6. the read refuses to run before its date.
"""
import csv
import datetime as dt
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import core  # noqa: E402
import read as R  # noqa: E402
from record import COLS  # noqa: E402

MONTHS = ["2026-11", "2026-12", "2027-01", "2027-02", "2027-03"]
SPLIT_DAY, DIST_DAY, DEAD_DAY = "2027-01-15", "2027-01-15", "2027-02-10"


def weekdays(a, b):
    out, x = [], a
    while x <= b:
        if x.weekday() < 5:
            out.append(x.isoformat())
        x += dt.timedelta(days=1)
    return out


def fund_values(t, d, recorded_on):
    """(close, volume, nav) of fund t on day d as a snapshot taken after `recorded_on` would show it."""
    k = int(t[1:])
    nav = 20.0
    disc = -0.02 * k                                   # F01 -2% ... F12 -24%
    close, vol = nav * (1 + disc), 50_000
    if t == "F13":
        close, nav, vol = 1.5, 2.5, 500_000            # -40%, but $1.50 as traded
    if t == "F14":
        close, nav, vol = 10.0, 20.0, 2_000            # -50%, $20,000 a day
    if t == "F05":
        close, nav = 3.0, 3.6                          # -16.7%; 1-for-5 reverse split on SPLIT_DAY
        if d >= SPLIT_DAY:
            close, nav, vol = close * 5, nav * 5, vol / 5
        elif recorded_on >= SPLIT_DAY:                 # as Nasdaq serves it: past prices adjusted, past NAVs not
            close, vol = close * 5, vol / 5
    if t == "F02" and d >= DIST_DAY:
        close, nav = close - 0.10, nav - 0.10          # the distribution leaves both
    return close, vol, nav


def make_snapshots(folder):
    tickers = [f"F{k:02d}" for k in range(1, 15)]
    for m in MONTHS:
        y, mo = int(m[:4]), int(m[5:])
        a = dt.date(y, mo, 1)
        b = dt.date(y + mo // 12, mo % 12 + 1, 1) - dt.timedelta(days=1)
        start = dt.date(2026, 9, 1) if m == "2026-11" else a - dt.timedelta(days=12)
        rows = []
        for t in tickers:
            for d in weekdays(start, b):
                if t == "F07" and d > DEAD_DAY:
                    continue
                c, v, n = fund_values(t, d, b.isoformat())
                rows.append({"kind": "day", "ticker": t, "date": d, "close": c, "volume": v, "nav": n, "adj_nav": n})
            if t == "F02" and start.isoformat() <= DIST_DAY <= b.isoformat():
                rows.append({"kind": "div", "ticker": t, "date": DIST_DAY, "value": 0.10})
            if t == "F05" and start.isoformat() <= SPLIT_DAY <= b.isoformat():
                rows.append({"kind": "split", "ticker": t, "date": SPLIT_DAY, "value": 0.2})
        rows.append({"kind": "meta", "ticker": "", "date": f"{b + dt.timedelta(days=3)}T00:00", "info": "test"})
        with open(folder / f"{m}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            for r in rows:
                w.writerow({c: r.get(c, "") for c in COLS})
    reg = {t: {"ticker": t, "nav_symbol": "X" + t + "X", "listed_name": t + " Fund", "nav_name": t + " Fund",
               "type": "equity", "first_seen": "2026-11", "first_price": "before 2026-04-01"} for t in tickers}
    return reg


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        snaps_dir = root / "snapshots"
        snaps_dir.mkdir()
        reg = make_snapshots(snaps_dir)
        tdir = root / "treasury"
        tdir.mkdir()
        for y in (2026, 2027):     # a flat 3.65% a year (13-week coupon equivalent)
            (tdir / f"bills-{y}.csv").write_text('Date,"13 WEEKS COUPON EQUIVALENT"\n' + "\n".join(
                f"{d[5:7]}/{d[8:10]}/{d[:4]},3.65" for d in weekdays(dt.date(y, 1, 1), dt.date(y, 12, 31))) + "\n")
        snaps = R.load_snapshots(snaps_dir, "2027-02")
        path, PT, info = R.build_panel(snaps, reg, root, "2027-03-31")
        p = core.Panel(str(root))
        p.elig = R.eligibility(p, PT)
        k0 = next(k for k, d in enumerate(p.dec_dates) if d[:7] == "2026-12")
        k1 = next(k for k, d in enumerate(p.dec_dates) if d[:7] == "2027-02")
        tk = p.tickers
        # 1. picks
        pool = [tk[i] for i in core.pool(p, k0)]
        assert "F13" not in pool and "F14" not in pool, pool
        picks = [tk[i] for i in core.sel_abs(p, k0)]
        want = sorted(["F12", "F11", "F10", "F09", "F08", "F07", "F06", "F05", "F04", "F03"])
        assert sorted(picks) == want, picks
        # 2. first month: only the cost
        o = core.simulate(p, [core.sel_abs(p, k) for k in range(len(p.dec))], k0, k0 + 1)
        assert abs(o["cost"][0] - (9 * 0.004 + 0.0055) / 10) < 1e-12, o["cost"][0]
        assert abs(o["gross"][0]) < 1e-12, o["gross"][0]
        # 3. the split: F05's January return is 0 on the latest scale, and as traded it stayed above $2
        i5 = tk.index("F05")
        assert abs(p.ret[k0, i5]) < 1e-12, p.ret[k0, i5]
        assert np.nanmin(PT[i5]) >= 2.0 and abs(p.P[i5, p.dec[k0]] / PT[i5, p.dec[k0]] - 5) < 1e-12
        jan14 = p.days.index("2027-01-14")
        assert abs(PT[i5, jan14] - 3.0) < 1e-12 and abs(p.P[i5, jan14] - 15.0) < 1e-12, PT[i5, jan14]
        assert np.nanmax(np.abs(p.DISC[i5] + 1 / 6)) < 1e-9 and p.start_after[i5] == -1
        # 4. the distribution: 0% total return on price and NAV in January
        i2 = tk.index("F02")
        assert abs(p.ret[k0, i2]) < 1e-12 and abs(p.navret[k0, i2]) < 1e-12, (p.ret[k0, i2], p.navret[k0, i2])
        # 5. the dead fund: February = T-bills from its last day to the month end
        i7 = tk.index("F07")
        b = p.dec[k0 + 2]
        e = p.last_px[i7]
        assert p.days[e] == DEAD_DAY, p.days[e]
        assert abs(p.ret[k0 + 1, i7] - (p.TBI[b] / p.TBI[e] - 1)) < 1e-12
        assert p.ret[k0 + 1, i7] > 0
        res = R.score(p, k0, k1, n_random=50)
        assert res["months"] == 2 and not res["passes"]
    # 6. the date lock
    if dt.date.today() < dt.date(2028, 1, 20):
        q = subprocess.run([sys.executable, "-I", str(HERE / "read.py"), "--read", "1"], capture_output=True,
                           text=True)
        assert q.returncode != 0 and "refused" in q.stdout + q.stderr, q
    print("selftest ok")


if __name__ == "__main__":
    main()
