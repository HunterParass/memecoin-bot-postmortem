"""Assemble the daily panel (prices, dividends, splits, dollar volume, NAVs on one share basis) and run the data checks.

Usage: python -I prepare.py <scratch-root>
Writes <root>/panel/panel.npz, <root>/panel/reports.json and checks.json here. No strategy, basket or holding-period
return is computed; the checks look at data consistency only.
"""
import csv
import datetime as dt
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import navs as navmod  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
START = "2018-01-02"


def num(x):
    try:
        return float(str(x).replace("$", "").replace(",", ""))
    except ValueError:
        return np.nan


def iso(mdy):
    m, d, y = mdy.split("/")
    return f"{y}-{m}-{d}"


def load_nasdaq(root, t):
    p = os.path.join(root, "nasdaq_price", t + ".json")
    if not os.path.exists(p):
        return {}
    d = json.load(open(p)).get("data") or {}
    rows = ((d.get("tradesTable") or {}).get("rows")) or []
    out = {}
    for r in rows:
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
        return None
    r = res[0]
    off = r["meta"].get("gmtoffset", -18000)

    def day(ts):
        return dt.datetime.fromtimestamp(ts + off, dt.timezone.utc).strftime("%Y-%m-%d")

    q = r["indicators"]["quote"][0]
    adj = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    px = {}
    for i, ts in enumerate(r.get("timestamp") or []):
        c = q["close"][i]
        if c is not None and c > 0:
            px[day(ts)] = (c, q["volume"][i] or 0.0, adj[i] if adj else None)
    ev = r.get("events") or {}
    div = {}
    for e in (ev.get("dividends") or {}).values():
        div[day(e["date"])] = div.get(day(e["date"]), 0.0) + float(e["amount"])
    spl = sorted((day(e["date"]), float(e["numerator"]), float(e["denominator"]))
                 for e in (ev.get("splits") or {}).values())
    return {"px": px, "div": div, "split": spl, "name": r["meta"].get("longName") or r["meta"].get("shortName") or ""}


