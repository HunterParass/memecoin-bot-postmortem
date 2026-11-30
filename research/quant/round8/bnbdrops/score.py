"""Score the BNB airdrop yield and the five variants, as fixed in PLAN.md.

  --stage discovery   drops sold before 2023-12-01 and the months Sep 2020 - Nov 2023 only; fits X for V4 and
                      writes frozen.json. Nothing after Nov 30, 2023 is computed.
  --stage holdout     everything (needs frozen.json): yields by year, the holds, V1-V5, nulls, sensitivities;
                      writes results.json and yields.csv.

Usage: python -I score.py --compact <scratch>/compact --stage discovery|holdout
"""
import argparse
import bisect
import csv
import datetime as dt
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DAY = 86400
UTC = dt.timezone.utc
HOLD_START = dt.date(2023, 12, 1)
LAST_DAY = dt.date(2026, 11, 29)
FULL_START = dt.date(2020, 9, 1)
HODLER_START = dt.date(2024, 7, 1)
V4_FIT = (dt.date(2021, 1, 1), dt.date(2023, 11, 30))
X_GRID = (0, 2.5, 5, 7.5, 10, 15, 20, 30, 40, 60)
K = 5
ALPHA = 0.05 / K
NBOOT, BLOCK, SEED = 10_000, 3, 20261130
COST = {"first_hour": 0.001 + 0.005, "later": 0.001 + 0.002, "buy": 0.001 + 0.0005}
NOT_SPLIT = {"BEL", "WING"}
MEMES = {"MEME", "DOGS", "1000CAT", "PENGU"}
START_USD = 2000.0


def tsd(s):
    return int(dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=UTC).timestamp()) if s else None


def day_of(t):
    return dt.datetime.fromtimestamp(t, UTC).date()


def read_series(fn):
    out = {}
    with open(fn) as f:
        for r in csv.DictReader(f):
            out[int(r["t"])] = (float(r["c"]), float(r["v"]))
    return out


def read_daily(fn):
    return {day_of(t): c for t, (c, v) in read_series(fn).items()}


class Minutes:
    """1-minute closes; price_at(tau) = the last trade before tau (the close of the bar [tau - 60 s, tau))."""

    def __init__(self, series, bnb=None):
        ts = sorted(t for t, (c, v) in series.items() if v > 0)
        self.t = ts
        self.c = [series[t][0] for t in ts]
        self.bnb = bnb

    def price_at(self, tau):
        i = bisect.bisect_left(self.t, tau - 59) - 1  # bars opening at or before tau - 60
        if i < 0:
            return None
        p = self.c[i]
        if self.bnb is not None:
            p *= self.bnb.price_at(tau)
        return p


def split_weights(drops):
    """Binance's equal-split rule for overlapping Launchpools: per farm day, 1 / (BNB pools running that day)."""
    pools = [(tsd(r["accrual_start_utc"]), tsd(r["accrual_end_utc"]), r) for r in drops
             if r["program"] == "launchpool"]
    w = {}
    for s, e, r in pools:
        if r["token"] in NOT_SPLIT:
            w[r["key"]] = [1.0] * len(range(s, e, DAY))
            continue
        w[r["key"]] = [1.0 / max(1, sum(1 for s2, e2, r2 in pools if s2 <= d < e2 and r2["token"] not in NOT_SPLIT))
                       for d in range(s, e, DAY)]
    return w


def load(compact):
    drops = list(csv.DictReader(open(os.path.join(HERE, "drops.csv"), encoding="utf-8")))
    log = {r["key"]: r for r in csv.DictReader(open(os.path.join(HERE, "fetch_log.csv"), encoding="utf-8"))}
    for r in drops:
        r["key"] = f"{r['token']}_{r['round']}_{r['announce_utc'][:10]}"
        r["log"] = log.get(r["key"], {})
    daily = {s: read_daily(os.path.join(compact, f"daily_{s}USDT.csv")) for s in ("BNB", "BTC", "SOL")}
    return [r for r in drops if r["included"] == "True"], daily


