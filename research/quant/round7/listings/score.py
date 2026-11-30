"""Score the listing events (PLAN.md): the path, the speed, the follower, the nulls, the filters, the verdict.

Two runs, as the plan says:
  --stage discovery  reads only events before 2023-12-01; fixes F1's threshold -> frozen.json (committed first)
  --stage all        reads every event; uses frozen.json; scores the holdout once -> results.json, events_scored.csv

Usage: python -I score.py --events events.csv --log fetch_log.csv --store <scratch>/store --stage discovery|all
"""
import argparse
import csv
import datetime as dt
import json
import math
import os
import zlib

import numpy as np

DELAYS = [1, 5, 15, 30, 60, 300]  # s after T
HOLDS = [300, 900, 3600]  # s after the buy
CELLS = [(d, h) for d in DELAYS for h in HOLDS]
PATH = [-86400, -3600, -600, -60, -10, 1, 5, 15, 30, 60, 120, 300, 900, 3600]  # s from T (p0 = before T - 10 s)
FEE = {"spot": 0.001, "perp": 0.0005}
SLIP = [(100e6, 0.0005), (10e6, 0.001), (1e6, 0.002), (0, 0.005)]
DISC0 = dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc)
HOLD0 = dt.datetime(2023, 12, 1, tzinfo=dt.timezone.utc)
N_NULL, NULL_LO, NULL_HI = 20, 86400, 3 * 3600
B, SEED = 20000, 7
K = 252
DEPTH_MIN = 20000  # amendment 1: US$ traded in the minute after the buy and after the sale, 10x a $2,000 order
BAR = 0.05 / K


def slip_rate(vol):
    for lo, s in SLIP:
        if vol >= lo:
            return s
    return SLIP[-1][1]


def mult(u):
    """Slippage multiplier for a fill u seconds after T."""
    return 3.0 if 0 < u <= 60 else (2.0 if 60 < u <= 300 else 1.0)


class Series:
    def __init__(self, path):
        z = np.load(path, allow_pickle=False)
        self.s0 = int(z["s0"])
        self.o, self.c, self.v, self.k = z["o"], z["c"], z["v"].astype(float), z["k"]
        self.meta = json.loads(str(z["meta"]))
        n = len(self.k)
        idx = np.where(self.k > 0, np.arange(n), n)
        self.nxt = np.minimum.accumulate(idx[::-1])[::-1]  # next second with a trade
        idx = np.where(self.k > 0, np.arange(n), -1)
        self.prv = np.maximum.accumulate(idx)  # last second with a trade
        self.n = n

    def before(self, t):
        """Last trade strictly before t (s): (price, its age in s) or (nan, inf)."""
        j = int(math.floor(t)) - 1 - self.s0
        if j < 0 or j >= self.n:
            return np.nan, np.inf
        p = self.prv[j]
        if p < 0:
            return np.nan, np.inf
        return self.c[p], t - (self.s0 + p + 1)

    def fill(self, t):
        """First trade at or after t (within 120 s), else the last trade before t. Returns (price, stale)."""
        j = int(math.ceil(t)) - self.s0
        if j < 0 or j >= self.n:
            return np.nan, True
        q = self.nxt[j]
        if q < self.n and q - j <= 120:
            return self.o[q], False
        p, _ = self.before(t)
        return p, True

    def volume(self, t0, t1):
        a, b = max(0, int(t0) - self.s0), min(self.n, int(t1) - self.s0)
        return float(self.v[a:b].sum()) if b > a else 0.0

    def traded(self, t0, t1):
        a, b = max(0, int(math.ceil(t0)) - self.s0), min(self.n, int(math.floor(t1)) - self.s0)
        return b > a and bool(self.k[a:b].any())


