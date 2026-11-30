"""Calendar and macro-event effects: every rule, cost, benchmark and test as fixed in PLAN.md.

Usage:
  python -I study.py --clean <scratch>/clean --repo <this folder> --stage pre    # periods A and B (data cut 2023-11-30)
  python -I study.py --clean <scratch>/clean --repo <this folder> --stage final  # adds the holdout H and B+H, once
Writes results_<stage>.json next to this file. One core, small memory.
"""
import argparse
import json
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

B_END = "2023-11-30"
H_START = "2023-12-01"
N_DRAWS = 20000
SEED = 20261129
C_STOCK, C_STRESS, C_CRYPTO = 0.0001, 0.0002, 0.001
K = 76
BAR = 0.05 / K
MIN_SHIFT = 20

# A and B boundaries by family: (A start, A end, B start). None = no A.
FAMILY = {
    "night": ("1900-01-01", "2007-12-31", "2008-01-01"),
    "tom": ("1975-01-01", "1987-12-31", "1988-01-01"),
    "fomc": ("1994-09-27", "2011-09-30", "2011-10-01"),
    "macro": ("1900-01-01", "2009-12-31", "2010-01-01"),
    "dow": ("2017-08-17", "2018-12-31", "2019-01-01"),
    "fng": (None, None, "2018-02-01"),
}


# ---------------------------------------------------------------- instruments
class Inst:
    """Segments: stocks have 2 a day (night = previous close to open, day = open to close); the SPX index and the
    coins have 1 (close to close / open to close). Log returns; dividends credited to the night segment."""

    def __init__(self, name, dates, seg, valid, spd, hours, ann, cost, close, rf=None):
        self.name, self.dates, self.seg, self.valid, self.spd = name, dates, seg, valid, spd
        self.hours, self.ann, self.cost, self.close, self.rf = hours, ann, cost, close, rf
        self.n = len(dates)
        self.dt = pd.to_datetime(dates)

    def day_of(self, date):
        """first trading day on or after date (index), or None"""
        i = int(np.searchsorted(self.dates, date))
        return i if i < self.n else None

    def bounds(self, start, end):
        i0 = int(np.searchsorted(self.dates, start))
        i1 = int(np.searchsorted(self.dates, end, side="right")) - 1
        return (i0, i1) if i1 >= i0 and i0 < self.n else None


def gaps_in_days(dates):
    return np.r_[1, pd.to_datetime(dates).to_series().diff().dt.days.to_numpy()[1:]].astype(int)


def load_stock(C, t, end, tbill):
    df = pd.read_csv(C / f"{t}.csv")
    df = df[df["date"] <= end].reset_index(drop=True)
    o, c, dv = df["o"].to_numpy(float), df["c"].to_numpy(float), df["div"].to_numpy(float)
    n = len(df)
    night = np.full(n, np.nan)
    night[1:] = np.log((o[1:] + dv[1:]) / c[:-1])
    day = np.log(c / o)
    seg = np.empty(2 * n)
    seg[0::2], seg[1::2] = night, day
    valid = ~np.isnan(seg)
    seg[~valid] = 0.0
    dates = df["date"].to_numpy(str)
    gd = gaps_in_days(dates)
    hours = np.empty(2 * n)
    hours[0::2] = np.where(np.arange(n) == 0, 0.0, gd * 24 - 6.5)
    hours[1::2] = 6.5
    s = pd.merge_asof(pd.DataFrame({"date": pd.to_datetime(dates)}),
                      tbill.assign(date=pd.to_datetime(tbill["date"])), on="date", direction="backward")
    rf = s["dtb3"].shift(1).bfill().to_numpy(float) / 100.0 * gd / 360.0
    return Inst(t, dates, seg, valid, 2, hours, 252, C_STOCK, c, rf)


def load_spx(C, end):
    df = pd.read_csv(C / "SPX.csv")
    df = df[df["date"] <= end].reset_index(drop=True)
    c = df["spx"].to_numpy(float)
    seg = np.r_[0.0, np.log(c[1:] / c[:-1])]
    valid = np.r_[False, np.ones(len(c) - 1, bool)]
    dates = df["date"].to_numpy(str)
    return Inst("SPX", dates, seg, valid, 1, gaps_in_days(dates) * 24.0, 252, C_STOCK, c)


