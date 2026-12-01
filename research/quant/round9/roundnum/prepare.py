"""Turn the raw downloads into compact arrays ($R9_SCRATCH/prepared/<asset>.npz, tbill.npz) and run the plan's
mechanical data checks (checks.json). No rule or outcome is computed here.

  python -I prepare.py
"""
import csv
import glob
import io
import json
import os
import sys
import zipfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

MIN = np.timedelta64(1, "m")


def read_crypto(a):
    s = common.SYMBOL[a]
    files = sorted(glob.glob(os.path.join(common.scratch(), "binance", s, "*.zip")))
    rows = []
    for f in files:
        with zipfile.ZipFile(f) as z:
            for name in z.namelist():
                txt = z.read(name).decode()
                arr = np.loadtxt(io.StringIO("\n".join(ln for ln in txt.splitlines() if ln[:1].isdigit())),
                                 delimiter=",", usecols=(0, 1, 2, 3, 4), ndmin=2)
                rows.append(arr)
    x = np.concatenate(rows)
    ts = x[:, 0].astype(np.int64)
    ts = np.where(ts > 10**14, ts // 1000, ts)  # microseconds from 2025 on
    t = (ts // 60000).astype("datetime64[m]")
    order = np.argsort(t, kind="stable")
    t, x = t[order], x[order]
    dup = int((np.diff(t.astype(np.int64)) == 0).sum())
    keep = np.r_[True, np.diff(t.astype(np.int64)) != 0]
    return t[keep], x[keep, 1], x[keep, 2], x[keep, 3], x[keep, 4], dup, len(files)


def read_etf(tk):
    j = json.load(open(os.path.join(common.scratch(), "nasdaq", f"{tk}_hist.json")))
    rows = j["data"]["tradesTable"]["rows"]

    def num(v):
        return float(v.replace("$", "").replace(",", ""))
    d = np.array([np.datetime64(f"{r['date'][6:10]}-{r['date'][0:2]}-{r['date'][3:5]}") for r in rows])
    o = np.array([num(r["open"]) for r in rows])
    h = np.array([num(r["high"]) for r in rows])
    lo = np.array([num(r["low"]) for r in rows])
    c = np.array([num(r["close"]) for r in rows])
    order = np.argsort(d)
    return d[order], o[order], h[order], lo[order], c[order]


def sigma_per_bar(day, c):
    idx_last = np.r_[np.flatnonzero(np.diff(day) != 0), len(day) - 1]
    days = day[idx_last]
    dc = c[idx_last]
    r = np.diff(np.log(dc))  # r[k]: from day k's close to day k+1's close
    sig = np.full(len(days), np.nan)
    for i in range(31, len(days)):
        # day i uses returns r[i-31 .. i-2]: the 30 returns ending with the close of day i-1
        sig[i] = np.std(r[i - 31:i - 1], ddof=1)
    pos = np.searchsorted(days, day)
    return sig[pos], days, sig


def tbills():
    rows = {}
    for f in sorted(glob.glob(os.path.join(common.scratch(), "treasury", "bills_*.csv"))):
        with open(f, newline="") as fh:
            for r in csv.DictReader(fh):
                d = r["Date"]
                iso = f"{d[6:10]}-{d[0:2]}-{d[3:5]}"
                v = r.get("4 WEEKS COUPON EQUIVALENT") or r.get("13 WEEKS COUPON EQUIVALENT")
                if v not in (None, "", "N/A"):
                    rows[iso] = float(v)
    ds = np.array(sorted(rows), dtype="datetime64[D]")
    vals = np.array([rows[str(d)] for d in ds])
    cal = np.arange(np.datetime64("2016-11-01"), np.datetime64("2026-12-01"))
    pos = np.searchsorted(ds, cal, side="right") - 1
    rate = np.where(pos >= 0, vals[np.clip(pos, 0, None)], vals[0])
    # Earned on day d at the rate known at the start of d (the last published rate before d).
    pos_prev = np.searchsorted(ds, cal, side="left") - 1
    rate_prev = np.where(pos_prev >= 0, vals[np.clip(pos_prev, 0, None)], vals[0])
    daily = rate_prev / 100.0 / 365.0
    months = np.unique(ds.astype("datetime64[M]"))
    return cal, daily, rate, len(ds), months


def main():
    out = os.path.join(common.scratch(), "prepared")
    os.makedirs(out, exist_ok=True)
    checks = {}
    for a in common.CRYPTO:
        t, o, h, lo, c, dup, nfiles = read_crypto(a)
        dt_min = np.diff(t.astype(np.int64))
        misaligned = int((t.astype(np.int64) % 5 != 0).sum())
        expected = int((t[-1] - t[0]) / (5 * MIN)) + 1
        gaps = np.flatnonzero(dt_min > 30)
        bad = int(((h < np.maximum(o, c) - 1e-9) | (lo > np.minimum(o, c) + 1e-9) | (lo <= 0)).sum())
        day = t.astype("datetime64[D]")
        sig, days, sig_day = sigma_per_bar(day, c)
        np.savez(os.path.join(out, f"{a}.npz"), t=t, o=o, h=h, lo=lo, c=c, sig=sig, days=days, sig_day=sig_day)
        checks[a] = {
            "files": nfiles, "bars": len(t), "first": str(t[0]), "last": str(t[-1]), "duplicates_dropped": dup,
            "misaligned": misaligned, "expected_bars": expected, "missing_share": round(1 - len(t) / expected, 5),
            "bad_ohlc_bars": bad, "gaps_over_30min": len(gaps),
            "gaps_list": [[str(t[g]), int(dt_min[g])] for g in gaps[:60]],
            "misaligned_window": [str(t[np.flatnonzero(t.astype(np.int64) % 5 != 0)][0]),
                                  str(t[np.flatnonzero(t.astype(np.int64) % 5 != 0)][-1])] if misaligned else None,
            # Amendment 5: a few off-grid bars (Binance restarted 3 minutes off the grid after its Feb 2018
            # outage) are real 5-minute bars and are kept.
            "ok": bool(misaligned < 0.001 * len(t) and bad == 0 and (1 - len(t) / expected) < 0.01),
        }
        print(a, checks[a]["bars"], checks[a]["first"], checks[a]["last"], "ok" if checks[a]["ok"] else "FAIL",
              flush=True)
    etf = {}
    for tk in common.ETFS:
        d, o, h, lo, c = read_etf(tk)
        etf[tk] = d
        gap = np.diff(d).astype(int)
        r = np.abs(np.diff(np.log(c)))
        bad = int(((h < np.maximum(o, c) - 1e-9) | (lo > np.minimum(o, c) + 1e-9) | (lo <= 0)).sum())
        sig, days, sig_day = sigma_per_bar(d, c)
        t = d.astype("datetime64[m]")
        np.savez(os.path.join(out, f"{tk}.npz"), t=t, o=o, h=h, lo=lo, c=c, sig=sig, days=d, sig_day=sig_day)
        checks[tk] = {"bars": len(d), "first": str(d[0]), "last": str(d[-1]), "max_gap_days": int(gap.max()),
                      "gaps_over_5_days": [str(d[i]) for i in np.flatnonzero(gap > 5)],
                      "max_abs_daily_move": round(float(r.max()), 4), "bad_ohlc_bars": bad,
                      "ok": bool(gap.max() <= 5 and r.max() < 0.15 and bad == 0)}
        print(tk, checks[tk], flush=True)
    common_dates = len(np.intersect1d(etf["SPY"], etf["QQQ"])) / max(len(etf["SPY"]), len(etf["QQQ"]))
    checks["etf_shared_dates"] = round(common_dates, 5)
    cal, daily, rate, nrows, months = tbills()
    all_months = np.arange(np.datetime64("2016-11"), np.datetime64("2026-12"))
    missing = [str(m) for m in all_months if m not in set(months)]
    np.savez(os.path.join(out, "tbill.npz"), cal=cal, daily=daily, rate=rate)
    checks["tbills"] = {"rows": nrows, "months_missing": missing, "ok": not missing}
    checks["all_ok"] = bool(all(v["ok"] for k, v in checks.items() if isinstance(v, dict)) and common_dates >= 0.99)
    with open(os.path.join(common.HERE, "checks.json"), "w") as f:
        json.dump(checks, f, indent=1)
    print("all_ok", checks["all_ok"])


if __name__ == "__main__":
    main()
