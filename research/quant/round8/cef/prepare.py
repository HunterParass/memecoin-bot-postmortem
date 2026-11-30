"""Assemble the daily panel (prices, NAVs, distributions, dollar volume) and run the data checks (PLAN.md 2-3).

Usage: python -I prepare.py <scratch-root>
Writes <root>/panel/panel.npz (daily arrays, funds x days) and checks.json here. No strategy return is computed;
the checks look at data consistency only (series spans, scale jumps, distribution matches, NAV dating).
"""
import csv
import datetime as dt
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
NASDAQ_START = "2016-11-28"
END = "2026-11-27"
SPLITS = [2, 3, 4, 5, 6, 8, 10, 1.5, 2.5, 20]


def num(x):
    try:
        return float(str(x).replace("$", "").replace(",", ""))
    except ValueError:
        return np.nan


def iso(mdy):
    m, d, y = mdy.split("/")
    return f"{y}-{m}-{d}"


def nasdaq_rows(path):
    if not os.path.exists(path):
        return []
    d = json.load(open(path)).get("data") or {}
    return ((d.get("tradesTable") or {}).get("rows")) or []


def load_nav(root, sym):
    out = {}
    for r in nasdaq_rows(os.path.join(root, "nasdaq_nav", sym + ".json")):
        c, a = num(r["close"]), num(r.get("adjustedClose"))
        if c > 0 and a > 0:
            out[iso(r["date"])] = (c, a)
    return out


def load_nasdaq_price(root, t):
    out = {}
    for r in nasdaq_rows(os.path.join(root, "nasdaq_price", t + ".json")):
        c, v = num(r["close"]), num(r.get("volume"))
        if c > 0:
            out[iso(r["date"])] = (c, v if v == v else 0.0)
    return out


def load_yahoo(root, t):
    p = os.path.join(root, "yahoo", t + ".json")
    if not os.path.exists(p):
        return None
    try:
        res = json.load(open(p))["chart"]["result"]
    except Exception:
        return None
    if not res:
        return {"px": {}, "div": {}, "split": {}}
    r = res[0]
    off = r["meta"].get("gmtoffset", -18000)
    day = lambda ts: dt.datetime.utcfromtimestamp(ts + off).strftime("%Y-%m-%d")  # noqa: E731
    q = r["indicators"]["quote"][0]
    adj = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    px = {}
    for i, ts in enumerate(r.get("timestamp") or []):
        c = q["close"][i]
        if c is not None and c > 0:
            px[day(ts)] = (c, q["volume"][i] or 0.0, adj[i] if adj else None)
    ev = r.get("events") or {}
    div = {day(int(k)): v["amount"] for k, v in (ev.get("dividends") or {}).items()}
    spl = {day(int(k)): v["numerator"] / v["denominator"] for k, v in (ev.get("splits") or {}).items()}
    return {"px": px, "div": div, "split": spl}


def clean_factor(r):
    """The split factor r is close to (1, k or 1/k), else None."""
    for k in [1] + SPLITS:
        for f in (k, 1 / k):
            if abs(r / f - 1) < 0.02:
                return f
    return None


def split_days(s, comp):
    """[(day index, factor to apply before it)] where series s jumps by a clean split factor (from the last valid
    value) while its companion series moved under 15% or jumped by the same factor."""
    out = []
    k = np.where(~np.isnan(s))[0]
    if len(k) < 2:
        return out
    x = s[k[1:]] / s[k[:-1]]
    for m in np.where(np.abs(np.log(x)) > np.log(1.4))[0]:
        f = clean_factor(x[m])
        if f is None or f == 1:
            continue
        j0, j1 = k[m], k[m + 1]
        c0 = comp[:j0 + 1][~np.isnan(comp[:j0 + 1])]
        c1 = comp[j1:][~np.isnan(comp[j1:])]
        if len(c0) == 0 or len(c1) == 0:
            continue
        cx = c1[0] / c0[-1]
        if abs(np.log(cx)) < np.log(1.15) or abs(cx / f - 1) < 0.03:
            out.append((j1, f))
    return out