def load_coin(C, name, end):
    df = pd.read_csv(C / f"{name}.csv")
    df = df[df["date"] <= end].reset_index(drop=True)
    o, c = df["o"].to_numpy(float), df["c"].to_numpy(float)
    return Inst(name, df["date"].to_numpy(str), np.log(c / o), np.ones(len(c), bool), 1, np.full(len(c), 24.0),
                365, C_CRYPTO, c)


def sma_above(close, n=200):
    s = pd.Series(close).rolling(n, min_periods=n).mean().to_numpy()
    with np.errstate(invalid="ignore"):
        return np.where(np.isnan(s), False, close > s)


def lag(a, k=1, fill=False):
    out = np.full(len(a), fill, dtype=a.dtype)
    out[k:] = a[:-k]
    return out


def cc_window(inst, a, b):
    """segments from the close of day a-1 to the close of day b"""
    return inst.spd * a, inst.spd * b + inst.spd - 1


def mask_from_windows(inst, wins):
    m = np.zeros(len(inst.seg), bool)
    for s, e in wins:
        m[s:e + 1] = True
    return m & inst.valid


# ---------------------------------------------------------------- statistics
def trades_and_daily(inst, mask, d0, d1, cost):
    s0, s1 = inst.spd * d0, inst.spd * (d1 + 1)
    m = mask[s0:s1] & inst.valid[s0:s1]
    x = inst.seg[s0:s1]
    starts = m & ~np.r_[False, m[:-1]]
    ends = m & ~np.r_[m[1:], False]
    cin, cout = np.log(1.0 / (1.0 + cost)), np.log(1.0 - cost)
    held = np.where(m, x, 0.0)
    net = held + starts * cin + ends * cout
    rid = np.cumsum(starts) * m
    gross = np.bincount(rid, weights=held, minlength=int(starts.sum()) + 1)[1:]
    trade_net_log = gross + cin + cout
    daily = net.reshape(-1, inst.spd).sum(1)
    held_day = m.reshape(-1, inst.spd).any(1)
    hours_share = float(inst.hours[s0:s1][m].sum() / inst.hours[s0:s1].sum())
    return trade_net_log, daily, held_day, hours_share


def curve_stats(daily_log, dates, ann):
    r = np.expm1(daily_log)
    years = ((pd.Timestamp(dates[-1]) - pd.Timestamp(dates[0])).days + 1) / 365.25
    total = float(daily_log.sum())
    eq = np.exp(np.cumsum(daily_log))
    dd = float((eq / np.maximum.accumulate(np.maximum(eq, 1.0)) - 1).min())
    sd = float(r.std(ddof=1)) if len(r) > 1 else 0.0
    return {"cagr_pct": 100 * (np.exp(total / years) - 1), "total_pct": 100 * np.expm1(total),
            "vol_pct": 100 * sd * np.sqrt(ann), "sharpe": (float(r.mean()) / sd * np.sqrt(ann)) if sd > 0 else 0.0,
            "maxdd_pct": 100 * min(dd, 0.0), "years": years}


