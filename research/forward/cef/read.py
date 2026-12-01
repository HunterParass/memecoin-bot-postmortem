"""CEF forward read (research/forward/REGISTER.md, section CEF): round8/cef's rule 3 on the recorder's snapshots.

The rule (round8/cef rule 3, frozen; the $2 screen on the price as traded, per round8/leads_sens): at each month's
last trading day d, among eligible US closed-end funds, buy the 10 with the most negative discount
P(d-1) / NAV(d-1) - 1, equal weight, at d's close; hold to the next month's last trading day. Eligible: price and
NAV on d-1 (NAV at most 3 trading days old), price as traded >= $2, 126+ trading days since the first price, median
daily dollar volume over the 63 trading days to d-1 >= $100,000 and trades on 50+ of them, discount -60%..+150%,
no unresolved price/NAV scale jump in the last 13 months. Costs 0.10-0.50% a side by volume plus 0.05% slippage.
Compared with the equal-weight basket of all eligible funds (same costs), the held funds' own NAV return, and
2,000 random portfolios from the same pool (same counts and replacements). Funds that stop trading earn their
last return, then T-bills (as in the source).

  python -I read.py --read 1|2|...|10        the yearly reads (1-9 interim, monitoring only; 10 final)
  python -I read.py --panel-only             build the panel and print data counts (no return computed)
Options: --snapshots DIR (default snapshots/), --raw DIR (T-bill downloads; default <scratch>/cef_read).

Copied byte for byte from research/quant/round8/cef/: core.py (engine: panel, selection, costs, simulation,
bootstrap, random portfolios), prepare.py (its clean_factor and spike_days), universe.py, net.py, universe.csv,
frozen.json. The panel is rebuilt from the snapshots the way prepare.py builds it (Yahoo's distributions drive
both the price and the NAV total return, as in its Amendment 5), with the split handling done across snapshots.
"""
import argparse
import bisect
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import core  # noqa: E402  (round8/cef's core.py, unchanged)
from prepare import clean_factor, spike_days, split_days  # noqa: E402  (round8/cef's prepare.py, unchanged)

import fwcommon as fw  # noqa: E402

FIRST_DECISION_MONTH = "2026-12"        # the first decision: the last trading day of Dec 2026
READS = {str(n): {"last_decision_month": f"{2026 + n}-12", "not_before": dt.date(2027 + n, 1, 20)}
         for n in range(1, 11)}         # read n: holding months Jan 2027 .. Dec 2026+n; read 10 is the final one
ALPHA, ALPHA_EARLY = 0.05, 0.001
PAD_FROM = dt.date(2026, 4, 1)          # placeholder days before the first snapshot (only for the 126-day age rule)
ENERGY = re.compile(r"energy|mlp|midstream|natural resources|infrastructure", re.I)   # round8/cef robust.py


def load_snapshots(folder: Path, last_month: str):
    """{month: rows} for every snapshot up to last_month + 1 (that month re-records the last decision day)."""
    y, m = int(last_month[:4]), int(last_month[5:])
    upto = f"{y + m // 12:04d}-{m % 12 + 1:02d}"
    out = {}
    for f in sorted(folder.glob("*.csv")):
        if re.fullmatch(r"\d{4}-\d{2}", f.stem) and f.stem <= upto:
            out[f.stem] = list(csv.DictReader(open(f)))
    return out


def fnum(x):
    return float(x) if x not in ("", None) else np.nan


