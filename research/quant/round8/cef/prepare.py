"""Assemble the daily panel (prices, NAVs, distributions, dollar volume) and run the data checks (PLAN.md 2-3).

Usage: python -I prepare.py <scratch-root>
Writes <root>/panel/panel.npz (daily arrays, funds x days) and checks.json here. No strategy return is computed;
the checks look at data consistency only (series spans, scale jumps, distribution matches, NAV dating).
"""
import bisect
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
    # Amendment 5: undo Yahoo's split adjustments (it also books rights offerings as small "splits"), giving prices
    # as traded, like Nasdaq's NAVs; real splits are then put on one scale for price and NAV together later
    for s, f in spl.items():
        for d in px:
            if d < s:
                c, v, a = px[d]
                px[d] = (c * f, v / f, a)
        for d in div:
            if d < s:
                div[d] *= f
    return {"px": px, "div": div, "split": spl}


def clean_factor(r, tol=0.02):
    """The split factor r is close to (1, k or 1/k), else None."""
    for k in [1] + SPLITS:
        for f in (k, 1 / k):
            if abs(r / f - 1) < tol:
                return float(f)
    return None


def split_days(s, events):
    """[(day index, factor to apply before it)]: for each share split Yahoo lists (events: [(day index, ratio)],
    ratio = new shares per old share), the day within 5 trading days of it where series s jumps (from the last
    valid value) by about 1/ratio (within 10%: the market also moves that day). A series already adjusted for the
    split shows no such jump and is left alone. Crash days are never taken for splits (Amendment 5)."""
    out = []
    k = np.where(~np.isnan(s))[0]
    if len(k) < 2:
        return out
    x = s[k[1:]] / s[k[:-1]]
    for je, ratio in events:
        target = 1.0 / ratio
        best = None
        for m in np.where((k[1:] >= je - 5) & (k[1:] <= je + 5))[0]:
            err = abs(x[m] / target - 1)
            if err < 0.10 and (best is None or err < best[0]):
                best = (err, m)
        if best:
            out.append((k[best[1] + 1], target))
    return out


def spike_days(v):
    """Indices of one-day spikes in v: a value more than 40% away from both valid neighbours, on the same side,
    while the neighbours agree within 10% (a bad print, not a market move)."""
    k = np.where(~np.isnan(v))[0]
    if len(k) < 3:
        return np.array([], int)
    a, b, c = v[k[:-2]], v[k[1:-1]], v[k[2:]]
    l1, l2 = np.log(b / a), np.log(b / c)
    m = (np.abs(l1) > np.log(1.4)) & (np.abs(l2) > np.log(1.4)) & (np.sign(l1) == np.sign(l2)) & \
        (np.abs(np.log(a / c)) < np.log(1.1))
    return k[1:-1][m]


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
    YRAW = np.zeros((N, T))          # Yahoo's dividends as paid, on the next calendar day (section 10 fallback)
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
        if yah[t]:
            for d, a in yah[t]["div"].items():
                j = bisect.bisect_left(days, d)
                if j < T and a > 0:
                    YRAW[i, j] += a
        for d, (c, v) in prices[t].items():
            if d >= NASDAQ_START and d in di:
                P[i, di[d]] = c
                DV[i, di[d]] = c * v
        for d, (c, a) in navs[t].items():
            if d in di:
                NAV[i, di[d]] = c
                ANAV[i, di[d]] = a
        # first price = the first traded day that starts regular trading (15 of the next 21 days traded): Nasdaq
        # shows placeholder prices with no volume for some funds before they listed (e.g. FSSL from 2016)
        tr = (DV[i] > 0).astype(float)
        run = np.convolve(tr, np.ones(21), "full")[20:]  # traded days among j .. j+20
        ok = np.where((tr > 0) & (run >= 15))[0]
        if len(ok):
            first_px[i] = ok[0]
            P[i, :ok[0]] = np.nan
            DV[i, :ok[0]] = np.nan
    # ---- glitches (Amendment 5): a day whose NAV / price is below 1/4 or above 4 while the ratio around it (median
    # of the 21 nearest days with both) is normal (1/2 to 2) is a bad value (e.g. ETV's NAV shown as $0.01 for days):
    # price and NAV are both dropped that day. Lasting scale gaps (splits) are left to the split fix below.
    glitches = 0
    for i in range(N):
        k = np.where(~np.isnan(P[i]) & ~np.isnan(NAV[i]))[0]
        if len(k) < 21:
            continue
        r = NAV[i, k] / P[i, k]
        lr = np.log(r)
        pad = np.pad(lr, 10, mode="edge")
        med = np.exp(np.median(np.lib.stride_tricks.sliding_window_view(pad, 21), axis=1))
        g = ((r < 0.25) | (r > 4)) & (med > 0.5) & (med < 2)
        if g.any():
            glitches += int(g.sum())
            P[i, k[g]] = np.nan
            NAV[i, k[g]] = np.nan
            ANAV[i, k[g]] = np.nan
        # one-day spikes in any single series (bad prints that come straight back)
        for S in (P, NAV, ANAV):
            sp = spike_days(S[i])
            glitches += len(sp)
            S[i, sp] = np.nan
    checks["glitch_days_dropped"] = glitches
    NAV_raw = NAV.copy()             # as published, before split fixes (Yahoo's dividends are on this scale)
    # ---- splits: each series is put back on one scale at the share splits Yahoo lists (Amendments 2 and 5) ----
    fixes = []
    for i in range(N):
        y = yah[rows[i]["ticker"]]
        ev = []
        for d, ratio in (y["split"].items() if y else []):
            j = bisect.bisect_left(days, d)
            if j < T and abs(np.log(ratio)) > np.log(1.2):
                ev.append((j, ratio))
        for name, S in (("price", P), ("nav", NAV), ("adjnav", ANAV)):
            for j, f in split_days(S[i], ev):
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
    checks["dist_over_25pct_nav_derived"] = len(big)
    # ---- PLAN.md section 10: under 90% matched, so Yahoo's dividends drive both the price and the NAV return.
    # Each amount paid is put on the fixed (split-safe) scale with that day's split factor.
    if tot and match / tot < 0.90:
        src = {"yahoo": 0, "nav-derived (no Yahoo dividends)": 0}
        big = []
        for i in range(N):
            jj = np.where(YRAW[i] > 0)[0]
            if len(jj) == 0:
                src["nav-derived (no Yahoo dividends)"] += 1
                continue
            src["yahoo"] += 1
            dist = np.zeros(T)
            for j in jj:
                b = j - 1
                while b >= max(0, j - 6) and np.isnan(NAV_raw[i, b]):
                    b -= 1
                if b < max(0, j - 6) or b < 0:
                    continue
                # the split scale on that day (fixed / as published) turns the amount paid into the fixed scale;
                # a ratio, so a one-day NAV glitch does not inflate it
                dist[j] = YRAW[i, j] * NAV[i, b] / NAV_raw[i, b]
                y = dist[j] / np.nanmedian(NAV[i, max(0, b - 10):b + 1])
                if y > 0.25:
                    big.append([rows[i]["ticker"], days[j], round(float(y), 3)])
            DIST[i] = dist
            k = np.where(~np.isnan(NAV[i]))[0]
            an = np.full(T, np.nan)
            if len(k):
                an[k[0]] = NAV[i, k[0]]
                cum = np.cumsum(dist)
                for m in range(1, len(k)):
                    a, b2 = k[m - 1], k[m]
                    an[b2] = an[a] * (NAV[i, b2] + cum[b2] - cum[a]) / NAV[i, a]
            ANAV[i] = an
        checks["distribution_source"] = src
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