def evaluate(inst, mask, d0, d1, cost, stress_cost=None):
    tl, daily, held_day, share = trades_and_daily(inst, mask, d0, d1, cost)
    dates = inst.dates[d0:d1 + 1]
    out = {"first": str(dates[0]), "last": str(dates[-1]), "n_trades": int(len(tl)), "time_share": share}
    tr = np.expm1(tl)
    out.update({"mean_net_trade_pct": 100 * float(tr.mean()) if len(tr) else None,
                "median_net_trade_pct": 100 * float(np.median(tr)) if len(tr) else None,
                "win_rate": float((tr > 0).mean()) if len(tr) else None})
    out.update(curve_stats(daily, dates, inst.ann))
    # buy and hold, bought at the close before the period's first day
    s0, s1 = inst.spd * d0, inst.spd * (d1 + 1)
    bh = np.where(inst.valid[s0:s1], inst.seg[s0:s1], 0.0).reshape(-1, inst.spd).sum(1)
    b = curve_stats(bh, dates, inst.ann)
    out.update({f"bh_{k}": v for k, v in b.items() if k != "years"})
    rs, rb = np.expm1(daily), np.expm1(bh)
    scale = rs.std(ddof=1) / rb.std(ddof=1) if rb.std(ddof=1) > 0 else 0.0
    out["bh_same_risk_scale"] = float(scale)
    out["bh_same_risk_cagr_pct"] = 100 * (np.exp(np.log1p(scale * rb).sum() / out["years"]) - 1)
    if inst.rf is not None:
        cash = np.where(held_day, 0.0, inst.rf[d0:d1 + 1])
        out["cagr_with_cash_pct"] = 100 * (np.exp(np.log(np.exp(daily) + cash).sum() / out["years"]) - 1)
        out["tbill_cagr_pct"] = 100 * (np.exp(np.log1p(inst.rf[d0:d1 + 1]).sum() / out["years"]) - 1)
    if stress_cost is not None:
        tl2, daily2, _, _ = trades_and_daily(inst, mask, d0, d1, stress_cost)
        out["stress"] = {"mean_net_trade_pct": 100 * float(np.expm1(tl2).mean()) if len(tl2) else None,
                         "cagr_pct": curve_stats(daily2, dates, inst.ann)["cagr_pct"]}
    yearly = pd.Series(daily).groupby(pd.Series(dates).str[:4].to_numpy()).sum()
    out["yearly_pct"] = {y: 100 * float(np.expm1(v)) for y, v in yearly.items()}
    yb = pd.Series(bh).groupby(pd.Series(dates).str[:4].to_numpy()).sum()
    out["bh_yearly_pct"] = {y: 100 * float(np.expm1(v)) for y, v in yb.items()}
    out["_trade_net_log"] = tl
    return out


def p_from(null, obs):
    return float((1 + np.sum(null >= obs - 1e-12)) / (len(null) + 1))


def p_pays_iid(trade_net_log, rng):
    tr = np.expm1(trade_net_log)
    if len(tr) < 2:
        return None
    means = np.empty(N_DRAWS)
    for i in range(0, N_DRAWS, 2000):
        k = min(2000, N_DRAWS - i)
        means[i:i + k] = tr[rng.integers(0, len(tr), (k, len(tr)))].mean(1)
    return float((1 + np.sum(means <= 0)) / (N_DRAWS + 1))


def p_pays_block(trade_net_log, rng, block=20):
    x = np.expm1(trade_net_log)
    n = len(x)
    if n < 2 * block:
        return None
    nb = int(np.ceil(n / block))
    means = np.empty(N_DRAWS)
    off = np.arange(block)
    for i in range(0, N_DRAWS, 250):
        k = min(250, N_DRAWS - i)
        st = rng.integers(0, n - block + 1, (k, nb))
        idx = (st[:, :, None] + off[None, None, :]).reshape(k, -1)[:, :n]
        means[i:i + k] = x[idx].mean(1)
    return float((1 + np.sum(means <= 0)) / (N_DRAWS + 1))


def null_events(inst, anchors, group_of, cand_by_group, shape, cost, rng, obs):
    """each strategy anchor is replaced by a random candidate anchor of its group, same window shape and costs"""
    cum = np.r_[0.0, np.cumsum(np.where(inst.valid, inst.seg, 0.0))]
    total = np.full(N_DRAWS, len(anchors) * (np.log(1.0 / (1.0 + cost)) + np.log(1.0 - cost)))
    count = {}
    for a in anchors:
        count[group_of(a)] = count.get(group_of(a), 0) + 1
    for g, cnt in count.items():
        cands = cand_by_group.get(g) or []
        if not cands:
            continue
        ws = np.array([cum[shape(u)[1] + 1] - cum[shape(u)[0]] for u in cands])
        total += ws[rng.integers(0, len(cands), (N_DRAWS, cnt))].sum(1)
    return p_from(total, obs)