def series(snaps):
    """Per fund: as-recorded daily values and the scale factors between snapshots.

    A day's 'own' value is the first snapshot that recorded it. Each later snapshot re-records the days before its
    month (12 calendar days); if the median ratio of its closes (or NAVs) to the earlier record on those days is a
    clean split factor (round8/cef's clean_factor, more than 1.2x), every earlier value is rescaled by it. Also kept:
    when each value and distribution was recorded (the snapshot's first meta time), for the share splits below."""
    fund = {}
    rec = {m: min([r["date"] for r in snaps[m] if r["kind"] == "meta"] or ["9999"]) for m in snaps}
    for month in sorted(snaps):
        rows = [r for r in snaps[month] if r["kind"] in ("day", "yday")]
        by_t = {}
        for r in rows:
            by_t.setdefault(r["ticker"], {})[r["date"]] = r
        for t, days in by_t.items():
            f = fund.setdefault(t, {"close": {}, "vol": {}, "nav": {}, "pscale": {}, "nscale": {}, "div": {},
                                    "split": {}, "rec": {}, "div_rec": {}})
            for col, key, sc in (("close", "close", "pscale"), ("nav", "nav", "nscale")):
                ov = [d for d, r in days.items() if d in f[key] and r[col] not in ("", None)]
                if ov:
                    rat = float(np.median([fnum(days[d][col]) / f[key][d] for d in ov]))
                    cf = clean_factor(rat)
                    if cf is not None and abs(np.log(cf)) > np.log(1.2):
                        for d in f[key]:
                            f[sc][d] = f[sc].get(d, 1.0) * cf     # later scale / as recorded
            for d, r in days.items():
                if d not in f["close"] and r["close"] not in ("", None):
                    f["close"][d] = fnum(r["close"])
                    f["rec"][d] = rec[month]
                    f["vol"][d] = fnum(r["volume"]) if r["volume"] not in ("", None) else 0.0
                if d not in f["nav"] and r.get("nav") not in ("", None):
                    f["nav"][d] = fnum(r["nav"])
        for r in snaps[month]:
            if r["kind"] in ("div", "split"):
                f = fund.setdefault(r["ticker"], {"close": {}, "vol": {}, "nav": {}, "pscale": {}, "nscale": {},
                                                  "div": {}, "split": {}, "rec": {}, "div_rec": {}})
                if r["date"] not in f[r["kind"]]:
                    f[r["kind"]][r["date"]] = fnum(r["value"])
                    if r["kind"] == "div":
                        f["div_rec"][r["date"]] = rec[month]
    return fund