def measure(sr, T, kind, vol):
    """Everything for one announcement (or one random time) T on one series. None if the price is stale."""
    if not sr.traded(T - 600, T) or not sr.traded(T, T + 300):
        return None
    p0, _ = sr.before(T - 10)
    if not np.isfinite(p0) or p0 <= 0:
        return None
    out = {}
    s = slip_rate(vol)
    fee = FEE[kind]
    path = {}
    for x in PATH:
        p = sr.before(T + x)[0] if x < 0 else sr.fill(T + x)[0]
        path[x] = p / p0 - 1 if np.isfinite(p) else np.nan
    out["path"] = path
    pre60, _ = sr.before(T - 3600)
    out["run60"] = p0 / pre60 - 1 if np.isfinite(pre60) and pre60 > 0 else np.nan
    net = {}
    for d, h in CELLS:
        pb, _ = sr.fill(T + d)
        ps, _ = sr.fill(T + d + h)
        cb, cs = fee + s * mult(d), fee + s * mult(d + h)
        net[(d, h)] = ps * (1 - cs) / (pb * (1 + cb)) - 1 if np.isfinite(pb) and np.isfinite(ps) else np.nan
    out["net"] = net
    pb, _ = sr.before(T - 60)
    ps, _ = sr.fill(T + 300)
    ok = np.isfinite(pb) and np.isfinite(ps)
    out["insider"] = ps * (1 - fee - 2 * s) / (pb * (1 + fee + s)) - 1 if ok else np.nan
    pb, _ = sr.fill(T)
    out["instant"] = ps * (1 - fee - 2 * s) / (pb * (1 + fee + 3 * s)) - 1 if np.isfinite(pb) and np.isfinite(ps) \
        else np.nan
    # stress: slippage doubled, the main cells only
    st = {}
    for d, h in CELLS:
        pb, _ = sr.fill(T + d)
        ps, _ = sr.fill(T + d + h)
        cb, cs = fee + 2 * s * mult(d), fee + 2 * s * mult(d + h)
        st[(d, h)] = ps * (1 - cs) / (pb * (1 + cb)) - 1 if np.isfinite(pb) and np.isfinite(ps) else np.nan
    out["stress"] = st
    # depth (amendment 1, reported only): US$ traded in the minute after each buy and each sale
    out["depth"] = {(d, h): min(sr.volume(T + d, T + d + 60), sr.volume(T + d + h, T + d + h + 60)) for d, h in CELLS}
    # seconds to half the 5-minute move (on the 1-second path T .. T + 300)
    r5 = path[300]
    half = np.nan
    if np.isfinite(r5) and r5 > 0:
        for u in range(0, 301):
            p, _ = sr.fill(T + u)
            if np.isfinite(p) and p / p0 - 1 >= 0.5 * r5:
                half = u
                break
    out["half"] = half
    return out


def event_rng(eid):
    return np.random.default_rng(SEED + zlib.crc32(eid.encode()))


def score_event(e, sr, kind):
    T = int(e["t_ms"]) / 1000
    vol = sr.volume(T - 86400, T - 3600) * 24 / 23
    m = measure(sr, T, kind, vol)
    if m is None:
        return None
    rng = event_rng(e["event_id"] + kind)
    draws = T - rng.uniform(NULL_HI, NULL_LO, N_NULL)
    nulls = [x for x in (measure(sr, float(t), kind, vol) for t in draws) if x is not None]
    m["vol"] = vol
    m["n_null"] = len(nulls)
    if nulls:
        m["null_net"] = {c: float(np.nanmean([x["net"][c] for x in nulls])) for c in CELLS}
        m["null_path"] = {x: float(np.nanmean([n["path"][x] for n in nulls])) for x in PATH}
        m["null_run60_p90"] = float(np.nanpercentile([n["run60"] for n in nulls], 90))
        m["null_r5_p90"] = float(np.nanpercentile([n["path"][300] for n in nulls], 90))
        m["null_abs5"] = float(np.nanmean([abs(n["path"][300]) for n in nulls]))
        m["null_insider"] = float(np.nanmean([n["insider"] for n in nulls]))
    else:
        m["null_net"] = {c: np.nan for c in CELLS}
        m["null_path"] = {x: np.nan for x in PATH}
        m["null_run60_p90"] = m["null_r5_p90"] = m["null_abs5"] = m["null_insider"] = np.nan
    return m


# ------------------------------------------------------------------ statistics
def weeks_of(rows):
    return np.array([dt.datetime.fromtimestamp(int(r["t_ms"]) / 1000, dt.timezone.utc).isocalendar()[:2]
                     for r in rows], dtype=object)


def boot(vals, weeks, rng_seed=SEED, ratio_den=None):
    """Week-block bootstrap. Returns (mean, lo90, hi90, P(mean <= 0))."""
    vals = np.asarray(vals, float)
    ok = np.isfinite(vals) if ratio_den is None else np.isfinite(vals) & np.isfinite(ratio_den)
    if ok.sum() == 0:
        return np.nan, np.nan, np.nan, np.nan
    vals = vals[ok]
    wk = [tuple(w) for w in weeks[ok]]
    keys = sorted(set(wk))
    kid = np.array([keys.index(w) for w in wk])
    W = len(keys)
    sums = np.bincount(kid, weights=vals, minlength=W)
    cnts = np.bincount(kid, minlength=W).astype(float)
    rng = np.random.default_rng(rng_seed)
    out = np.empty(B)
    if ratio_den is not None:
        den = np.asarray(ratio_den, float)[ok]
        dsum = np.bincount(kid, weights=den, minlength=W)
        for i in range(0, B, 2000):
            idx = rng.integers(0, W, (min(2000, B - i), W))
            out[i:i + len(idx)] = sums[idx].sum(1) / dsum[idx].sum(1)
        point = vals.sum() / den.sum()
    else:
        for i in range(0, B, 2000):
            idx = rng.integers(0, W, (min(2000, B - i), W))
            out[i:i + len(idx)] = sums[idx].sum(1) / cnts[idx].sum(1)
        point = vals.mean()
    p = (np.sum(out <= 0) + 1) / (B + 1)
    return float(point), float(np.percentile(out, 5)), float(np.percentile(out, 95)), float(p)