def null_shift(x, m, per_unit_trades, cost, rng, obs):
    """circular shift of the in-market mask m over x (the eligible units' log returns), offsets >= MIN_SHIFT"""
    n = len(x)
    if n < 2 * MIN_SHIFT + 2 or m.sum() == 0:
        return None
    corr = np.real(np.fft.ifft(np.fft.fft(x) * np.conj(np.fft.fft(m.astype(float)))))
    trades = int(m.sum()) if per_unit_trades else max(int(np.sum(m & ~np.roll(m, 1))), 1)
    k = rng.integers(MIN_SHIFT, n - MIN_SHIFT + 1, N_DRAWS)
    null = corr[k] + trades * (np.log(1.0 / (1.0 + cost)) + np.log(1.0 - cost))
    return p_from(null, obs)


# ---------------------------------------------------------------- periods and events
def periods_for(inst, family, final, end):
    a0, a1, b0 = FAMILY[family]
    out = {}
    if a0 is not None and inst.bounds(a0, a1):
        out["A"] = inst.bounds(a0, a1)
    if inst.bounds(b0, B_END):
        out["B"] = inst.bounds(b0, B_END)
    if final:
        if inst.bounds(H_START, end):
            out["H"] = inst.bounds(H_START, end)
        if inst.bounds(b0, end):
            out["B+H"] = inst.bounds(b0, end)
    out["ALL"] = inst.bounds("1900-01-01", end)
    return out


def event_days(inst, dates):
    """trading-day index of each event date (moved to the next trading day if the market was closed)"""
    out, moved = [], 0
    for d in dates:
        i = inst.day_of(d)
        if i is None or d < inst.dates[0]:
            continue
        moved += inst.dates[i] != d
        out.append(i)
    return sorted(set(out)), int(moved)