def main(root):
    uni = list(csv.DictReader(open(os.path.join(HERE, "universe.csv"))))
    checks = {"members": len(uni)}
    spy = load_yahoo(root, "SPY")
    nq = {r["ticker"]: load_nasdaq(root, r["ticker"]) for r in uni}
    last_dates = sorted(max(v) for v in nq.values() if v)
    data_end = last_dates[len(last_dates) // 2]          # the usual last Nasdaq day
    days = sorted(d for d in spy["px"] if START <= d <= data_end)
    T, N = len(days), len(uni)
    di = {d: j for j, d in enumerate(days)}
    checks["days"] = [days[0], days[-1], T]
    P = np.full((N, T), np.nan)
    DV = np.zeros((N, T))
    DIV = np.zeros((N, T))
    SF = np.ones((N, T))
    mfrom = np.full(N, T, dtype=int)
    mto = np.full(N, T, dtype=int)
    src, disagree, names = {}, {}, {}
    split_list = {}
    for i, r in enumerate(uni):
        t = r["ticker"]
        yh = None
        for tt in [t] + r["old_tickers"].split():
            y = load_yahoo(root, tt)
            if y and y["px"]:
                if yh is None:
                    yh = y
                else:  # an older ticker's history fills days before the current one starts
                    first = min(yh["px"])
                    yh["px"].update({d: v for d, v in y["px"].items() if d < first})
                    yh["div"].update({d: v for d, v in y["div"].items() if d < first})
        names[t] = yh["name"] if yh else ""
        n = nq.get(t) or {}
        use_yahoo_close = False
        if n and yh:
            common = [d for d in n if d in yh["px"] and d >= START]
            if common:
                ratio = np.median([n[d][0] / yh["px"][d][0] for d in common])
                disagree[t] = round(float(ratio - 1), 4)
                use_yahoo_close = abs(ratio - 1) > 0.01
        for d, j in di.items():
            if n and d in n and not use_yahoo_close:
                c, v = n[d]
                P[i, j], DV[i, j] = c, c * v
            elif yh and d in yh["px"]:
                c, v, _ = yh["px"][d]
                P[i, j], DV[i, j] = c, c * v
        src[t] = "yahoo" if (use_yahoo_close or not n) else "nasdaq"
        if yh:
            for d, a in yh["div"].items():
                j = np.searchsorted(days, d)
                if days[0] <= d and j < T:
                    DIV[i, j] += a
        # splits Yahoo does not list (before its history starts), found from the NAV filings: frozen.json
        extra = [tuple(x[:3]) for x in json.load(open(os.path.join(HERE, "frozen.json")))["extra_splits"].get(t, [])]
        split_list[t] = sorted((yh["split"] if yh else []) + extra)
        if yh or extra:
            for d, num_, den in split_list[t]:
                SF[i, np.array(days) < d] *= num_ / den      # adjusted price -> as traded before the split
        # regular trading starts on the first day from which it trades on at least 50 of the next 63 days
        # (Nasdaq shows placeholder prices without volume before some listings, e.g. MSIF in 2023 - 2024)
        trd = (~np.isnan(P[i]) & (DV[i] > 0)).astype(int)
        run = np.convolve(trd, np.ones(63, int), "full")[62:62 + T]   # days traded in [j, j + 63)
        start = np.nonzero((run >= 50) & (trd > 0))[0]
        if len(start) and start[0] > 0 and np.any(~np.isnan(P[i, :start[0]])):
            checks.setdefault("trimmed_before_regular_trading", {})[t] = [days[int(np.nonzero(~np.isnan(P[i]))[0][0])],
                                                                         days[start[0]]]
            P[i, :start[0]] = np.nan
            DV[i, :start[0]] = 0.0
        has = np.nonzero(~np.isnan(P[i]))[0]
        if len(has):   # a member from its first price, or from becoming a BDC if that came later
            mfrom[i] = max(has[0], int(np.searchsorted(days, r["bdc_from"])) if r["bdc_from"] else 0)
        if r["n54c"]:
            mto[i] = int(np.searchsorted(days, r["n54c"]))
    checks["price_source"] = src
    checks["nasdaq_vs_yahoo_median_ratio_minus_1"] = disagree
    checks["yahoo_names"] = names
    checks["splits"] = {t: s for t, s in split_list.items() if s}
    checks["no_price"] = [r["ticker"] for i, r in enumerate(uni) if mfrom[i] >= T]
    checks["no_dividends"] = [r["ticker"] for i, r in enumerate(uni) if mfrom[i] < T and DIV[i].sum() == 0]

    # ---- NAVs on today's share basis, and every 10-Q / 10-K report date (for "the latest report") ----
    pts = list(csv.DictReader(open(os.path.join(HERE, "nav_points.csv"))))
    reports, navs_out, basis_mismatch = {}, {}, []
    for r in uni:
        c = r["cik"]
        rmap = navmod.report_map(root, c)
        reports[c] = sorted([e, v[0]] for e, v in rmap.items())
        sp = split_list.get(r["ticker"], [])

        def basis(after):
            f = 1.0
            for d, num_, den in sp:
                if d > after:
                    f *= den / num_
            return f
        rows = []
        for p in pts:
            if p["cik"] != c:
                continue
            # The NAV as first published (later restatements are ignored), on today's share basis. Its basis is
            # the period end's unless the company restated it for a split made before that first filing; the
            # latest filing (restated for every earlier split) decides which.
            e = p["period_end"]
            v_first = float(p["nav_first"])
            ref = float(p["nav"]) * basis(p["nav_filed"])
            cands = [v_first * basis(e), v_first * basis(p["nav_first_filed"])]
            v = min(cands, key=lambda x: abs(np.log(x / ref)))
            if abs(v / ref - 1) > 0.02:
                basis_mismatch.append([r["ticker"], e, round(v, 4), round(ref, 4)])
            # the matching report's period end (NAV dates can differ from report dates by up to 3 days)
            m = [x for x, _ in reports[c] if abs((dt.date.fromisoformat(x) - dt.date.fromisoformat(e)).days) <= 3]
            rows.append([m[0] if m else e, v, p["published"], p["kind"]])
        navs_out[c] = sorted(rows)
    checks["nav_points"] = sum(len(v) for v in navs_out.values())
    checks["nav_first_published_vs_latest_restated_over_2pct"] = basis_mismatch
    checks["members_without_nav"] = [r["ticker"] for r in uni if not navs_out.get(r["cik"])]

    # ---- T-bills (13-week coupon equivalent, daily accrual) and SPY ----
    tb = {}
    for f in sorted(glob.glob(os.path.join(root, "treasury", "*.csv"))):
        lines = open(f).read().splitlines()
        if not lines:
            continue
        hdr = [h.strip('"') for h in lines[0].split(",")]
        col = hdr.index("13 WEEKS COUPON EQUIVALENT")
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
    spy_adj = np.array([spy["px"][d][2] for d in days], float)

    os.makedirs(os.path.join(root, "panel"), exist_ok=True)
    np.savez_compressed(os.path.join(root, "panel", "panel.npz"), days=np.array(days),
                        tickers=np.array([r["ticker"] for r in uni]), ciks=np.array([r["cik"] for r in uni]),
                        fyend=np.array([r["fy_end"] for r in uni]),
                        P=P, DV=DV, DIV=DIV, SF=SF, member_from=mfrom, member_to=mto, tb_daily=tb_daily, SPY=spy_adj)
    json.dump({"reports": reports, "navs": navs_out}, open(os.path.join(root, "panel", "reports.json"), "w"))
    json.dump(checks, open(os.path.join(HERE, "checks.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in checks.items() if k not in ("yahoo_names", "price_source")}, indent=1)[:3000])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
