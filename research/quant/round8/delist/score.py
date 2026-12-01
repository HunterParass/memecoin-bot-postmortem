"""Score the five frozen rules, the paths, the nulls and the reported-only grid, as fixed in PLAN.md.

  --stage fit   only events of the fit period (2019-01-01 - 2023-11-30) are read and scored -> results_fit.json
  --stage all   fit and holdout (2023-12-01 - 2026-10-31), the verdicts -> results.json, events_scored.csv

Usage: python -I score.py --stage fit --store <scratch>/store --misc <scratch>/store_misc
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import os
from collections import defaultdict

import numpy as np

DAY, HOUR = 86400, 3600
K = 5
ALPHA = 0.05 / K
FEE = {"spot": 0.0010, "perp": 0.0005}
FALLBACK_FUND_DAY = -0.003  # charged to a short with no usable funding record (PLAN.md)
LIQ = 0.90  # a rise of +90% against a 1x short liquidates it
DEEP_USD = 200_000  # the depth check: the venue's daily US$ volume in the week before T
N_NULL, N_BOOT = 50, 20000
VARIANTS = {
    "V1": "D: short the perpetual at T + 1 h, cover at the delisting time",
    "V2": "D: short the perpetual at the next day's close, cover at the delisting time",
    "V3": "M+: short the perpetual at T + 1 h, hold 30 days",
    "V4": "M-: buy spot at T + 1 h, hold 30 days",
    "V5": "D holder: sell spot at T + 1 h instead of in the last hour before delisting (loss avoided)",
}


def slip_tier(usd_day):
    if not np.isfinite(usd_day):
        return 0.005
    return 0.0005 if usd_day >= 1e8 else 0.0010 if usd_day >= 1e7 else 0.0020 if usd_day >= 1e6 else 0.0050


class Bars:
    def __init__(self, z, prefix):
        self.ok = f"{prefix}_t" in z
        if not self.ok:
            return
        self.t = z[f"{prefix}_t"]
        self.o, self.h, self.c = z[f"{prefix}_o"], z[f"{prefix}_h"], z[f"{prefix}_c"]
        self.lo = z[f"{prefix}_l"] if f"{prefix}_l" in z else self.c
        self.v = z[f"{prefix}_v"] if f"{prefix}_v" in z else np.full(len(self.t), np.nan)
        self.n = z[f"{prefix}_n"] if f"{prefix}_n" in z else np.ones(len(self.t), np.int64)
        m = self.n > 0
        self.t, self.o, self.h, self.c, self.v = self.t[m], self.o[m], self.h[m], self.c[m], self.v[m]
        self.lo = self.lo[m]
        self.ok = len(self.t) > 0

    def fill(self, t, width, within):
        """Open of the first bar starting at or after t (rounded up to the bar) within `within` s; else None."""
        if not self.ok:
            return None, None
        start = -(-int(t) // width) * width
        i = np.searchsorted(self.t, start)
        if i < len(self.t) and self.t[i] <= t + within:
            return float(self.o[i]), int(self.t[i])
        return None, None

    def last_before(self, t):
        if not self.ok:
            return None
        i = np.searchsorted(self.t, t) - 1
        return float(self.c[i]) if i >= 0 else None

    def first(self):
        return int(self.t[0]) if self.ok else None

    def last(self):
        return int(self.t[-1]) if self.ok else None

    def usd_day(self, t0, t1):
        if not self.ok:
            return np.nan
        m = (self.t >= t0) & (self.t < t1)
        return float(np.sum(self.v[m])) / ((t1 - t0) / DAY)

    def min_low(self, t0, t1):
        if not self.ok:
            return np.nan
        m = (self.t >= t0) & (self.t < t1)
        return float(np.min(self.lo[m])) if m.any() else np.nan

    def max_high(self, t0, t1):
        if not self.ok:
            return np.nan
        m = (self.t >= t0) & (self.t < t1)
        return float(np.max(self.h[m])) if m.any() else np.nan


def load(store, eid):
    p = os.path.join(store, eid + ".npz")
    if not os.path.exists(p):
        return None
    z = dict(np.load(p, allow_pickle=False))
    return z


class Tbill:
    def __init__(self, path):
        self.d, self.r = [], []
        for row in csv.DictReader(open(path, encoding="utf-8")):
            self.d.append(int(dt.datetime.fromisoformat(row["date"]).replace(tzinfo=dt.timezone.utc).timestamp()))
            self.r.append(float(row["rate"]) / 100)
        o = np.argsort(self.d)
        self.d, self.r = np.array(self.d)[o], np.array(self.r)[o]

    def ret(self, t0, t1):
        i = max(np.searchsorted(self.d, t0) - 1, 0)
        return self.r[i] * (t1 - t0) / (365 * DAY)


def same_token(h1, H, t):
    """The perpetual's price 24 h before t is within x0.8 - x1.25 of the home spot price (or of 1000x it, for the
    '1000X' contracts): otherwise the ticker is another token."""
    a, b = h1.last_before(t - DAY), H.last_before(t - DAY)
    if not a or not b:
        return False
    r = a / b
    return 0.8 <= r <= 1.25 or 0.8 <= r / 1000 <= 1.25


def short_venue(z, t, H=None):
    """The first perpetual venue with a trade in the 10 minutes after t, data 24 h before it, and the same token."""
    for v in ("bn", "bb", "gt"):
        m1, h1 = Bars(z, v + "1m"), Bars(z, v + "1h")
        if not (m1.ok and h1.ok):
            continue
        p, _ = m1.fill(t, 60, 600)
        if p is None:
            p, _ = h1.fill(t, HOUR, 600) if t > (m1.last() or 0) else (None, None)
        if p is not None and h1.first() <= t - DAY and (H is None or same_token(h1, H, t)):
            return v, m1, h1, p
    return None, None, None, None


def funding_received(z, venue, h1, t0, t1, p_in):
    """Sum of funding rates over (t0, t1] times p(t)/p_in; with the coverage rule of PLAN.md."""
    srcs = {"bn": ["bn_fund", "gt_fund"], "bb": ["bn_fund", "gt_fund"], "gt": ["gt_fund", "bn_fund"]}[venue]
    hold_days = (t1 - t0) / DAY
    slots = max(int(np.ceil((t1 - t0) / (8 * HOUR))), 1)
    for s in srcs:
        if s not in z or not len(z[s]):
            continue
        f = z[s]
        m = (f[:, 0] > t0) & (f[:, 0] <= t1)
        if not m.any():
            continue
        tt, rr = f[m, 0], f[m, 1]
        covered = len(set(((tt - t0) // (8 * HOUR)).astype(int)))
        cov = covered / slots
        if cov < 1 / 3:
            continue
        px = np.array([h1.last_before(x + 1) or p_in for x in tt])
        return float(np.sum(rr * px / p_in)) / min(cov, 1.0), s, cov
    return FALLBACK_FUND_DAY * hold_days, "fallback", 0.0


def short_trade(z, e, t_in, t_exit_plan, d_event):
    """A short on the perpetual: dict with net etc., or a dict with 'status' saying why there is none."""
    T = int(e["t_ms"]) // 1000
    venue, m1, h1, p_in = short_venue(z, t_in, Bars(z, "H"))
    if venue is None:
        return dict(status="not_tradeable")
    usd = h1.usd_day(T - 8 * DAY, T - DAY)
    s = slip_tier(usd) * (2 if d_event else 1)
    c_in = c_out = FEE["perp"] + s
    last = h1.last()
    forced = last < t_exit_plan - HOUR
    if forced:
        p_out, t_out, stale = float(h1.c[-1]), last + HOUR, False
    else:
        p_out, t_o = h1.fill(t_exit_plan, HOUR, 6 * HOUR)
        stale = p_out is None
        if stale:
            p_out = h1.last_before(t_exit_plan)
        t_out = t_exit_plan
    hour0 = -(-t_in // HOUR) * HOUR
    hi = np.nanmax([m1.max_high(t_in, hour0), h1.max_high(hour0, t_out)])
    mae = hi / p_in - 1 if np.isfinite(hi) else 0.0
    fund, fsrc, cov = funding_received(z, venue, h1, t_in, t_out, p_in)
    gross = -(p_out / p_in - 1)
    net = (p_in * (1 - c_in) - p_out * (1 + c_out)) / p_in + fund
    liq = mae >= LIQ
    if liq:
        net = -1.0
    return dict(status="ok", venue=venue, t_in=t_in, t_out=t_out, p_in=p_in, p_out=p_out, gross=gross, net=net,
                cost=c_in + c_out, fund=fund, fund_src=fsrc, mae=mae, liq=liq, forced=forced, stale=stale,
                usd_day=usd, slip=s, hold_days=(t_out - t_in) / DAY)


def null_draws(H, e, hold, other_events, kind, c_in, c_out, tb=None, n=N_NULL):
    """Random-day trades on the home series: n entries in [T - 180 d, T - 10 d - hold] (seed 7 + event hash)."""
    T = int(e["t_ms"]) // 1000
    lo, hi = T - 180 * DAY, T - 10 * DAY - hold
    if hi <= lo or not H.ok:
        return []
    rng = np.random.default_rng(7 + int(hashlib.md5(e["event_id"].encode()).hexdigest()[:8], 16))
    out, tries = [], 0
    while len(out) < n and tries < 10 * n:
        tries += 1
        t0 = int(rng.uniform(lo, hi))
        if any(0 <= t0 - x <= 30 * DAY for x in other_events):
            continue
        p_in, _ = H.fill(t0, HOUR, 6 * HOUR)
        p_out, _ = H.fill(t0 + hold, HOUR, 6 * HOUR)
        if p_in is None or p_out is None:
            continue
        if kind == "short":
            out.append((p_in * (1 - c_in) - p_out * (1 + c_out)) / p_in)
        elif kind == "long":
            out.append(p_out * (1 - c_out) / (p_in * (1 + c_in)) - 1)
        else:  # holder: sell now vs sell at the end of the hold
            out.append(1 - p_out / (p_in * (1 + tb.ret(t0, t0 + hold))))
    return out


def next_day_close(T):
    d = dt.datetime.fromtimestamp(T, dt.timezone.utc).date() + dt.timedelta(days=2)
    return int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp())


def boot_p(values, months, seed=7, n=N_BOOT):
    """Block bootstrap over calendar months: share of resampled means <= 0."""
    v, mo = np.asarray(values, float), np.asarray(months)
    keys = sorted(set(mo))
    idx = {k: np.nonzero(mo == k)[0] for k in keys}
    sums = np.array([v[idx[k]].sum() for k in keys])
    cnts = np.array([len(idx[k]) for k in keys])
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(keys), size=(n, len(keys)))
    means = sums[pick].sum(1) / cnts[pick].sum(1)
    return (np.sum(means <= 0) + 1) / (n + 1), float(np.percentile(means, 5)), float(np.percentile(means, 95))


def null_p(obs_mean, nulls, seed=7, n=N_BOOT):
    """Uncentred position: share of random-day portfolios (one draw per event) with a mean >= the observed mean."""
    rng = np.random.default_rng(seed)
    means = np.zeros(n)
    for nl in nulls:
        a = np.asarray(nl)
        means += a[rng.integers(0, len(a), size=n)]
    means /= len(nulls)
    return (np.sum(means >= obs_mean) + 1) / (n + 1), float(np.mean(means))


def summarize(rows, key="net"):
    v = np.array([r[key] for r in rows], float)
    if not len(v):
        return dict(n=0)
    out = dict(n=len(v), mean=float(v.mean()), median=float(np.median(v)), win=float(np.mean(v > 0)),
               worst=float(v.min()), best=float(v.max()))
    if len(v) >= 2:
        out["mean_wo_best"] = float(np.sort(v)[:-1].mean())
    return out


def score_variant(name, rows, tb):
    """rows: dicts with net, null (list), month, hold_days, t_in. Returns the summary and the verdict parts."""
    s = summarize(rows)
    if not s["n"]:
        return s
    s["p_boot"], s["boot_lo5"], s["boot_hi95"] = boot_p([r["net"] for r in rows], [r["month"] for r in rows])
    withnull = [r for r in rows if len(r["null"]) >= 10]
    s["n_with_null"] = len(withnull)
    if withnull:
        obs = float(np.mean([r["net"] for r in withnull]))
        s["p_null"], s["null_mean"] = null_p(obs, [r["null"] for r in withnull])
        s["lift_mean"] = float(np.mean([r["net"] - np.mean(r["null"]) for r in withnull]))
    s["hold_days_mean"] = float(np.mean([r["hold_days"] for r in rows]))
    s["tbill_mean"] = float(np.mean([tb.ret(r["t_in"], r["t_in"] + r["hold_days"] * DAY) for r in rows]))
    return s


def verdict(h, f):
    """The bar of PLAN.md on the holdout summary h and the fit summary f."""
    why = []
    if h.get("n", 0) < 20:
        why.append(f"only {h.get('n', 0)} trades (< 20)")
    if h.get("n", 0) == 0:
        return "no", why
    if h["mean"] <= 0:
        why.append("mean net <= 0")
    if h.get("p_boot", 1) >= ALPHA:
        why.append(f"P_boot {h.get('p_boot'):.4f} >= {ALPHA}")
    if h.get("p_null", 1) >= ALPHA or h.get("lift_mean", -1) <= 0:
        why.append(f"vs random days: P_null {h.get('p_null', float('nan')):.4f}, lift {h.get('lift_mean', 0):+.4f}")
    if h["mean"] <= h.get("tbill_mean", 0):
        why.append("does not beat T-bills over the hold")
    if h.get("mean_wo_best", -1) <= 0:
        why.append("mean without the best trade <= 0")
    if f.get("n", 0) >= 10 and f["mean"] <= 0:
        why.append("fit mean <= 0")
    return ("PASS" if not why else "no"), why


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["fit", "all"], required=True)
    ap.add_argument("--events", default="events.csv")
    ap.add_argument("--store", required=True)
    ap.add_argument("--misc", required=True)
    ap.add_argument("--universe", default="universe.csv")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    quote = {r["event_id"]: r["spot_quote"] for r in csv.DictReader(open(a.universe, encoding="utf-8"))}
    tb = Tbill(os.path.join(a.misc, "tbill_13w.csv"))
    allev = [e for e in csv.DictReader(open(a.events, encoding="utf-8"))]
    by_coin = defaultdict(list)
    for e in allev:
        by_coin[e["coin"]].append(int(e["t_ms"]) // 1000)
    periods = ["fit"] if a.stage == "fit" else ["fit", "holdout"]
    ev = [e for e in allev if e["period"] in periods]
    rows = defaultdict(lambda: defaultdict(list))  # variant -> period -> rows
    grid = defaultdict(lambda: defaultdict(list))  # (type, delay, exit) -> period -> rows
    paths, scored, counts = [], [], defaultdict(lambda: defaultdict(int))
    OFFS = [("-7d", -7 * DAY), ("-1d", -DAY), ("-1h", -HOUR), ("+1m", 60), ("+5m", 300), ("+15m", 900),
            ("+60m", 3600), ("next_close", None), ("+7d", 7 * DAY), ("+14d", 14 * DAY), ("+30d", 30 * DAY)]
    for e in ev:
        z = load(a.store, e["event_id"])
        T = int(e["t_ms"]) // 1000
        per, typ = e["period"], e["type"]
        others = [x for x in by_coin[e["coin"]] if x != T]
        counts[(typ, per)]["events"] += 1
        if z is None or "H_t" not in z:
            counts[(typ, per)]["no_prices"] += 1
            continue
        H, M = Bars(z, "H"), Bars(z, "M")
        D = int(dt.datetime.strptime(e["delist_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc)
                .timestamp()) if e["delist_utc"] else None
        # ---------------- the path (gross, spot) ----------------
        # p0: the close of the last whole minute before T (minute series, the pair's currency). Points on the 1h
        # home series H (US$) are measured from the same p0 when the pair is in US$; for a BTC/ETH pair (2019-21)
        # from H's price at the start of T's hour (the minute series is then in BTC/ETH).
        q = str(z["spot_quote"]) if "spot_quote" in z else quote.get(e["event_id"], "USDT")
        usd_pair = q in ("USDT", "BUSD")
        p0M = M.last_before(-(-T // 60) * 60 - 60) if M.ok else None
        p0H = p0M if (usd_pair and p0M) else H.last_before(T // HOUR * HOUR)
        pr = dict(event_id=e["event_id"], type=typ, period=per, year=e["t_utc"][:4],
                  p0_src="1m" if (usd_pair and p0M) else "1h")
        p0 = p0H
        if p0:
            for lab, off in OFFS:
                base = p0H
                if off is not None and off < 0:
                    p = H.last_before(T + off) if off <= -HOUR else (M.last_before(T + off) if M.ok else None)
                elif off is not None and off <= HOUR:
                    p, _ = M.fill(T + off, 60, 600) if M.ok else (None, None)
                    base = p0M
                else:
                    t = next_day_close(T) if off is None else T + off
                    p, _ = H.fill(t, HOUR, 6 * HOUR)
                pr[lab] = (p / base - 1) if (p and base) else None
            if D:
                p, _ = H.fill(D - HOUR, HOUR, 2 * HOUR)
                pr["delist-1h"] = (p / p0 - 1) if p else None
            # the path's null: the same offsets from 20 random times in [T - 180 d, T - 40 d]
            rng = np.random.default_rng(11 + int(hashlib.md5(e["event_id"].encode()).hexdigest()[:8], 16))
            acc = defaultdict(list)
            for t0 in rng.uniform(T - 180 * DAY, T - 40 * DAY, 20).astype(int):
                q0 = H.last_before(t0)
                if not q0:
                    continue
                for lab, off in OFFS:
                    if off is None or abs(off) <= HOUR:
                        continue
                    q = H.last_before(t0 + off) if off < 0 else H.fill(t0 + off, HOUR, 6 * HOUR)[0]
                    if q:
                        acc[lab].append(q / q0 - 1)
            for lab, v in acc.items():
                pr["null" + lab] = float(np.mean(v))
        paths.append(pr)
        month = dt.datetime.fromtimestamp(T, dt.timezone.utc).strftime("%Y-%m")
        sc = dict(event_id=e["event_id"], type=typ, period=per, coin=e["coin"], t_utc=e["t_utc"])
        # ---------------- the frozen rules ----------------
        if typ == "D":
            for vname, t_in in (("V1", T + HOUR), ("V2", next_day_close(T))):
                if t_in > D - HOUR:
                    counts[(vname, per)]["too_late"] += 1
                    continue
                tr = short_trade(z, e, t_in, D, True)
                counts[(vname, per)][tr["status"]] += 1
                if tr["status"] != "ok":
                    continue
                counts[(vname, per)]["venue_" + tr["venue"]] += 1
                counts[(vname, per)]["forced"] += tr["forced"]
                counts[(vname, per)]["liquidated"] += tr["liq"]
                counts[(vname, per)]["fund_" + tr["fund_src"]] += 1
                tr["null"] = null_draws(H, e, D - t_in, others, "short", tr["cost"] / 2, tr["cost"] / 2)
                tr.update(month=month, event_id=e["event_id"], coin=e["coin"], code=e["code"])
                rows[vname][per].append(tr)
                sc[vname] = tr["net"]
            # V5: the holder
            s = slip_tier(H.usd_day(T - 8 * DAY, T - DAY)) * 2
            if usd_pair:
                p1, _ = M.fill(T + HOUR, 60, 600) if M.ok else (None, None)
            else:  # a BTC/ETH pair: the sale at T + 1 h is priced on H (US$), at the first hour after T + 1 h
                p1, _ = H.fill(T + HOUR, HOUR, 2 * HOUR)
            pD, _ = H.fill(D - HOUR, HOUR, 2 * HOUR)
            if p1 and pD and D - HOUR > T + HOUR:
                c = FEE["spot"] + s
                tbr = tb.ret(T + HOUR, D - HOUR)
                val = 1 - pD * (1 - c) / (p1 * (1 - c) * (1 + tbr))
                nl = null_draws(H, e, D - HOUR - (T + HOUR), others, "holder", c, c, tb=tb)
                rows["V5"][per].append(dict(net=val, gross=1 - pD / p1, null=nl, month=month, t_in=T + HOUR,
                                            hold_days=(D - T - 2 * HOUR) / DAY, event_id=e["event_id"],
                                            coin=e["coin"], code=e["code"], mae=0.0,
                                            usd_day=H.usd_day(T - 8 * DAY, T - DAY)))
                sc["V5"] = val
                counts[("V5", per)]["ok"] += 1
            else:
                counts[("V5", per)]["no_price"] += 1
        if typ == "M+":
            tr = short_trade(z, e, T + HOUR, T + HOUR + 30 * DAY, False)
            counts[("V3", per)][tr["status"]] += 1
            if tr["status"] == "ok":
                counts[("V3", per)]["venue_" + tr["venue"]] += 1
                counts[("V3", per)]["forced"] += tr["forced"]
                counts[("V3", per)]["liquidated"] += tr["liq"]
                counts[("V3", per)]["fund_" + tr["fund_src"]] += 1
                tr["null"] = null_draws(H, e, 30 * DAY, others, "short", tr["cost"] / 2, tr["cost"] / 2)
                tr.update(month=month, event_id=e["event_id"], coin=e["coin"], code=e["code"])
                rows["V3"][per].append(tr)
                sc["V3"] = tr["net"]
        if typ == "M-":
            s = slip_tier(H.usd_day(T - 8 * DAY, T - DAY))
            c = FEE["spot"] + s
            p_in, _ = M.fill(T + HOUR, 60, 600) if M.ok else (None, None)
            t_out = T + HOUR + 30 * DAY
            last = z.get("binance_spot_last", H.last())
            if last is not None and last < t_out - HOUR:
                t_out = int(last)
            p_out, _ = H.fill(t_out, HOUR, 6 * HOUR)
            if p_out is None:
                p_out = H.last_before(t_out + 1)
            if p_in and p_out:
                net = p_out * (1 - c) / (p_in * (1 + c)) - 1
                nl = null_draws(H, e, 30 * DAY, others, "long", c, c)
                rows["V4"][per].append(dict(net=net, gross=p_out / p_in - 1, null=nl, month=month, t_in=T + HOUR,
                                            hold_days=(t_out - T - HOUR) / DAY, event_id=e["event_id"],
                                            coin=e["coin"], code=e["code"], mae=0.0, cost=2 * c, slip=s,
                                            usd_day=H.usd_day(T - 8 * DAY, T - DAY),
                                            worst_dip=float(H.min_low(T + HOUR, t_out) / p_in - 1)))
                sc["V4"] = net
                counts[("V4", per)]["ok"] += 1
            else:
                counts[("V4", per)]["no_price"] += 1
        # ---------------- reported-only grid ----------------
        if typ in ("D", "M+"):
            delays = (("5m", T + 300), ("1h", T + HOUR), ("next_close", next_day_close(T)))
            exits = (("delist", None), ("7d", 7 * DAY), ("30d", 30 * DAY)) if typ == "D" else \
                (("7d", 7 * DAY), ("30d", 30 * DAY))
            for dn, t_in in delays:
                for xn, hold in exits:
                    t_x = D if hold is None else t_in + hold
                    if t_x - t_in < HOUR:
                        continue
                    tr = short_trade(z, e, t_in, t_x, typ == "D")
                    if tr["status"] == "ok":
                        grid[f"{typ}|{dn}|{xn}"][per].append(dict(net=tr["net"], gross=tr["gross"], mae=tr["mae"],
                                                                   liq=tr["liq"], fund=tr["fund"], cost=tr["cost"]))
        scored.append(sc)
    # ---------------- summaries ----------------
    res = dict(stage=a.stage, k=K, alpha=ALPHA, variants={}, grid={}, counts={}, paths={})
    for vname, desc in VARIANTS.items():
        d = dict(desc=desc)
        for per in periods:
            rr = rows[vname][per]
            d[per] = score_variant(vname, rr, tb)
            # depth check (Amendment 2026-12-01): only trades whose venue traded >= $200,000 a day (100x a $2,000
            # order) in the week before T
            deep = [r for r in rr if np.isfinite(r.get("usd_day", np.nan)) and r["usd_day"] >= DEEP_USD]
            d[per]["deep"] = summarize(deep)
            if deep:
                d[per]["deep"]["p_boot"] = boot_p([r["net"] for r in deep], [r["month"] for r in deep])[0]
            if rr and "mae" in rr[0]:
                d[per]["mae_worst"] = float(max(r.get("mae", 0) for r in rr))
                d[per]["liquidated"] = int(sum(bool(r.get("liq")) for r in rr))
                d[per]["forced"] = int(sum(bool(r.get("forced")) for r in rr))
                d[per]["fund_mean"] = float(np.mean([r.get("fund", 0) for r in rr]))
                d[per]["cost_mean"] = float(np.mean([r.get("cost", 0) for r in rr]))
                d[per]["gross_mean"] = float(np.mean([r.get("gross", 0) for r in rr]))
                # stress line: slippage doubled again (one more slippage on each side)
                d[per]["stress_mean"] = float(np.mean([r["net"] - 2 * r.get("slip", 0) if not r.get("liq") else -1
                                                       for r in rr]))
                d[per]["worst5"] = sorted([(round(r["net"], 4), r["coin"], r["event_id"][:8], round(r.get("mae", 0), 3))
                                           for r in rr])[:5]
                byyear = defaultdict(list)
                for r in rr:
                    byyear[r["event_id"][:4]].append(r["net"])
                d[per]["by_year"] = {y: dict(n=len(v), mean=float(np.mean(v))) for y, v in sorted(byyear.items())}
                # per announcement ($2,000 split equally over its coins)
                byann = defaultdict(list)
                for r in rr:
                    byann[r["code"]].append(r["net"])
                d[per]["announcements"] = len(byann)
                d[per]["usd_per_announcement"] = float(np.mean([2000 * np.mean(v) for v in byann.values()]))
                d[per]["usd_total"] = float(np.sum([2000 * np.mean(v) for v in byann.values()]))
        if a.stage == "all":
            d["verdict"], d["why"] = verdict(d["holdout"], d["fit"])
            dh = d["holdout"].get("deep", {})
            if d["verdict"] == "PASS" and (dh.get("n", 0) < 20 or dh.get("mean", -1) <= 0):
                d["verdict"] = "PASS on paper only (too thin to trade)"
        res["variants"][vname] = d
    for key, pp in grid.items():
        res["grid"][key] = {per: summarize(pp[per]) | dict(liq=int(sum(r["liq"] for r in pp[per])),
                                                           gross_mean=float(np.mean([r["gross"] for r in pp[per]]))
                                                           if pp[per] else None) for per in periods}
    res["counts"] = {f"{k[0]}|{k[1]}": dict(v) for k, v in counts.items()}
    # paths by type x period and type x year
    labs = [x[0] for x in OFFS] + ["delist-1h"]
    for grp in ("period", "year"):
        acc = defaultdict(lambda: defaultdict(list))
        for p in paths:
            for lab in labs + ["null" + x for x in labs]:
                if p.get(lab) is not None:
                    acc[(p["type"], p[grp])][lab].append(p[lab])
        res["paths"][grp] = {f"{k[0]}|{k[1]}": {lab: dict(n=len(v), mean=float(np.mean(v)), median=float(np.median(v)))
                                                for lab, v in d.items()} for k, d in sorted(acc.items())}
    # the race: share of the move to the delisting time done by each delay (ratio of means), D events
    race = {}
    for per in periods:
        pp = [p for p in paths if p["type"] == "D" and p["period"] == per and p.get("delist-1h") is not None
              and p.get("+60m") is not None]
        if pp:
            full = np.mean([p["delist-1h"] for p in pp])
            race[per] = dict(n=len(pp), move_to_delist=float(full),
                             **{lab: float(np.mean([p[lab] for p in pp if p.get(lab) is not None]) / full)
                                for lab in ("+1m", "+5m", "+15m", "+60m", "next_close")})
    res["race"] = race
    out = a.out or ("results_fit.json" if a.stage == "fit" else "results.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, default=float)
    if a.stage == "all":
        cols = ["event_id", "type", "period", "coin", "t_utc"] + list(VARIANTS)
        with open("events_scored.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for s in scored:
                w.writerow({k: (round(s[k], 5) if isinstance(s.get(k), float) else s.get(k, "")) for k in cols})
        with open("paths.csv", "w", newline="", encoding="utf-8") as f:
            keys = ["event_id", "type", "period", "year", "p0_src"] + labs
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            for p in paths:
                w.writerow({k: (round(p[k], 5) if isinstance(p.get(k), float) else p.get(k, "")) for k in keys})
    print("wrote", out)
    for vname in VARIANTS:
        d = res["variants"][vname]
        for per in periods:
            s = d[per]
            if s.get("n"):
                print(vname, per, f"n={s['n']} mean={s['mean']:+.4f} med={s['median']:+.4f} win={s['win']:.2f} "
                      f"p_boot={s.get('p_boot', 1):.4f} p_null={s.get('p_null', float('nan')):.4f} "
                      f"lift={s.get('lift_mean', float('nan')):+.4f} worst={s['worst']:+.3f}")
            else:
                print(vname, per, "n=0")
        if a.stage == "all":
            print("   ", d["verdict"], "; ".join(d["why"]))


if __name__ == "__main__":
    main()