def run(args):
    t0 = time.time()
    C, R = Path(args.clean), Path(args.repo)
    final = args.stage == "final"
    end_all = "2099-12-31" if final else B_END
    tbill = pd.read_csv(C / "DTB3.csv")
    stocks = {t: load_stock(C, t, end_all, tbill) for t in ["SPY", "QQQ", "IWM"]}
    spx = load_spx(C, end_all)
    coins = {c: load_coin(C, c, end_all) for c in ["BTC", "SOL"]}
    vix = pd.read_csv(C / "VIX.csv")
    fng = pd.read_csv(C / "FNG.csv")
    fomc = pd.read_csv(R / "data" / "fomc_dates.csv")["announcement_date"].tolist()
    cpi = pd.read_csv(R / "data" / "cpi_dates.csv")["release_date"].tolist()
    jobs = pd.read_csv(R / "data" / "jobs_dates.csv")["release_date"].tolist()
    results = {}
    meta = {"stage": args.stage, "k": K, "bar": BAR, "n_draws": N_DRAWS, "seed": SEED,
            "costs": {"stock_side": C_STOCK, "stock_stress_side": C_STRESS, "crypto_side": C_CRYPTO},
            "event_days_moved": {}, "data_end": {}}

    def rng_for(name, per):
        return np.random.default_rng(SEED + zlib.crc32(f"{name}|{per}".encode()) % 1_000_000)

    def add(name, family, inst, rule, kind, mask_for, null_fn):
        """mask_for(d0, d1) -> the strategy's segment mask for that period"""
        res = {"family": family, "inst": inst.name, "rule": rule, "kind": kind, "periods": {}}
        stress = C_STRESS if (inst.spd == 2 or inst.name == "SPX") else None
        for per, (d0, d1) in periods_for(inst, family, final, inst.dates[-1]).items():
            m = mask_for(d0, d1)
            ev = evaluate(inst, m, d0, d1, inst.cost, stress)
            tl = ev.pop("_trade_net_log")
            if per != "ALL" and len(tl) > 0:
                ev["p_main"] = null_fn(m, d0, d1, tl, rng_for(name, per))
                ev["p_pays"] = ev["p_main"] if kind == "always" else p_pays_iid(tl, rng_for(name, per + "pays"))
            res["periods"][per] = ev
        results[name] = res
        print(f"{time.time() - t0:7.1f}s {name}", file=sys.stderr, flush=True)

    def inside(inst, w, d0, d1):
        return (w[0] >= inst.spd * d0 and w[1] < inst.spd * (d1 + 1)
                and bool(inst.valid[w[0]:w[1] + 1].all()))

    def add_events(name, family, inst, rule, anchors, shape, group_of, pool, excl=frozenset()):
        wins_all = [(int(a), shape(int(a))) for a in anchors]

        def mask_for(d0, d1):
            return mask_from_windows(inst, [w for a, w in wins_all if inside(inst, w, d0, d1)])

        def null_fn(m, d0, d1, tl, rng):
            es = [a for a, w in wins_all if inside(inst, w, d0, d1)]
            cands = {g: [u for u in v if u not in excl and inside(inst, shape(u), d0, d1)]
                     for g, v in pool.items()}
            return null_events(inst, es, group_of, cands, shape, inst.cost, rng, float(tl.sum()))
        add(name, family, inst, rule, "events", mask_for, null_fn)

    def add_mask(name, family, inst, rule, mask, pos_all, per_unit, kind="mask"):
        """pos_all: the eligible segments (nights for S1, days for the coins); circular-shift null over them"""
        def mask_for(d0, d1):
            return mask

        def null_fn(m, d0, d1, tl, rng):
            if kind == "always":
                return p_pays_block(tl, rng)
            pos = pos_all[(pos_all >= inst.spd * d0) & (pos_all < inst.spd * (d1 + 1))]
            pos = pos[inst.valid[pos]]
            return null_shift(inst.seg[pos], m[pos], per_unit, inst.cost, rng, float(tl.sum()))
        add(name, family, inst, rule, kind, mask_for, null_fn)

    def groups(inst, keys):
        out = {}
        for i, k in enumerate(keys):
            out.setdefault(k, []).append(i)
        return out

    # ---- stocks
    for t, inst in stocks.items():
        n = inst.n
        meta["data_end"][t] = str(inst.dates[-1])
        above = sma_above(inst.close)
        vv = pd.merge_asof(pd.DataFrame({"date": pd.to_datetime(inst.dates)}),
                           vix.assign(date=pd.to_datetime(vix["date"])), on="date", direction="backward")["vix"]
        calm = vv.to_numpy(float) < 20.0
        night_seg, day_seg = np.arange(0, 2 * n, 2), np.arange(1, 2 * n, 2)

        # S1 (night t held if the filter read at the close of t-2 passed), S2
        for fk, fv in [("", None), ("+F1", above), ("+F2", calm)]:
            m = np.zeros(2 * n, bool)
            m[night_seg] = True if fv is None else lag(fv, 2)
            add_mask(f"S1 Night {t}{fk}", "night", inst, "S1" + fk, m & inst.valid, night_seg, True,
                     "always" if fv is None else "mask")
        m = np.zeros(2 * n, bool)
        m[day_seg] = True
        add_mask(f"S2 Day {t}", "night", inst, "S2", m & inst.valid, day_seg, True, "always")

        # S3 turn of the month: anchor = entry day (the day before the month's last trading day)
        ym = pd.Series(inst.dates).str[:7].to_numpy()
        last_idx = np.where(ym != np.append(ym[1:], "x"))[0][:-1]   # the data's last month may be incomplete
        entries = last_idx - 1
        months = groups(inst, ym)
        sh_tom = lambda u, inst=inst: cc_window(inst, u + 1, u + 4)
        for fk, fv in [("", None), ("+F1", above), ("+F2", calm)]:
            es = list(entries) if fv is None else [e for e in entries if e >= 1 and fv[e - 1]]
            add_events(f"S3 TOM {t}{fk}", "tom", inst, "S3" + fk, es, sh_tom, lambda a, ym=ym: ym[a], months)

        # FOMC, CPI, jobs: anchor = event day d; random days from the same calendar year
        yr = pd.Series(inst.dates).str[:4].to_numpy()
        years = groups(inst, yr)
        g_year = lambda a, yr=yr: yr[a]
        sh_cc = lambda u, inst=inst: cc_window(inst, u, u)
        sh_2 = lambda u: (2 * (u - 1) + 1, 2 * u + 1)
        sh_id = lambda u: (2 * u + 1, 2 * u + 1)
        fd, moved = event_days(inst, fomc)
        meta["event_days_moved"][f"FOMC {t}"] = moved
        fset = frozenset(fd)
        for fk, fv in [("", None), ("+F1", above), ("+F2", calm)]:
            ds = fd if fv is None else [d for d in fd if d >= 2 and fv[d - 2]]
            add_events(f"S4 FOMC-1 {t}{fk}", "fomc", inst, "S4" + fk, ds, sh_cc, g_year, years, fset)
        add_events(f"S5 FOMC-2 {t}", "fomc", inst, "S5", fd, sh_2, g_year, years, fset)

        gap = inst.seg[0::2]
        for ename, edates, codes in [("CPI", cpi, ("S6", "S7", "S8")), ("Jobs", jobs, ("S9", "S10", "S11"))]:
            ed, moved = event_days(inst, edates)
            meta["event_days_moved"][f"{ename} {t}"] = moved
            eset = frozenset(ed)
            add_events(f"{codes[0]} {ename} day {t}", "macro", inst, codes[0], ed, sh_cc, g_year, years, eset)
            up = [d for d in ed if d >= 1 and inst.valid[2 * d] and gap[d] > 0]
            dn = [d for d in ed if d >= 1 and inst.valid[2 * d] and gap[d] < 0]
            add_events(f"{codes[1]} {ename} follow {t}", "macro", inst, codes[1], up, sh_id, g_year, years, eset)
            add_events(f"{codes[2]} {ename} fade {t}", "macro", inst, codes[2], dn, sh_id, g_year, years, eset)

    # SPX turn of the month (close only)
    meta["data_end"]["SPX"] = str(spx.dates[-1])
    ym_spx = pd.Series(spx.dates).str[:7].to_numpy()
    last_spx = np.where(ym_spx != np.append(ym_spx[1:], "x"))[0][:-1]
    add_events("S3 TOM SPX", "tom", spx, "S3", list(last_spx - 1), lambda u: cc_window(spx, u + 1, u + 4),
               lambda a: ym_spx[a], groups(spx, ym_spx))

    # ---- crypto
    fng_s = fng.set_index("date")["fng"]
    for cname, inst in coins.items():
        n = inst.n
        meta["data_end"][cname] = str(inst.dates[-1])
        dow = inst.dt.day_of_week.to_numpy()  # Monday 0
        week = (inst.dt - pd.to_timedelta(dow, unit="D")).strftime("%Y-%m-%d").to_numpy()
        weeks = groups(inst, week)
        g_week = lambda a, week=week: week[a]
        all_days = np.arange(n)
        trend_ok = lag(sma_above(inst.close), 1)   # read at the close of D-1
        names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for w in range(7):
            add_events(f"C{w + 1} {names[w]} {cname}", "dow", inst, f"C{w + 1}", list(np.where(dow == w)[0]),
                       lambda u: (u, u), g_week, weeks)
        sats = np.where(dow == 5)[0]
        add_events(f"C8 Weekend {cname}", "dow", inst, "C8", list(sats), lambda u: (u, u + 1), g_week, weeks)
        m8 = np.zeros(n, bool)
        for s in sats:
            if s + 1 < n and trend_ok[s]:
                m8[s:s + 2] = True
        add_mask(f"C8 Weekend {cname}+F3", "dow", inst, "C8+F3", m8, all_days, False)

        # Fear & Greed: the value dated D-1, carried forward up to 3 days
        full = pd.date_range(fng_s.index.min(), fng_s.index.max()).strftime("%Y-%m-%d")
        v = fng_s.reindex(full).ffill(limit=3)
        prev = pd.Series((inst.dt - pd.Timedelta(days=1)).strftime("%Y-%m-%d")).map(v).to_numpy(float)
        has = ~np.isnan(prev)
        fear = has & (np.nan_to_num(prev, nan=50.0) < 25)
        greed = has & (np.nan_to_num(prev, nan=50.0) > 75)
        m10 = np.zeros(n, bool)
        state = False
        for i in range(n):
            if has[i]:
                if not state and fear[i]:
                    state = True
                elif state and greed[i]:
                    state = False
            m10[i] = state
        add_mask(f"C9 Fear-in {cname}", "fng", inst, "C9", fear, all_days, False)
        add_mask(f"C10 Fear-to-greed {cname}", "fng", inst, "C10", m10, all_days, False)
        add_mask(f"C9 Fear-in {cname}+F3", "fng", inst, "C9+F3", fear & trend_ok, all_days, False)

    # ---- descriptive: macro and FOMC days against other days
    macro = {}
    cost_log = np.log((1 - C_STOCK) / (1 + C_STOCK))
    for t, inst in stocks.items():
        n = inst.n
        night, day = inst.seg[0::2], inst.seg[1::2]
        ok = inst.valid[0::2]
        cc = night + day
        for ename, edates in [("CPI", cpi), ("Jobs", jobs), ("FOMC", fomc)]:
            ed, _ = event_days(inst, edates)
            isev = np.zeros(n, bool)
            isev[ed] = True
            fam = "fomc" if ename == "FOMC" else "macro"
            for per, (d0, d1) in periods_for(inst, fam, final, inst.dates[-1]).items():
                sel = np.zeros(n, bool)
                sel[d0:d1 + 1] = True
                sel &= ok
                e_, o_ = sel & isev, sel & ~isev
                if e_.sum() == 0:
                    continue

                def cont(s):
                    nz = s & (night != 0)
                    return float((np.sign(night[nz]) == np.sign(day[nz])).mean())

                def fol(s):
                    x = day[s & (night > 0)]
                    return float(np.expm1(x + cost_log).mean() * 100) if len(x) else None
                macro[f"{ename} {t} {per}"] = {
                    "n_event_days": int(e_.sum()),
                    "share_up_event": float((cc[e_] > 0).mean()), "share_up_other": float((cc[o_] > 0).mean()),
                    "mean_cc_event_pct": float(np.expm1(cc[e_]).mean() * 100),
                    "mean_cc_other_pct": float(np.expm1(cc[o_]).mean() * 100),
                    "mean_abs_cc_event_pct": float(np.abs(np.expm1(cc[e_])).mean() * 100),
                    "mean_abs_cc_other_pct": float(np.abs(np.expm1(cc[o_])).mean() * 100),
                    "mean_abs_gap_event_pct": float(np.abs(np.expm1(night[e_])).mean() * 100),
                    "mean_abs_gap_other_pct": float(np.abs(np.expm1(night[o_])).mean() * 100),
                    "gap_and_day_same_sign_event": cont(e_), "gap_and_day_same_sign_other": cont(o_),
                    "follow_rule_event_net_pct": fol(e_), "follow_rule_other_days_net_pct": fol(o_)}

    # ---- verdicts (final stage only)
    verdict = {}
    if final:
        for name, r in results.items():
            p, h = r["periods"].get("B+H"), r["periods"].get("H")
            if not p or p.get("p_main") is None:
                verdict[name] = {"passes_bar": False, "works": False, "worth": False, "fragile": False,
                                 "p_main": None, "note": "no test"}
                continue
            passes = p["p_main"] < BAR
            works = bool(passes and (p["mean_net_trade_pct"] or 0) > 0 and h is not None
                         and (h.get("mean_net_trade_pct") or 0) > 0)
            worth = bool(works and p["cagr_pct"] > p["bh_same_risk_cagr_pct"])
            fragile = bool(works and "stress" in p and (p["stress"]["mean_net_trade_pct"] or 0) <= 0)
            verdict[name] = {"passes_bar": bool(passes), "works": works, "worth": worth, "fragile": fragile,
                             "p_main": p["p_main"]}
    meta["variants"] = len(results)
    meta["seconds"] = round(time.time() - t0, 1)
    out = {"meta": meta, "variants": results, "macro": macro, "verdict": verdict}
    path = R / f"results_{args.stage}.json"
    json.dump(out, open(path, "w"), indent=1, default=float)
    print(f"wrote {path}: {len(results)} variants in {meta['seconds']} s", file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clean", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--stage", choices=["pre", "final"], required=True)
    run(ap.parse_args())
