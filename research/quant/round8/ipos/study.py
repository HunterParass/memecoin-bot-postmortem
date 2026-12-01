"""IPO records, the five variants' trades, their nulls and statistics (shared by nulls.py, fit.py and score.py)."""
import csv
import json
import os
from datetime import date, timedelta

import numpy as np

from common import HERE, SEED, raw
from core import Panel, Pool, boot_p, month_of, side_cost, trade_net

HOLDS = {"1m": 21, "6m": 126, "12m": 252, "36m": 756}
BLOCK = {"1m": 3, "6m": 6, "12m": 12, "36m": 12}
GRID = [0.10, 0.20, 0.30, 0.40, 0.50, 0.75, 1.00]


def ymd(i):
    i = int(i)
    return date(i // 10000, (i // 100) % 100, i % 100)


def iso_to_int(s):
    return int(s.replace("-", ""))


def screener_sectors():
    rows = json.load(open(raw("screener", "screener.json")))["data"]["rows"]
    sec, cap = {}, {}
    for r in rows:
        s = (r.get("symbol") or "").strip().upper()
        sec[s] = (r.get("sector") or "").strip()
        try:
            cap[s] = float(str(r.get("marketCap") or "").replace(",", ""))
        except ValueError:
            pass
    return sec, cap


def split_factors():
    """symbol -> list of (unix time, new/old shares) from Yahoo, for the IPOs checked (splits.jsonl)."""
    out = {}
    p = raw("yahoo_splits", "splits.jsonl")
    if os.path.exists(p):
        for x in open(p):
            d = json.loads(x)
            if d.get("code") == 200:
                out[d["symbol"]] = [(t, n / dn) for t, n, dn in d["splits"] if n > 0 and dn > 0]
    return out


REV = [2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 16, 20, 25, 30, 35, 40, 50, 60, 75, 80, 100, 150, 200, 250, 300]
FWD = [1.5, 2, 3, 4, 5, 6, 8, 10, 15, 20]


def xbrl_splits(points, day1):
    """Split events inferred from reported share counts after day 1 (amendment 6): a fall to below 0.7x between two
    reports is a reverse split (snapped to the nearest usual ratio); a rise within 6% of a usual forward ratio is a
    split; other changes are issuance. Returns (events as (unix time, new/old), number of reports used)."""
    from datetime import datetime, timezone
    d1 = f"{str(day1)[:4]}-{str(day1)[4:6]}-{str(day1)[6:]}"
    for tag in ("Ent", "Com"):
        by = {}
        for t, end, val, filed, form in points:
            if t == tag and end and val and end >= d1:
                by.setdefault(end, []).append(float(val))
        pts = sorted((e, float(np.median(v))) for e, v in by.items())
        if len(pts) >= 2:
            break
    if len(pts) < 2:
        return None, len(pts)
    ev = []
    for (e1, v1), (e2, v2) in zip(pts[:-1], pts[1:]):
        if v1 <= 0 or v2 <= 0:
            continue
        q = v2 / v1
        ts1 = datetime.fromisoformat(e1).replace(tzinfo=timezone.utc).timestamp()
        ts2 = datetime.fromisoformat(e2).replace(tzinfo=timezone.utc).timestamp()
        mid = (ts1 + ts2) / 2
        if q < 0.7:
            k = min(REV, key=lambda r: abs(np.log(r) - np.log(1 / q)))
            ev.append((mid, 1.0 / k))
        elif q > 1.6:
            k = min(FWD, key=lambda r: abs(np.log(r) - np.log(q)))
            if abs(q / k - 1) <= 0.06:
                ev.append((mid, float(k)))
    return ev, len(pts)


def xbrl_points():
    out = {}
    p = raw("xbrl", "shares.jsonl")
    if os.path.exists(p):
        for x in open(p):
            d = json.loads(x)
            out[d["symbol"]] = d["points"]
    return out


def factor_after(spl, yyyymmdd):
    """Actual price = split-adjusted price x this factor (the product of splits after the date)."""
    if not spl:
        return 1.0
    from datetime import datetime, timezone
    t = datetime.strptime(str(yyyymmdd), "%Y%m%d").replace(tzinfo=timezone.utc).timestamp() + 86400
    f = 1.0
    for ts, r in spl:
        if ts > t:
            f *= r
    return f


def nasdaq_listed():
    """Symbols listed on Nasdaq today (the screener filtered by exchange): the only ones with dividend histories."""
    rows = json.load(open(raw("screener_nasdaq", "screener.json")))["data"]["rows"]
    return {(r.get("symbol") or "").strip().upper() for r in rows}


class Study:
    def __init__(self, with_divs=True, pool="nasdaq"):
        self.P = Panel()
        if with_divs:
            self.P.load_dividends()
        else:
            self.P.divs = {}
        self.pool_rows = list(csv.DictReader(open(os.path.join(HERE, "pool.csv"))))
        # amendment 9: the null pool is the Nasdaq-listed seasoned stocks (complete dividend histories);
        # pool="all" keeps the NYSE ones too, price only (a sensitivity)
        self.nasdaq = nasdaq_listed()
        self.pool = Pool(self.P, self.pool_rows, only=self.nasdaq if pool == "nasdaq" else None)
        self.sec, self.scap = screener_sectors()
        self.splits = split_factors()
        self.xb = xbrl_points()
        self.checked = set()
        p = raw("yahoo_splits", "splits.jsonl")
        if os.path.exists(p):
            self.checked = {json.loads(x)["symbol"] for x in open(p) if json.loads(x).get("code") == 200}
        self.build()

    def build(self):
        P = self.P
        rows = list(csv.DictReader(open(os.path.join(HERE, "matched.csv"))))
        self.all_kept = rows
        ipos = []
        for r in rows:
            if r["match"] != "matched" or r["msym"] not in P.col:
                continue
            s = r["msym"]
            j = P.col[s]
            d1 = P.day(int(r["day1"]))
            if d1 >= P.T or P.cal[d1] != int(r["day1"]) or not np.isfinite(P.close[d1, j]):
                continue
            adj1 = float(P.close[d1, j])
            offer = float(r["offer"])
            ratio = adj1 / offer
            flagged = not (0.8 <= ratio <= 3.0)
            src = "not-needed"
            if flagged:
                src = "unresolved"
                if s in self.checked:
                    src = "yahoo"
                # share counts from XBRL (xbrl_splits) were tried and rejected (amendment 6): unresolved stays unknown
            f1 = factor_after(self.splits.get(s), int(r["day1"])) if src == "yahoo" else 1.0
            close1 = adj1 * f1
            pop_ok = (not flagged) or (src == "yahoo" and 0.5 <= close1 / offer <= 6.0)
            so = float(r["shares_out"]) if r["shares_out"] else np.nan
            if np.isfinite(so) and so > 0:
                # amendment 8: with an unknown split factor the day-1 price is unknown; size at the offer price
                cap1 = so * (offer if src == "unresolved" else close1)
            elif s in self.scap and self.scap[s] > 0:
                cap1 = self.scap[s] * adj1 / float(P.close[-1, j])
            else:
                cap1 = np.nan
            lock = self.lock_date(r)
            ipos.append({
                "deal_id": r["deal_id"], "sym": s, "j": j, "d1": d1, "day1": int(r["day1"]), "priced": r["priced"],
                "year": int(r["priced"][:4]), "month": int(month_of(int(r["day1"]))), "offer": offer,
                "amount": float(r["amount"] or 0), "adj1": adj1, "f1": f1, "close1": close1,
                "pop": close1 / offer - 1 if pop_ok else np.nan, "flagged": flagged, "split_src": src, "cap1": cap1,
                "open1": float(P.open1[j]) if np.isfinite(P.open1[j]) else np.nan,
                "sector": self.sec.get(s, ""), "foreign": int(r["foreign"]), "lock": lock[0], "lock_how": lock[1],
            })
        self.ipos = ipos
        # V2: the 80th percentile of offer amounts of kept IPOs priced in the previous 365 days
        kept = sorted((r["priced"], float(r["amount"] or 0)) for r in rows)
        for x in ipos:
            pd = date.fromisoformat(x["priced"])
            lo = (pd - timedelta(days=365)).isoformat()
            win = [a for p, a in kept if lo <= p < x["priced"]]
            if len(win) < 30:
                win = [a for p, a in kept if p < x["priced"]]
            x["big"] = bool(len(win) >= 10 and x["amount"] >= np.percentile(win, 80))

    @staticmethod
    def lock_date(r):
        pd = date.fromisoformat(r["priced"])
        if r["lock_exp"]:
            le = date.fromisoformat(r["lock_exp"])
            if 60 <= (le - pd).days <= 400:
                return int(le.strftime("%Y%m%d")), "nasdaq-date"
        if r["lock_days"]:
            n = int(float(r["lock_days"]))
            if 30 <= n <= 400:
                return int((pd + timedelta(days=n)).strftime("%Y%m%d")), "nasdaq-days"
        return int((pd + timedelta(days=180)).strftime("%Y%m%d")), "assumed-180"

    # ---------- trades ----------

    def ipo_cap(self, x, t):
        return x["cap1"] * float(self.P.close[t, x["j"]]) / x["adj1"]

    def null_matches(self, x, t):
        return self.pool.nearest(t, x["sector"], self.ipo_cap(x, t), exclude=(x["sym"],))

    def evaluate(self, items, mult=1.0, null=True):
        """items: list of (ipo record, entry day e, exit day x). Returns arrays of net, gross, spy, null net, how."""
        P = self.P
        spy = P.total_return("SPY")
        out = {k: [] for k in ("net", "gross", "spy", "null", "how", "e", "x", "month", "nnull")}
        for rec, e, xd in items:
            ce = self.ipo_cap(rec, e)
            cx = self.ipo_cap(rec, xd)
            # day 1's move is close against that day's open (there is no previous close)
            me = None
            if e == rec["d1"] and np.isfinite(rec["open1"]) and rec["open1"] > 0:
                me = float(P.close[e, rec["j"]]) / rec["open1"] - 1
            n, g = trade_net(P, rec["sym"], e, xd, ce, cx, move_e=me, mult=mult)
            out["net"].append(n)
            out["gross"].append(g)
            out["spy"].append(spy[xd] / spy[e] - 1)
            nn, how = np.nan, ""
            if null:
                pick, how = self.null_matches(rec, e)
                vals = []
                for i in pick:
                    ps = self.pool.sym[i]
                    capf = self.pool.scale[i]
                    v, _ = trade_net(P, ps, e, xd, capf * float(P.close[e, self.pool.j[i]]),
                                     capf * float(P.close[xd, self.pool.j[i]]), mult=mult)
                    vals.append(v)
                nn = float(np.mean(vals)) if vals else np.nan
                out["nnull"].append(len(vals))
            out["null"].append(nn)
            out["how"].append(how)
            out["e"].append(e)
            out["x"].append(xd)
            out["month"].append(int(month_of(int(P.cal[e]))))
        return {k: np.array(v) for k, v in out.items()}

    def calendar_time(self, items, mult=1.0):
        """Calendar-time version of a rule (amendment 2): each day, the equal-weight average daily return of all open
        positions (costs on their first and last day), of their matched null stocks, and SPY; days with no position
        count as 0 for all three. Returns monthly compounded series (months with at least one open position)."""
        P = self.P
        spy = P.total_return("SPY")
        T = P.T
        sr, nr, cnt = np.zeros(T), np.zeros(T), np.zeros(T)
        for rec, e, x in items:
            tr = P.total_return(rec["sym"])
            r = tr[e + 1:x + 1] / tr[e:x]
            r = np.where(np.isfinite(r), r, 1.0)
            me = None
            if e == rec["d1"] and np.isfinite(rec["open1"]) and rec["open1"] > 0:
                me = float(P.close[e, rec["j"]]) / rec["open1"] - 1
            r[0] *= 1 - float(side_cost(self.ipo_cap(rec, e), P.move(rec["sym"], e) if me is None else me, mult))
            r[-1] *= 1 - float(side_cost(self.ipo_cap(rec, x), P.move(rec["sym"], x), mult))
            pick, _ = self.null_matches(rec, e)
            if not pick:
                continue
            nv = np.zeros(x - e)
            for i in pick:
                ps, jj, capf = self.pool.sym[i], self.pool.j[i], self.pool.scale[i]
                q = P.total_return(ps)
                g = q[e + 1:x + 1] / q[e:x]
                g = np.where(np.isfinite(g), g, 1.0)
                g[0] *= 1 - float(side_cost(capf * float(P.close[e, jj]), P.move(ps, e), mult))
                g[-1] *= 1 - float(side_cost(capf * float(P.close[x, jj]), P.move(ps, x), mult))
                nv += g - 1
            sr[e + 1:x + 1] += r - 1
            nr[e + 1:x + 1] += nv / len(pick)
            cnt[e + 1:x + 1] += 1
        on = cnt > 0
        d_p = np.where(on, sr / np.maximum(cnt, 1), 0.0)
        d_n = np.where(on, nr / np.maximum(cnt, 1), 0.0)
        d_s = np.where(on, np.r_[0.0, spy[1:] / spy[:-1] - 1], 0.0)
        mon = month_of(P.cal)
        out = {"month": [], "port": [], "null": [], "spy": []}
        for m in np.unique(mon[on]):
            k = (mon == m)
            out["month"].append(int(m))
            out["port"].append(float(np.prod(1 + d_p[k]) - 1))
            out["null"].append(float(np.prod(1 + d_n[k]) - 1))
            out["spy"].append(float(np.prod(1 + d_s[k]) - 1))
        return {k: np.array(v) for k, v in out.items()}

    def entries_day1(self, sel, H):
        T = self.P.T
        return [(x, x["d1"], x["d1"] + H) for x in sel if x["d1"] + H <= T - 1]

    def entries_lock(self, sel, H=126, k=2):
        T = self.P.T
        out = []
        for x in sel:
            d0 = self.P.day(x["lock"])
            e = d0 + k
            if e > x["d1"] and e + H <= T - 1:
                out.append((x, e, e + H))
        return out


def stats(res, lo, hi, block, seed=SEED, B=10000):
    """Mean net return, excess over SPY and over the null, each with its block-bootstrap P."""
    rng = np.random.default_rng(seed)
    n = len(res["net"])
    if n == 0:
        return {"n": 0}
    xs = res["net"] - res["spy"]
    xn = res["net"] - res["null"]
    ms, ps, s5, s95 = boot_p(res["month"], xs, lo, hi, rng, B=B, block=block)
    mn, pn, n5, n95 = boot_p(res["month"], xn, lo, hi, np.random.default_rng(seed + 1), B=B, block=block)
    return {"n": int(n), "mean_net": float(np.mean(res["net"])), "median_net": float(np.median(res["net"])),
            "mean_spy": float(np.mean(res["spy"])), "mean_null": float(np.nanmean(res["null"])),
            "share_beat_spy": float(np.mean(res["net"] > res["spy"])),
            "share_beat_null": float(np.nanmean(np.where(np.isfinite(res["null"]), res["net"] > res["null"], np.nan))),
            "ex_spy": ms, "p_spy": ps, "ex_spy_5_95": [s5, s95],
            "ex_null": mn, "p_null": pn, "ex_null_5_95": [n5, n95],
            "null_whole_pool": int(np.sum(res["how"] == "whole-pool")),
            "null_missing": int(np.sum(~np.isfinite(res["null"])))}


def ct_stats(ct, seed=SEED, B=10000):
    """Calendar-time test (amendment 2): mean monthly excess over SPY and over the null, 3-month blocks."""
    if len(ct["month"]) == 0:
        return {"months": 0}
    lo, hi = int(ct["month"].min()), int(ct["month"].max())
    ms, ps, _, _ = boot_p(ct["month"], ct["port"] - ct["spy"], lo, hi, np.random.default_rng(seed), B=B, block=3)
    mn, pn, _, _ = boot_p(ct["month"], ct["port"] - ct["null"], lo, hi, np.random.default_rng(seed + 1), B=B,
                          block=3)
    return {"months": int(len(ct["month"])), "mean_monthly_port": float(ct["port"].mean()),
            "mean_monthly_ex_spy": ms, "p_spy": ps, "mean_monthly_ex_null": mn, "p_null": pn}


__all__ =["Study", "stats", "HOLDS", "BLOCK", "GRID", "side_cost", "iso_to_int", "ymd"]