def token_data(compact, r, daily):
    """(T1, Minutes, {date: close in $}) for a drop, or None when it has no Binance spot market."""
    lg = r["log"]
    if not lg.get("t1"):
        return None
    sym = lg["symbol"]
    t1 = tsd(lg["t1"])
    base = os.path.join(compact, f"tok_{r['key']}")
    bnbm = None
    if sym.endswith("BNB"):
        bnbm = Minutes(read_series(base + "_bnb1m.csv"))
    mins = Minutes(read_series(base + "_1m.csv"), bnbm)
    d1 = read_daily(base + "_1d.csv")
    if sym.endswith("BNB"):
        d1 = {d: c * daily["BNB"][d] for d, c in d1.items() if d in daily["BNB"]}
    return t1, mins, d1


def accruals(r, t1, weights, scale=1.0):
    """Tokens per BNB held: (amount paid before T1, {UTC day: amount accrued after T1 or paid while trading})."""
    ann = tsd(r["announce_utc"])
    if r["program"] != "launchpool":
        amount = float(r["per_bnb_tokens"]) * scale
        if t1 >= ann - 3600:  # first trade after the announcement: the first-hour rule
            return amount, {}
        return 0.0, {day_of(ann) + dt.timedelta(days=1): amount}  # already trading: the next day's close
    s, e = tsd(r["accrual_start_utc"]), tsd(r["accrual_end_utc"])
    w = weights[r["key"]]
    rate = float(r["reward_to_bnb"]) / float(r["eligible_bnb"]) / ((e - s) / 3600) * scale
    pre, post = 0.0, {}
    for h in range(s, e, 3600):
        amt = rate * w[(h - s) // DAY] * min(3600, e - h) / 3600
        if h + 3600 <= t1:
            pre += amt
        else:
            d = day_of(h)
            post[d] = post.get(d, 0.0) + amt
    return pre, post


def close_on_or_after(d1, d):
    """The token's daily close on day d, else on the next day it traded (within 10 days)."""
    for i in range(10):
        dd = d + dt.timedelta(days=i)
        if dd in d1:
            return dd, d1[dd]
    return None, None


def sell(acc, tok, rule, k_random=None, cost_override=None):
    """Sales per BNB held: list of (sale time, sale date, $ gross, $ net).

    rule: 'first_hour' (main) or 'day1' (V3). k_random: a minute offset 1..1440 replacing the first-hour sale.
    Daily amounts whose day closes before that sale are sold with it; the rest at their day's close."""
    cost = dict(COST, **(cost_override or {}))
    pre, post = acc
    t1, mins, d1 = tok
    if k_random is not None:
        t_pre, c_pre = t1 + 60 * k_random, (cost["first_hour"] if k_random <= 60 else cost["later"])
    elif rule == "day1":
        t_pre, c_pre = t1 + DAY, cost["later"]
    else:
        t_pre, c_pre = t1 + 3600, cost["first_hour"]
    ev, batch = [], pre
    for d in sorted(post):
        t_close = int(dt.datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp()) + DAY
        if t_close <= t_pre:
            batch += post[d]
            continue
        dd, px = close_on_or_after(d1, d)
        if dd is not None:
            t_sale = int(dt.datetime(dd.year, dd.month, dd.day, tzinfo=UTC).timestamp()) + DAY
            ev.append((t_sale, dd, post[d] * px, post[d] * px * (1 - cost["later"])))
    if batch > 0:
        p = mins.price_at(t_pre)
        ev.append((t_pre, day_of(t_pre - 1), batch * p, batch * p * (1 - c_pre)))
    return sorted(ev)


def sale_events(r, tok, rule, weights, k_random=None, scale=1.0, cost_override=None):
    """The drop's sales per BNB held. scale multiplies the tokens per BNB (sensitivities)."""
    return sell(accruals(r, tok[0], weights, scale), tok, rule, k_random, cost_override)


def yields_from_events(events, bnb):
    """[(date, yield per BNB as a fraction of BNB's close that day, key, program)]."""
    out = []
    for key, prog, ev in events:
        for t, d, gross, net in ev:
            if d in bnb:
                out.append((d, net / bnb[d], key, prog, gross / bnb[d]))
    return out


def daily_dates(d0, d1):
    d = d0
    while d <= d1:
        yield d
        d += dt.timedelta(days=1)


def simulate(daily, ylist, d0, d1, asset="BNB", with_drops=True, stake=0.0):
    """Daily values of $2,000 bought at the close of the day before d0. Drops' net proceeds buy BNB that day."""
    px = daily[asset]
    start = d0 - dt.timedelta(days=1)
    units = START_USD * (1 - COST["buy"]) / px[start]
    add = {}
    if with_drops:
        for d, y, *_ in ylist:
            add[d] = add.get(d, 0.0) + y * (1 - COST["buy"])
    vals = {start: START_USD}
    for d in daily_dates(d0, d1):
        if d not in px:
            continue
        if stake:
            units *= (1 + stake) ** (1 / 365)
        units *= 1 + add.get(d, 0.0)
        vals[d] = units * px[d]
    return vals


def month_ends(vals):
    """Monthly returns (calendar months) from daily values whose first key is the day before the window."""
    ds = sorted(vals)
    out, prev, last_m = [], vals[ds[0]], None
    ends = []
    for i, d in enumerate(ds[1:], 1):
        nxt = ds[i + 1] if i + 1 < len(ds) else None
        if nxt is None or (nxt.year, nxt.month) != (d.year, d.month):
            ends.append(d)
    for d in ends:
        out.append(vals[d] / prev - 1)
        prev = vals[d]
        last_m = d
    return np.array(out), ends, last_m


def cagr(x, axis=-1):
    x = np.asarray(x)
    return np.exp(np.log1p(x).sum(axis=axis) * 12 / x.shape[axis]) - 1


def sharpe(x, axis=-1):
    x = np.asarray(x)
    sd = x.std(axis=axis, ddof=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(sd > 0, x.mean(axis=axis) / sd * np.sqrt(12), 0.0)


def max_dd(vals):
    v = np.array([vals[d] for d in sorted(vals)])
    return float((v / np.maximum.accumulate(v) - 1).min())


def boot_idx(n, seed=SEED):
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(n / BLOCK))
    starts = rng.integers(0, n, size=(NBOOT, nb))
    return ((starts[:, :, None] + np.arange(BLOCK)[None, None, :]) % n).reshape(NBOOT, -1)[:, :n]


def bootstrap(a, b, kind="ret_sharpe"):
    """Paired circular block bootstrap over months; centred one-sided P and the uncentred share (gap <= 0)."""
    a, b = np.asarray(a), np.asarray(b)
    idx = boot_idx(len(a))
    out = {}
    if kind == "mean":
        d = float((a - b).mean())
        bs = (a[idx] - b[idx]).mean(axis=1)
        return {"gap_mean_monthly": d, "P": float((1 + np.sum(bs - d >= d)) / (NBOOT + 1)),
                "uncentred_share_benchmark_as_good": float(np.mean(bs <= 0))}
    for name, f in (("cagr", cagr), ("sharpe", sharpe)):
        d = float(f(a) - f(b))
        bs = f(a[idx], axis=1) - f(b[idx], axis=1)
        out["gap_" + name] = d
        out["P_" + name] = float((1 + np.sum(bs - d >= d)) / (NBOOT + 1))
        out["uncentred_" + name] = float(np.mean(bs <= 0))
    return out


def summary(vals, months):
    r, ends, _ = months
    return {"cagr": float(cagr(r)), "sharpe": float(sharpe(r)), "max_drawdown": max_dd(vals),
            "end_usd": float(vals[max(vals)]), "months": len(r)}


def trailing_yield(ylist, d):
    lo = d - dt.timedelta(days=90)
    return sum(y for dd, y, *_ in ylist if lo < dd <= d) * 365 / 90


def switch_path(r_bnb, r_btc, states, prev_state):
    """Monthly returns of a BNB/BTC switch (state per month: 1 = BNB + drops, 0 = BTC), switch costs included."""
    out = []
    for i, s in enumerate(states):
        ret = (1 + (r_bnb[i] if s else r_btc[i]))
        if s != prev_state:
            ret *= (1 - COST["buy"]) ** 2
        out.append(ret - 1)
        prev_state = s
    return np.array(out)


def v4_states(ylist, ends_prev, x):
    """State for each month from the trailing yield at the previous month end."""
    return [1 if trailing_yield(ylist, d) >= x / 100 else 0 for d in ends_prev]


def month_window(r, ends, d0, d1):
    m = [i for i, e in enumerate(ends) if d0 <= e <= d1]
    return r[m], [ends[i] for i in m]


def build(drops, daily, compact, end, rule="first_hour", **kw):
    weights = split_weights(drops)
    events, missing = [], []
    for r in drops:
        if day_of(min(tsd(r["accrual_start_utc"]), tsd(r["announce_utc"]))) > end:
            continue  # nothing of this drop can be sold by the stage's end: its prices are not even read
        tok = token_data(compact, r, daily)
        if tok is None:
            missing.append(r["key"])
            continue
        sc = kw.get("scale_fn", lambda r: 1.0)(r)
        ev = sale_events(r, tok, rule, weights, scale=sc, cost_override=kw.get("cost_override"))
        ev = [e for e in ev if e[1] <= end]
        events.append((r["key"], r["program"], ev))
    return events, missing


def run(compact, stage):
    drops, daily = load(compact)
    end = HOLD_START - dt.timedelta(days=1) if stage == "discovery" else LAST_DAY
    events, missing = build(drops, daily, compact, end)
    ylist = yields_from_events(events, daily["BNB"])
    res = {"stage": stage, "missing_market": missing, "n_drops": len(drops)}

    # yields by year and program
    by_year = {}
    for d, y, key, prog, gy in ylist:
        b = by_year.setdefault(d.year, {"total": 0.0, "launchpool": 0.0, "hodler": 0.0, "megadrop": 0.0,
                                        "drops": set(), "compound": 1.0})
        b["total"] += y
        b[prog] += y
        b["drops"].add(key)
        b["compound"] *= 1 + y
    res["yield_by_year"] = {yr: {k: (len(v) if k == "drops" else (v - 1 if k == "compound" else v))
                                 for k, v in b.items()} for yr, b in sorted(by_year.items())}

    # the holds over the window(s) of this stage
    d_end = end
    full = {
        "bnb_drops": simulate(daily, ylist, FULL_START, d_end),
        "bnb": simulate(daily, ylist, FULL_START, d_end, with_drops=False),
        "btc": simulate(daily, ylist, FULL_START, d_end, asset="BTC", with_drops=False),
        "sol_staked": simulate(daily, ylist, FULL_START, d_end, asset="SOL", with_drops=False, stake=0.05),
    }
    mfull = {k: month_ends(v) for k, v in full.items()}

    def window(d0, d1, ylist_w=None):
        yl = ylist if ylist_w is None else ylist_w
        sims = {
            "bnb_drops": simulate(daily, yl, d0, d1),
            "bnb": simulate(daily, yl, d0, d1, with_drops=False),
            "btc": simulate(daily, yl, d0, d1, asset="BTC", with_drops=False),
            "sol_staked": simulate(daily, yl, d0, d1, asset="SOL", with_drops=False, stake=0.05),
        }
        ms = {k: month_ends(v) for k, v in sims.items()}
        return sims, ms

    res["windows"] = {}
    wins = {"full": (FULL_START, d_end), "discovery": (FULL_START, min(d_end, HOLD_START - dt.timedelta(days=1)))}
    if stage == "holdout":
        wins["holdout"] = (HOLD_START, LAST_DAY)
        wins["hodler_era"] = (HODLER_START, LAST_DAY)
    for name, (d0, d1) in wins.items():
        sims, ms = window(d0, d1)
        res["windows"][name] = {k: summary(sims[k], ms[k]) for k in sims}
        res["windows"][name]["vs_btc"] = bootstrap(ms["bnb_drops"][0], ms["btc"][0])
        res["windows"][name]["vs_bnb"] = bootstrap(ms["bnb_drops"][0], ms["bnb"][0], kind="mean")
        res["windows"][name]["sol_vs_bnb_drops"] = bootstrap(ms["sol_staked"][0], ms["bnb_drops"][0])
        res["windows"][name]["start"], res["windows"][name]["end"] = str(d0), str(d1)

    # V4: fit X on Jan 2021 - Nov 2023 (decisions at the previous month end)
    r_bnbd, ends, _ = mfull["bnb_drops"]
    r_btc, _, _ = mfull["btc"]
    prev_end = {e: (ends[i - 1] if i else FULL_START - dt.timedelta(days=1)) for i, e in enumerate(ends)}
    fit = {}
    mi = [i for i, e in enumerate(ends) if V4_FIT[0] <= e <= V4_FIT[1]]
    for x in X_GRID:
        st = v4_states(ylist, [prev_end[ends[i]] for i in mi], x)
        path = switch_path(r_bnbd[mi], r_btc[mi], st, prev_state=st[0])
        fit[x] = {"sharpe": float(sharpe(path)), "cagr": float(cagr(path)), "months_in_bnb": int(sum(st))}
    best = max(X_GRID, key=lambda x: (round(fit[x]["sharpe"], 10), -x))
    res["v4_fit"] = {"grid": fit, "x": best}
    if stage == "discovery":
        with open(os.path.join(HERE, "frozen.json"), "w") as f:
            json.dump({"v4_x_pct": best, "fit_months": f"{V4_FIT[0]} - {V4_FIT[1]}",
                       "written": dt.datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")}, f, indent=1)
        res["drops"] = drop_table(events, ylist, drops)
        return res

    frozen = json.load(open(os.path.join(HERE, "frozen.json")))
    x = frozen["v4_x_pct"]
    sims_h, ms_h = window(HOLD_START, LAST_DAY)
    rb, eh, _ = ms_h["bnb_drops"]
    rt, _, _ = ms_h["btc"]
    prev_h = [HOLD_START - dt.timedelta(days=1)] + eh[:-1]
    st = v4_states(ylist, prev_h, x)
    st_before = v4_states(ylist, [prev_end[e] for e in ends if e == HOLD_START - dt.timedelta(days=1)] or
                          [HOLD_START - dt.timedelta(days=1)], x)[0]
    # entering the holdout: the first month's state is bought at the start (both start from $2,000, cost paid once)
    path = switch_path(rb, rt, st, prev_state=st[0])
    v4 = {"x_pct": x, "months_in_bnb": int(sum(st)), "states": st, "state_before_holdout": st_before,
          "cagr": float(cagr(path)), "sharpe": float(sharpe(path)),
          "end_usd": float(START_USD * np.prod(1 + path))}
    v4.update(bootstrap(path, rt))
    rng = np.random.default_rng(11)
    m = int(sum(st))
    rand = []
    for _ in range(NBOOT):
        s = np.zeros(len(st), int)
        s[rng.choice(len(st), m, replace=False)] = 1
        rand.append(float(cagr(switch_path(rb, rt, list(s), prev_state=int(s[0])))))
    rand = np.array(rand)
    v4["P_random_timing"] = float((1 + np.sum(rand >= v4["cagr"])) / (NBOOT + 1))
    v4["random_timing_median_cagr"] = float(np.median(rand))
    res["v4"] = v4

    # V3: sold at the day-1 close
    ev3, _ = build(drops, daily, compact, end, rule="day1")
    y3 = yields_from_events(ev3, daily["BNB"])
    sims3, ms3 = window(HOLD_START, LAST_DAY, y3)
    res["v3"] = {k: summary(sims3[k], ms3[k]) for k in ("bnb_drops",)}
    res["v3"]["vs_btc"] = bootstrap(ms3["bnb_drops"][0], ms3["btc"][0])
    res["v3"]["yield_by_year"] = yearly(y3)

    # verdicts
    w = res["windows"]
    verdict = {}
    for name, blk in (("V1", w["holdout"]["vs_btc"]), ("V3", res["v3"]["vs_btc"]), ("V5", w["hodler_era"]["vs_btc"])):
        verdict[name] = passes(blk)
    v2 = w["holdout"]["vs_bnb"]
    verdict["V2"] = bool(v2["gap_mean_monthly"] > 0 and v2["P"] < ALPHA)
    verdict["V4"] = bool(passes(v4) and v4["P_random_timing"] < ALPHA)
    res["verdict"] = verdict
    res["alpha"] = ALPHA

    # random sale times within day 1 (first-hour sales only), holdout yield sum
    res["random_sale_null"] = random_sale_null(drops, daily, compact, ylist, y3)
    res["sensitivities"] = sensitivities(drops, daily, compact)
    res["drops"] = drop_table(events, ylist, drops, ev3=ev3, y3=y3)
    return res


def passes(blk):
    return bool(blk["gap_cagr"] > 0 and blk["gap_sharpe"] > 0 and blk["P_cagr"] < ALPHA and blk["P_sharpe"] < ALPHA)


def yearly(ylist):
    out = {}
    for d, y, *_ in ylist:
        out[d.year] = out.get(d.year, 0.0) + y
    return out


def random_sale_null(drops, daily, compact, ylist, y3):
    """Every first-hour sale re-timed to a random minute in (T1, T1 + 24 h]; the holdout's summed yield per draw."""
    weights = split_weights(drops)
    rng = np.random.default_rng(7)
    ndraw = 1000
    bnb = daily["BNB"]

    def hold(yl):
        return sum(y for d, y, *_ in yl if HOLD_START <= d <= LAST_DAY)

    base_first, base_day1 = hold(ylist), hold(y3)
    sums = np.zeros(ndraw)
    for r in drops:
        tok = token_data(compact, r, daily)
        if tok is None:
            continue
        acc = accruals(r, tok[0], weights)
        ks = rng.integers(1, 1441, size=ndraw)
        cache = {}
        for i, k in enumerate(ks):
            if k not in cache:
                ev = sell(acc, tok, "first_hour", k_random=int(k))
                cache[k] = sum(net / bnb[d] for t, d, g, net in ev if HOLD_START <= d <= LAST_DAY and d in bnb)
            sums[i] += cache[k]
    return {"holdout_yield_first_hour": base_first, "holdout_yield_day1_close": base_day1,
            "random_median": float(np.median(sums)), "random_p10": float(np.percentile(sums, 10)),
            "random_p90": float(np.percentile(sums, 90)),
            "share_random_at_least_first_hour": float(np.mean(sums >= base_first)),
            "share_random_at_least_day1": float(np.mean(sums >= base_day1)), "draws": ndraw}


def sensitivities(drops, daily, compact):
    end = LAST_DAY
    out = {}
    cases = {
        "stress_slippage_x2": {"cost_override": {"first_hour": 0.001 + 0.010, "later": 0.001 + 0.004}},
        "hodler_bnb_plus25": {"scale_fn": lambda r: 1 / 1.25 if r["program"] == "hodler" else 1.0},
        "hodler_bnb_minus25": {"scale_fn": lambda r: 1 / 0.75 if r["program"] == "hodler" else 1.0},
        "megadrop_x2": {"scale_fn": lambda r: 2.0 if r["program"] == "megadrop" else 1.0},
        "no_launchpool_split": {"scale_fn": lambda r: (1 / float(r["split_weight"])) if r["program"] ==
                                "launchpool" else 1.0},
        "without_4_memecoins": {"scale_fn": lambda r: 0.0 if r["token"] in MEMES else 1.0},
    }
    for name, kw in cases.items():
        ev, _ = build(drops, daily, compact, end, **kw)
        yl = yields_from_events(ev, daily["BNB"])
        sims = simulate(daily, yl, HOLD_START, LAST_DAY)
        r, _, _ = month_ends(sims)
        out[name] = {"holdout_cagr": float(cagr(r)), "holdout_sharpe": float(sharpe(r)),
                     "end_usd": float(sims[max(sims)]), "yield_by_year": yearly(yl)}
    # practical size: $2,000 of BNB at the holdout start; drops worth < $5 are swept at a 2% fee
    ev, _ = build(drops, daily, compact, end)
    yl = yields_from_events(ev, daily["BNB"])
    units = START_USD * (1 - COST["buy"]) / daily["BNB"][HOLD_START - dt.timedelta(days=1)]
    small, yl2 = 0, []
    for d, y, key, prog, gy in sorted(yl):
        if d < HOLD_START:
            continue
        usd = units * y * daily["BNB"][d]
        if usd < 5:
            small += 1
            y = gy * (1 - 0.02)
        units *= 1 + y * (1 - COST["buy"])
        yl2.append((d, y, key, prog, gy))
    sims = simulate(daily, yl2, HOLD_START, LAST_DAY)
    r, _, _ = month_ends(sims)
    out["practical_2000_dust"] = {"holdout_cagr": float(cagr(r)), "end_usd": float(sims[max(sims)]),
                                  "sales_under_5usd": small, "sales": len(yl2)}
    return out


def drop_table(events, ylist, drops, ev3=None, y3=None):
    meta = {r["key"]: r for r in drops}
    tot = {}
    for d, y, key, prog, gy in ylist:
        a = tot.setdefault(key, {"yield": 0.0, "first_sale": d, "last_sale": d})
        a["yield"] += y
        a["first_sale"] = min(a["first_sale"], d)
        a["last_sale"] = max(a["last_sale"], d)
    usd = {key: sum(net for t, d, g, net in ev) for key, prog, ev in events}
    y3t = {}
    for d, y, key, *_ in (y3 or []):
        y3t[key] = y3t.get(key, 0.0) + y
    rows = []
    for key, a in tot.items():
        r = meta[key]
        rows.append({"key": key, "program": r["program"], "token": r["token"], "round": r["round"],
                     "t1": r["log"].get("t1", ""), "symbol": r["log"].get("symbol", ""),
                     "first_sale": str(a["first_sale"]), "last_sale": str(a["last_sale"]),
                     "usd_per_bnb_net": usd.get(key, 0.0), "yield_pct_of_bnb": 100 * a["yield"],
                     "yield_pct_day1_close": (100 * y3t[key]) if key in y3t else "",
                     "eligible_bnb": float(r["eligible_bnb"])})
    rows.sort(key=lambda x: x["first_sale"])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compact", required=True)
    ap.add_argument("--stage", required=True, choices=["discovery", "holdout"])
    a = ap.parse_args()
    res = run(a.compact, a.stage)
    rows = res.pop("drops")
    fn = "yields_discovery.csv" if a.stage == "discovery" else "yields.csv"
    with open(os.path.join(HERE, fn), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})
    out = "results_discovery.json" if a.stage == "discovery" else "results.json"
    with open(os.path.join(HERE, out), "w") as f:
        json.dump(res, f, indent=1, default=str)
    print("wrote", out, fn)


if __name__ == "__main__":
    main()