def main(root):
    rows = list(csv.DictReader(open(os.path.join(HERE, "universe.csv"))))
    checks = {"funds": len(rows)}
    navs, prices, yah = {}, {}, {}
    for r in rows:
        navs[r["ticker"]] = load_nav(root, r["nav_symbol"])
        prices[r["ticker"]] = load_nasdaq_price(root, r["ticker"])
        yah[r["ticker"]] = load_yahoo(root, r["ticker"])
    bench = {b: load_yahoo(root, b) for b in ("SPY", "AGG", "MUB")}
    bench_nq = {b: load_nasdaq_price(root, b) for b in ("SPY", "AGG", "MUB")}

    # ---- price splice: Yahoo before Nov 28, 2016, Nasdaq from then (PLAN.md section 3) ----
    splice = {}
    for t in prices:
        y = yah[t]
        nq = prices[t]
        if not y or not y["px"]:
            splice[t] = "no yahoo"
            continue
        ov = sorted(d for d in nq if d in y["px"])[:20]
        if not ov:
            splice[t] = "no overlap" if nq else "no nasdaq"
            continue
        ratio = float(np.median([nq[d][0] / y["px"][d][0] for d in ov]))
        f = clean_factor(ratio)
        splice[t] = f if f is not None else f"bad ratio {ratio:.3f}"
    checks["splice"] = {k: sum(1 for v in splice.values() if (v == 1 if k == "same scale" else
                                                               (isinstance(v, float) and v != 1) if k == "rescaled"
                                                               else (isinstance(v, str) and v.startswith(k))))
                        for k in ("same scale", "rescaled", "no yahoo", "no overlap", "no nasdaq", "bad ratio")}
    checks["splice_bad"] = {t: v for t, v in splice.items() if isinstance(v, str) and v.startswith("bad")}

    # ---- calendar: days where at least 30% of funds with a price that year traded ----
    allpx = {}
    for t in prices:
        for d in prices[t]:
            allpx.setdefault(d, 0)
            allpx[d] += 1
        y = yah[t]
        if y and isinstance(splice[t], float):
            for d in y["px"]:
                if d < NASDAQ_START:
                    allpx.setdefault(d, 0)
                    allpx[d] += 1
    days = sorted(d for d in allpx if "2000-01-01" <= d <= END)
    yr_max = {}
    for d in days:
        yr_max[d[:4]] = max(yr_max.get(d[:4], 0), allpx[d])
    days = [d for d in days if allpx[d] >= 0.3 * yr_max[d[:4]]]
    di = {d: i for i, d in enumerate(days)}
    T, N = len(days), len(rows)
    checks["days"] = [days[0], days[-1], T]

    P = np.full((N, T), np.nan)      # close price as traded
    DV = np.full((N, T), np.nan)     # dollar volume
    NAV = np.full((N, T), np.nan)    # NAV as published for that date
    ANAV = np.full((N, T), np.nan)   # distribution-adjusted NAV
    DIST = np.zeros((N, T))          # distribution per share on its ex-date (from the NAV factor)
    YDIV = np.zeros((N, T))          # Yahoo's dividend events (cross-check)
    first_px = np.full(N, -1)
    for i, r in enumerate(rows):
        t = r["ticker"]
        f = splice[t] if isinstance(splice[t], float) else None
        if f is not None:
            for d, (c, v, _a) in yah[t]["px"].items():
                if d < NASDAQ_START and d in di:
                    P[i, di[d]] = c * f
                    DV[i, di[d]] = c * v
            for d, a in yah[t]["div"].items():
                if d in di:
                    YDIV[i, di[d]] = a * f
        for d, (c, v) in prices[t].items():
            if d >= NASDAQ_START and d in di:
                P[i, di[d]] = c
                DV[i, di[d]] = c * v
        for d, (c, a) in navs[t].items():
            if d in di:
                NAV[i, di[d]] = c
                ANAV[i, di[d]] = a
        ok = np.where(~np.isnan(P[i]))[0]
        if len(ok):
            first_px[i] = ok[0]
    # ---- splits: a series that jumps by a clean factor is put back on one scale (Amendment 2) ----
    fixes = []
    for i in range(N):
        for name, S, comp in (("price", P, ANAV), ("nav", NAV, P), ("adjnav", ANAV, P)):
            for j, f in split_days(S[i], comp[i]):
                S[i, :j] *= f
                if name == "price":
                    YDIV[i, :j] *= f
                fixes.append([rows[i]["ticker"], name, days[j], round(1 / f, 3)])
    checks["split_fixes"] = fixes
    for i in range(N):
        # distributions from the NAV adjustment factor, on consecutive NAV observations
        k = np.where(~np.isnan(NAV[i]))[0]
        if len(k) > 1:
            fac = ANAV[i, k] / NAV[i, k]
            ratio = fac[:-1] / fac[1:]
            dd = NAV[i, k[:-1]] * (1 - ratio)
            dd[(dd / NAV[i, k[:-1]]) < 2e-4] = 0.0
            DIST[i, k[1:]] = dd
    # ---- checks: distribution matches against Yahoo (overlap where both exist) ----
    match = tot = 0
    big = []
    for i in range(N):
        yd = np.where(YDIV[i] > 0)[0]
        for j in yd:
            if j >= T or np.isnan(NAV[i, max(j - 1, 0)]):
                continue
            tot += 1
            win = DIST[i, max(j - 1, 0):j + 2]
            a = YDIV[i, j]
            if np.any(np.abs(win - a) <= np.maximum(0.02 * a, 0.002)):
                match += 1
        frac = DIST[i] / np.where(NAV[i] > 0, np.roll(NAV[i], 1), np.nan)
        for j in np.where(frac > 0.25)[0]:
            big.append([rows[i]["ticker"], days[j], round(float(frac[j]), 3)])
    checks["dist_match"] = {"yahoo_events": tot, "matched": match, "share": round(match / tot, 4) if tot else None}
    checks["dist_over_25pct"] = big[:40]
    checks["dist_over_25pct_count"] = len(big)

    # ---- checks: NAV dating (equity funds' daily NAV changes vs SPY at lags -1, 0, +1) ----
    spy = np.full(T, np.nan)
    if bench["SPY"] and bench["SPY"]["px"]:
        for d, (c, v, a) in bench["SPY"]["px"].items():
            if d in di and a:
                spy[di[d]] = a
    else:
        for d, (c, v) in bench_nq["SPY"].items():
            if d in di:
                spy[di[d]] = c
    rs = np.diff(np.log(spy))
    eq = [i for i, r in enumerate(rows) if r["type"] == "equity"]
    lag = {}
    for L in (-1, 0, 1):
        cs = []
        for i in eq:
            rn = np.diff(np.log(ANAV[i]))
            a, b = (rn[L:], rs[:len(rs) - L]) if L >= 0 else (rn[:L], rs[-L:])
            m = ~np.isnan(a) & ~np.isnan(b) & (np.abs(a) < 0.2)
            if m.sum() > 250:
                cs.append(np.corrcoef(a[m], b[m])[0, 1])
        lag[str(L)] = round(float(np.nanmedian(cs)), 3) if cs else None
    checks["nav_lag_corr_median (NAV change at t+L vs SPY at t)"] = lag

    # ---- scale jumps in P/NAV and bad prints ----
    ratio = P / NAV
    jumps, spikes = {}, 0
    bad = np.zeros((N, T), bool)
    start_after = np.full(N, -1)
    for i in range(N):
        k = np.where(~np.isnan(ratio[i]))[0]
        if len(k) < 3:
            continue
        lr = np.log(ratio[i, k])
        dl = np.diff(lr)
        for m in np.where(np.abs(dl) > np.log(1.25))[0]:
            back = m + 1 < len(dl) and abs(dl[m + 1] + dl[m]) < np.log(1.1)
            if back:  # one-day spike: drop that day
                bad[i, k[m + 1]] = True
                spikes += 1
            elif clean_factor(np.exp(dl[m])) not in (None, 1):  # a leftover scale jump (Amendment 2)
                jumps.setdefault(rows[i]["ticker"], []).append(days[k[m + 1]])
                start_after[i] = max(start_after[i], k[m + 1])
    checks["one_day_spikes_dropped"] = spikes
    checks["lasting_jumps"] = jumps
    disc = ratio - 1
    disc[bad] = np.nan
    out_rng = (disc < -0.6) | (disc > 1.5)
    checks["discounts_out_of_range_days"] = int(np.nansum(out_rng))
    disc[out_rng] = np.nan

    # ---- T-bills: 13-week coupon-equivalent (yield curve 3 Mo for 2000-2001), daily accrual ----
    tb = {}
    for f in sorted(glob.glob(os.path.join(root, "treasury", "*.csv"))):
        lines = open(f).read().splitlines()
        if not lines:
            continue
        hdr = [h.strip('"') for h in lines[0].split(",")]
        col = hdr.index("13 WEEKS COUPON EQUIVALENT") if "13 WEEKS COUPON EQUIVALENT" in hdr else hdr.index("3 Mo")
        for ln in lines[1:]:
            p = ln.split(",")
            if len(p) > col and p[col]:
                tb[iso(p[0])] = float(p[col]) / 100
    tbr = np.full(T, np.nan)
    for d, v in tb.items():
        if d in di:
            tbr[di[d]] = v
    for j in range(1, T):
        if np.isnan(tbr[j]):
            tbr[j] = tbr[j - 1]
    if np.isnan(tbr[0]):
        tbr[0] = tbr[~np.isnan(tbr)][0]
    gap = np.diff(np.array([np.datetime64(d) for d in days]).astype("datetime64[D]").astype(int))
    tb_daily = np.concatenate([[0.0], tbr[:-1] * gap / 365.0])

    benches = {}
    for b in ("SPY", "AGG", "MUB"):
        a = np.full(T, np.nan)
        if bench[b] and bench[b]["px"]:
            for d, (c, v, ad) in bench[b]["px"].items():
                if d in di and ad:
                    a[di[d]] = ad
        benches[b] = a
        checks[f"bench_{b}_days"] = int(np.sum(~np.isnan(a)))

    os.makedirs(os.path.join(root, "panel"), exist_ok=True)
    np.savez_compressed(os.path.join(root, "panel", "panel.npz"), days=np.array(days), P=P, DV=DV, NAV=NAV, ANAV=ANAV,
                        DIST=DIST, YDIV=YDIV, DISC=disc, first_px=first_px, start_after=start_after,
                        tb_daily=tb_daily, SPY=benches["SPY"], AGG=benches["AGG"], MUB=benches["MUB"],
                        tickers=np.array([r["ticker"] for r in rows]), types=np.array([r["type"] for r in rows]))
    have_pre = sum(1 for i in range(N) if first_px[i] >= 0 and days[first_px[i]] < "2014-01-01")
    checks["funds_with_price_before_2014"] = have_pre
    checks["funds_with_nav"] = int(np.sum(np.any(~np.isnan(NAV), axis=1)))
    checks["funds_with_price"] = int(np.sum(first_px >= 0))
    by_year = {}
    for y in range(2000, 2027):
        j = [k for k, d in enumerate(days) if d.startswith(f"{y}-12") or (y == 2026 and d.startswith("2026-11"))]
        if j:
            by_year[y] = int(np.sum(~np.isnan(disc[:, j[-1]])))
    checks["funds_with_a_discount_at_year_end"] = by_year
    json.dump(checks, open(os.path.join(HERE, "checks.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in checks.items() if k not in ("splice_bad", "lasting_jumps")}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