def build_panel(snaps, registry, root: Path, end_day: str):
    """The daily panel core.Panel reads (prepare.py's arrays), from the snapshots. Returns (path, as-traded P, info)."""
    fund = series(snaps)
    tickers = sorted(t for t in registry if t in fund)
    real = {}
    for t in tickers:
        for d in fund[t]["close"]:
            if d <= end_day:
                real[d] = real.get(d, 0) + 1
    yr_max = {}
    for d, n in real.items():
        yr_max[d[:4]] = max(yr_max.get(d[:4], 0), n)
    real_days = sorted(d for d, n in real.items() if n >= 0.3 * yr_max[d[:4]])
    pad, x = [], PAD_FROM
    while x.isoformat() < real_days[0]:
        if x.weekday() < 5:
            pad.append(x.isoformat())
        x += dt.timedelta(days=1)
    days = pad + real_days
    di = {d: i for i, d in enumerate(days)}
    T, N = len(days), len(tickers)
    P = np.full((N, T), np.nan)
    PT = np.full((N, T), np.nan)     # as traded (as recorded in the month's own snapshot)
    DV = np.full((N, T), np.nan)
    NAV = np.full((N, T), np.nan)
    NAV_raw = np.full((N, T), np.nan)
    YRAW = np.zeros((N, T))
    first_px = np.full(N, -1)
    for i, t in enumerate(tickers):
        f = fund[t]
        for d, c in f["close"].items():
            if d in di:
                PT[i, di[d]] = c
                P[i, di[d]] = c * f["pscale"].get(d, 1.0)
                DV[i, di[d]] = c * f["vol"].get(d, 0.0)
        for d, v in f["nav"].items():
            if d in di:
                NAV_raw[i, di[d]] = v
                NAV[i, di[d]] = v * f["nscale"].get(d, 1.0)
        for sd, ratio in f["split"].items():
            if abs(np.log(ratio)) <= np.log(1.2):     # rights offerings booked as small splits: ignored (prepare.py)
                continue
            for d in f["close"]:
                if d < sd and d in di and f["rec"].get(d, "") >= sd:
                    PT[i, di[d]] *= ratio
            for d in f["div"]:
                if d < sd and f["div_rec"].get(d, "") >= sd:
                    f["div"][d] *= ratio
        for d, a in f["div"].items():
            j = bisect.bisect_left(days, d)
            if j < T and a > 0:
                YRAW[i, j] += a
        fp = registry[t].get("first_price", "")
        if fp.startswith("before") or (fp and fp <= days[0]):
            first_px[i] = 0
        elif fp:
            first_px[i] = min(bisect.bisect_left(days, fp), T - 1)
        else:   # unknown: prepare.py's rule on what the snapshots hold
            tr = (np.nan_to_num(DV[i]) > 0).astype(float)
            run = np.convolve(tr, np.ones(21), "full")[20:]
            ok = np.where((tr > 0) & (run >= 15))[0]
            first_px[i] = ok[0] if len(ok) else -1
        if first_px[i] > 0:
            P[i, :first_px[i]] = np.nan
            PT[i, :first_px[i]] = np.nan
            DV[i, :first_px[i]] = np.nan
    info = {"funds": N, "days": [days[0], days[-1], T], "placeholder_days": len(pad)}
    # glitches and one-day spikes (prepare.py, Amendment 5 (d))
    glitches = 0
    ANAV = NAV.copy()
    for i in range(N):
        k = np.where(~np.isnan(P[i]) & ~np.isnan(NAV[i]))[0]
        if len(k) >= 21:
            r = NAV[i, k] / P[i, k]
            pad_ = np.pad(np.log(r), 10, mode="edge")
            med = np.exp(np.median(np.lib.stride_tricks.sliding_window_view(pad_, 21), axis=1))
            g = ((r < 0.25) | (r > 4)) & (med > 0.5) & (med < 2)
            if g.any():
                glitches += int(g.sum())
                for S in (P, PT, NAV, NAV_raw):
                    S[i, k[g]] = np.nan
        for S in (P, NAV):
            sp = spike_days(S[i])
            glitches += len(sp)
            S[i, sp] = np.nan
            if S is P:
                PT[i, sp] = np.nan
            else:
                NAV_raw[i, sp] = np.nan
    info["glitch_days_dropped"] = glitches
    fixes = []
    for i, t in enumerate(tickers):
        ev = [(bisect.bisect_left(days, d), r) for d, r in fund[t]["split"].items()
              if abs(np.log(r)) > np.log(1.2) and bisect.bisect_left(days, d) < T]
        for name, S in (("price", P), ("nav", NAV)):
            for j, fct in split_days(S[i], ev):
                S[i, :j] *= fct
                fixes.append([t, name, days[j], round(1 / fct, 3)])
    info["split_fixes"] = fixes
    # distributions (Yahoo's, on the split-fixed scale) and the adjusted NAV (prepare.py's section-10 branch)
    DIST = np.zeros((N, T))
    for i in range(N):
        dist = np.zeros(T)
        for j in np.where(YRAW[i] > 0)[0]:
            b = j - 1
            while b >= max(0, j - 6) and np.isnan(NAV_raw[i, b]):
                b -= 1
            if b < max(0, j - 6) or b < 0:
                continue
            dist[j] = YRAW[i, j] * NAV[i, b] / NAV_raw[i, b]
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
    # scale jumps in P/NAV and bad prints (prepare.py)
    ratio = P / NAV
    bad = np.zeros((N, T), bool)
    start_after = np.full(N, -1)
    jumps = {}
    for i in range(N):
        k = np.where(~np.isnan(ratio[i]))[0]
        if len(k) < 3:
            continue
        dl = np.diff(np.log(ratio[i, k]))
        for m in np.where(np.abs(dl) > np.log(1.25))[0]:
            back = m + 1 < len(dl) and abs(dl[m + 1] + dl[m]) < np.log(1.1)
            if back:
                bad[i, k[m + 1]] = True
            elif clean_factor(np.exp(dl[m])) not in (None, 1):
                jumps.setdefault(tickers[i], []).append(days[k[m + 1]])
                start_after[i] = max(start_after[i], k[m + 1])
    info["lasting_jumps"] = jumps
    disc = ratio - 1
    disc[bad] = np.nan
    disc[(disc < -0.6) | (disc > 1.5)] = np.nan
    # T-bills (13-week coupon equivalent, daily accrual, prepare.py) and SPY (total return, Yahoo's dividends)
    years = sorted({d[:4] for d in days})
    tdir = fw.fetch_treasury(root, years)
    tb = {}
    for y in years:
        lines = (tdir / f"bills-{y}.csv").read_text().splitlines()
        if not lines:
            continue
        hdr = [h.strip('"') for h in lines[0].split(",")]
        col = hdr.index("13 WEEKS COUPON EQUIVALENT")
        for ln in lines[1:]:
            p = ln.split(",")
            if len(p) > col and p[col]:
                m_, d_, y_ = p[0].strip('"').split("/")
                tb[f"{y_}-{m_}-{d_}"] = float(p[col]) / 100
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
    spy = np.full(T, np.nan)
    if "SPY" in fund:
        f = fund["SPY"]
        lvl, last = np.nan, np.nan
        for j, d in enumerate(days):
            c = f["close"].get(d)
            if c is None:
                continue
            c *= f["pscale"].get(d, 1.0)
            lvl = 1.0 if np.isnan(last) else lvl * (c + f["div"].get(d, 0.0)) / last
            last = c
            spy[j] = lvl
    out = root / "panel"
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / "panel.npz", days=np.array(days), P=P, DV=DV, NAV=NAV, ANAV=ANAV, DIST=DIST,
                        DISC=disc, first_px=first_px, start_after=start_after, tb_daily=tb_daily, SPY=spy,
                        AGG=np.full(T, np.nan), MUB=np.full(T, np.nan), tickers=np.array(tickers),
                        types=np.array([registry[t].get("type", "equity") for t in tickers]))
    return out / "panel.npz", PT, info