def summary(vals, weeks, nulls=None):
    v = np.asarray(vals, float)
    ok = np.isfinite(v)
    if ok.sum() == 0:
        return dict(n=0)
    m, lo, hi, p = boot(v, weeks)
    vs = np.sort(v[ok])
    drop = math.ceil(0.01 * len(vs))
    d = dict(n=int(ok.sum()), mean=m, lo=lo, hi=hi, p=p, median=float(np.median(vs)),
             wo_top1=float(vs[:-drop].mean()) if len(vs) > drop else np.nan, lost=float(np.mean(vs < 0)),
             weeks=len({tuple(w) for w in weeks[ok]}))
    if nulls is not None:
        nl = np.asarray(nulls, float)
        lift = v - nl
        lm, llo, lhi, lp = boot(lift, weeks)
        d.update(null=float(np.nanmean(nl[ok])), lift=lm, lift_lo=llo, lift_hi=lhi, p_lift=lp)
    return d


# ------------------------------------------------------------------ main
def period(t):
    return "pre" if t < DISC0 else ("disc" if t < HOLD0 else "hold")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", default="events.csv")
    ap.add_argument("--log", default="fetch_log.csv")
    ap.add_argument("--store", required=True)
    ap.add_argument("--stage", choices=["discovery", "all"], required=True)
    ap.add_argument("--frozen", default="frozen.json")
    ap.add_argument("--out-json", default="results.json")
    ap.add_argument("--out-events", default="events_scored.csv")
    a = ap.parse_args()
    ev = {e["event_id"]: e for e in csv.DictReader(open(a.events, encoding="utf-8"))}
    log = {r["event_id"]: r for r in csv.DictReader(open(a.log, encoding="utf-8"))}
    rows, drops = [], {}
    for eid, e in ev.items():
        t = dt.datetime.fromtimestamp(int(e["t_ms"]) / 1000, dt.timezone.utc)
        per = period(t)
        if a.stage == "discovery" and per == "hold":
            continue  # never read in the discovery stage
        st = log.get(eid, {}).get("status", "not_fetched")
        if st != "ok":
            drops[st] = drops.get(st, 0) + 1
            continue
        sp, pp = (os.path.join(a.store, f"{eid}.{x}.npz") for x in ("spot", "perp"))
        has_s, has_p = os.path.exists(sp), os.path.exists(pp)
        # the main venue: the spot pair; a coin only on Binance's perpetuals is priced there (perp fees)
        msr, mkind = (Series(sp), "spot") if has_s else (Series(pp), "perp")
        m = score_event(e, msr, mkind)
        if m is None:
            drops["stale_price"] = drops.get("stale_price", 0) + 1
            continue
        r = dict(e)
        r.update(period=per, year=t.year, month=t.strftime("%Y-%m"), hour=t.hour, venue=msr.meta["venue"], spot=m)
        r["perp"] = score_event(e, Series(pp), "perp") if (has_s and has_p) else None  # F5: both venues
        rows.append(r)
    print("scored", len(rows), "dropped", drops, flush=True)

    # F1's threshold: the discovery events' median 24 h volume (all exchanges)
    if a.stage == "discovery":
        disc_vol = [r["spot"]["vol"] for r in rows if r["period"] == "disc"]
        frozen = dict(f1_vol_median=float(np.median(disc_vol)), n_disc=len(disc_vol),
                      written=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
        json.dump(frozen, open(a.frozen, "w"), indent=1)
        print("frozen", frozen)
    frozen = json.load(open(a.frozen))
    thr = frozen["f1_vol_median"]
    for r in rows:
        s = r["spot"]
        r["F1"] = "big" if s["vol"] >= thr else "small"
        r["F2"] = "pumped" if np.isfinite(s["run60"]) and np.isfinite(s["null_run60_p90"]) and \
            s["run60"] > s["null_run60_p90"] else "not_pumped"
        r["F3"] = "kr_day" if r["hour"] <= 8 else "other_hours"
        r["F4"] = ("krw" if r["krw"] == "1" else "btc_usdt_only") if r["exchange"] == "upbit" else ""
        r["jump"] = bool(np.isfinite(s["path"][300]) and np.isfinite(s["null_r5_p90"]) and
                         s["path"][300] > s["null_r5_p90"])
    res = dict(frozen=frozen, drops=drops, stage=a.stage)

    def variants():
        sets = {"upbit": lambda r: r["exchange"] == "upbit", "binance": lambda r: r["exchange"] == "binance",
                "coinbase": lambda r: r["exchange"] == "coinbase", "all": lambda r: True}
        for name, f in sets.items():
            yield name, "-", f, "spot"
        for fl, sides in (("F1", ("big", "small")), ("F2", ("pumped", "not_pumped")),
                          ("F3", ("kr_day", "other_hours"))):
            for sd in sides:
                yield "all", f"{fl}={sd}", (lambda r, fl=fl, sd=sd: r[fl] == sd), "spot"
        for sd in ("krw", "btc_usdt_only"):
            yield "upbit", f"F4={sd}", (lambda r, sd=sd: r["exchange"] == "upbit" and r["F4"] == sd), "spot"
        def perp_ok(r):
            return r["exchange"] in ("upbit", "coinbase") and r["perp"] is not None

        yield "upbit+coinbase", "F5=perp", perp_ok, "perp"
        yield "upbit+coinbase", "F5=spot_same_events", perp_ok, "spot"

    periods = ["disc", "hold"] if a.stage == "all" else ["disc"]
    table = []
    for sname, filt, f, kind in variants():
        for d, h in CELLS:
            row = dict(set=sname, filter=filt, venue=kind, cell=f"{d}s->{h // 60}m")
            for per in periods:
                sel = [r for r in rows if r["period"] == per and f(r) and r[kind] is not None]
                wk = weeks_of(sel)
                vals = [r[kind]["net"][(d, h)] for r in sel]
                nul = [r[kind]["null_net"][(d, h)] for r in sel]
                row[per] = summary(vals, wk, nul)
                row[per]["stress"] = float(np.nanmean([r[kind]["stress"][(d, h)] for r in sel])) if sel else np.nan
                deep = [r for r in sel if r[kind]["depth"][(d, h)] >= DEPTH_MIN]
                row[per]["deep"] = summary([r[kind]["net"][(d, h)] for r in deep], weeks_of(deep)) if deep else \
                    dict(n=0)
            table.append(row)
    assert len(table) == K, len(table)
    for row in table:
        hd = row.get("hold")
        ds = row["disc"]
        row["passes"] = bool(hd and hd.get("n", 0) >= 20 and hd["mean"] > 0 and hd["p"] < BAR and
                             hd["wo_top1"] > 0 and hd["lift"] > 0 and ds.get("n", 0) and ds["mean"] > 0)
    res["variants"] = table

    # descriptive: path, speed, run-up, years, months
    def sel_of(ex, per=None, jump=None):
        return [r for r in rows if (ex == "all" or r["exchange"] == ex) and (per is None or r["period"] == per)
                and (jump is None or r["jump"] == jump)]

    desc = {}
    for ex in ("upbit", "binance", "coinbase", "all"):
        for per in ([None] + periods + ["pre"]):
            sel = sel_of(ex, per)
            if not sel:
                continue
            wk = weeks_of(sel)
            key = f"{ex}|{per or 'every'}"
            dd = dict(n=len(sel), weeks=len({tuple(w) for w in wk}))
            dd["path"] = {str(x): summary([r["spot"]["path"][x] for r in sel], wk,
                                          [r["spot"]["null_path"][x] for r in sel]) for x in PATH}
            r5 = np.array([r["spot"]["path"][300] for r in sel])
            r15 = np.array([r["spot"]["path"][900] for r in sel])
            dd["share5"] = {str(x): boot([r["spot"]["path"][x] for r in sel], wk, ratio_den=r5)[:3]
                            for x in (1, 5, 15, 30, 60)}
            dd["share15"] = {str(x): boot([r["spot"]["path"][x] for r in sel], wk, ratio_den=r15)[:3]
                             for x in (1, 5, 15, 30, 60, 300)}
            jsel = [r for r in sel if r["jump"]]
            dd["jumps"] = dict(n=len(jsel), half_median=float(np.nanmedian([r["spot"]["half"] for r in jsel]))
                               if jsel else np.nan,
                               r5=float(np.nanmean([r["spot"]["path"][300] for r in jsel])) if jsel else np.nan,
                               share5={str(x): float(np.nanmean([r["spot"]["path"][x] for r in jsel]) /
                                                     np.nanmean([r["spot"]["path"][300] for r in jsel]))
                                       if jsel else np.nan for x in (1, 5, 30)})
            dd["insider"] = summary([r["spot"]["insider"] for r in sel], wk, [r["spot"]["null_insider"] for r in sel])
            dd["instant"] = summary([r["spot"]["instant"] for r in sel], wk)
            dd["run60"] = summary([r["spot"]["run60"] for r in sel], wk)
            dd["vol_median"] = float(np.median([r["spot"]["vol"] for r in sel]))
            dd["abs5"] = float(np.nanmean(np.abs(r5)))
            dd["null_abs5"] = float(np.nanmean([r["spot"]["null_abs5"] for r in sel]))
            desc[key] = dd
    res["desc"] = desc
    years = {}
    for ex in ("upbit", "binance", "coinbase", "all"):
        for y in range(2020, 2027):
            sel = [r for r in sel_of(ex) if r["year"] == y]
            if not sel:
                continue
            wk = weeks_of(sel)
            r5 = np.array([r["spot"]["path"][300] for r in sel])
            years[f"{ex}|{y}"] = dict(
                n=len(sel), r5=float(np.nanmean(r5)), r5_med=float(np.nanmedian(r5)),
                share={str(x): float(np.nanmean([r["spot"]["path"][x] for r in sel]) / np.nanmean(r5))
                       for x in (1, 5, 30, 60)},
                move={str(x): float(np.nanmean([r["spot"]["path"][x] for r in sel])) for x in (1, 5, 30, 60, 300)},
                instant=float(np.nanmean([r["spot"]["instant"] for r in sel])),
                f5=summary([r["spot"]["net"][(5, 300)] for r in sel], wk),
                f30=summary([r["spot"]["net"][(30, 300)] for r in sel], wk),
                insider=float(np.nanmean([r["spot"]["insider"] for r in sel])),
                run60=float(np.nanmean([r["spot"]["run60"] for r in sel])),
                null_net_5=float(np.nanmean([r["spot"]["null_net"][(5, 300)] for r in sel])))
    res["years"] = years
    months = {}
    for r in rows:
        months.setdefault(r["exchange"], {}).setdefault(r["month"], 0)
        months[r["exchange"]][r["month"]] += 1
    res["months"] = months
    res["n_by"] = {f"{ex}|{per}": len(sel_of(ex, per)) for ex in ("upbit", "binance", "coinbase", "all")
                   for per in ("pre", "disc", "hold")}
    res["perp_n"] = {per: sum(1 for r in rows if r["perp"] is not None and r["period"] == per) for per in periods}
    json.dump(res, open(a.out_json, "w"), indent=1, default=lambda x: None if isinstance(x, float) and
              math.isnan(x) else str(x))

    # one row an event (flags and returns; no text)
    cols = ["event_id", "exchange", "t_utc", "coin", "kind", "markets", "period", "venue", "F1", "F2", "F3", "F4",
            "jump", "vol24h", "n_null", "run60"] + [f"r{x}" for x in PATH] + \
           [f"net_{d}s_{h // 60}m" for d, h in CELLS] + [f"null_{d}s_{h // 60}m" for d, h in CELLS] + \
           [f"perp_{d}s_{h // 60}m" for d, h in CELLS] + ["insider", "instant", "half_s"]
    with open(a.out_events, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in sorted(rows, key=lambda r: int(r["t_ms"])):
            s = r["spot"]
            p = r["perp"]

            def fmt(x):
                return "" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.5f}"
            w.writerow([r["event_id"], r["exchange"], r["t_utc"], r["coin"], r["kind"], r["markets"], r["period"],
                        r["venue"], r["F1"], r["F2"], r["F3"], r["F4"], int(r["jump"]), f"{s['vol']:.0f}",
                        s["n_null"], fmt(s["run60"])] + [fmt(s["path"][x]) for x in PATH] +
                       [fmt(s["net"][c]) for c in CELLS] + [fmt(s["null_net"][c]) for c in CELLS] +
                       [fmt(p["net"][c]) if p else "" for c in CELLS] + [fmt(s["insider"]), fmt(s["instant"]),
                                                                        fmt(s["half"])])
    npass = sum(r["passes"] for r in table)
    print("variants", len(table), "passing", npass)


if __name__ == "__main__":
    main()