def eligibility(p, PT):
    """core.Panel._monthly's eligibility with the $2 screen on the price as traded (round8/leads_sens sens_cef.py's
    eligibility(), with P x scale replaced by the as-recorded price)."""
    K = len(p.dec)
    out = np.zeros((K, p.N), bool)
    for k, d in enumerate(p.dec):
        j = d - 1
        dl = p.delta[k]
        lo = max(0, j - 62)
        dv = p.DV[:, lo:j + 1]
        with np.errstate(all="ignore"):
            med = np.nanmedian(np.where(dv > 0, dv, 0.0), axis=1)
        traded = np.sum(dv > 0, axis=1)
        px = PT[:, j]
        age = j - p.first_px
        sa = p.start_after
        out[k] = (~np.isnan(dl) & (px >= core.MIN_PRICE) & (p.first_px >= 0) & (age >= core.MIN_AGE_DAYS)
                  & (med >= core.MIN_DV) & (traded >= core.MIN_TRADED_DAYS)
                  & ~((sa >= 0) & (j < sa + core.JUMP_BAN_DAYS)))
    return out


def score(p, k0, k1, early=False, n_random=core.NRAND, drop=frozenset()):
    """Rule 3 (optionally without the funds in `drop`) against the basket, own NAV and random portfolios."""
    K = len(p.dec)
    picks = []
    for k in range(K):
        pl = np.array([i for i in core.pool(p, k) if i not in drop], dtype=int)
        picks.append(pl[np.argsort(p.delta[k, pl], kind="stable")[:core.TOPN]])
    ew = [np.array([i for i in core.sel_ew(p, k) if i not in drop], dtype=int) for k in range(K)]
    o = core.simulate(p, picks, k0, k1)
    e = core.simulate(p, ew, k0, k1)
    db, dn = o["net"] - e["net"], o["net"] - o["nav"]
    tb = p.tbm[k0:k1]
    res = {"months": k1 - k0, "first_decision": p.dec_dates[k0], "last_hold_end": p.dec_dates[k1],
           "rule": core.summary(o["net"], tb), "basket": core.summary(e["net"], tb),
           "own_nav": core.summary(o["nav"], tb), "vs_basket_a_year": float(db.mean() * 12),
           "p_basket": core.boot_p(db), "vs_nav_a_year": float(dn.mean() * 12), "p_nav": core.boot_p(dn),
           "cost_a_year": float(o["cost"].mean() * 12), "mean_count": float(o["count"].mean())}
    spy = p.bench["SPY"][k0:k1]
    if not np.isnan(spy).any():
        res["spy"] = core.summary(spy, tb)
        res["vs_spy_a_year"], res["p_spy"] = float((o["net"] - spy).mean() * 12), core.boot_p(o["net"] - spy)
    if n_random:
        pools = [np.array([i for i in core.pool(p, k) if i not in drop], dtype=int) for k in range(K)]
        rnd = core.random_null(p, picks, pools, k0, k1, n_paths=n_random)
        res["random_share"] = float((1 + np.sum(rnd >= np.mean(o["net"]))) / (len(rnd) + 1))
    a = ALPHA_EARLY if early else ALPHA
    res["alpha_used"] = a
    res["passes"] = bool(res["vs_basket_a_year"] > 0 and res["p_basket"] < a and res["vs_nav_a_year"] > 0
                         and res["p_nav"] < a and res.get("random_share", 1.0) < a)
    res["picks_last"] = [p.tickers[i] for i in picks[k1 - 1]] if k1 > k0 else []
    return res


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--read", choices=list(READS))
    g.add_argument("--panel-only", action="store_true")
    ap.add_argument("--snapshots", default=str(HERE / "snapshots"))
    ap.add_argument("--registry", default=str(HERE / "funds.csv"))
    ap.add_argument("--raw")
    ap.add_argument("--n-random", type=int, default=core.NRAND)
    a = ap.parse_args()
    if a.read:
        fw.guard("forward", READS[a.read]["not_before"], READS[a.read]["not_before"])
    registry = {r["ticker"]: r for r in csv.DictReader(open(a.registry))}
    raw = Path(a.raw) if a.raw else fw.newdir(fw.SCRATCH, "cef_read")
    if a.panel_only:
        last = max(f.stem for f in Path(a.snapshots).glob("*.csv"))
        snaps = load_snapshots(Path(a.snapshots), last)
        path, PT, info = build_panel(snaps, registry, raw, "9999")
        print(json.dumps(info, indent=1))
        return
    rd = READS[a.read]
    last = rd["last_decision_month"]
    snaps = load_snapshots(Path(a.snapshots), last)
    missing = [f"{y}-{m:02d}" for y in range(2026, int(last[:4]) + 1) for m in range(1, 13)
               if "2026-11" <= f"{y}-{m:02d}" <= last and f"{y}-{m:02d}" not in snaps]
    path, PT, info = build_panel(snaps, registry, raw, f"{last}-31")
    p = core.Panel(str(raw))
    p.elig = eligibility(p, PT)
    k0 = next(k for k, d in enumerate(p.dec_dates) if d[:7] == FIRST_DECISION_MONTH)
    k1 = next(k for k, d in enumerate(p.dec_dates) if d[:7] == last)
    res = {"read": a.read, "missing_snapshots": missing, "panel": info,
           "rule3": score(p, k0, k1, early=a.read != "10", n_random=a.n_random)}
    names = {t: registry[t]["nav_name"] + " " + registry[t]["listed_name"] for t in registry}
    drop = frozenset(i for i, t in enumerate(p.tickers) if ENERGY.search(names.get(t, "")))
    res["context_no_energy"] = score(p, k0, k1, n_random=0, drop=drop)
    res["verdict"] = "PASS" if res["rule3"]["passes"] else ("FAIL" if a.read == "10" else "no early claim")
    out = raw / f"result_read{a.read}.json"
    out.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
