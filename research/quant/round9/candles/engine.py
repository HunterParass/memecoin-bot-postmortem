"""Markets, slots, the three rules, portfolios, the random-entry null and the block bootstrap (PLAN.md 3-7).

A market holds assets (bar arrays + signals) and, for a period, its slots: (asset, first bar, last bar, ends early).
A position held over bar k earns oo[k] = the asset's return from the open of bar k to the open of bar k+1 (plus a
dividend on an ex-date); a signal at the close of bar j acts from bar j+1.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import candles as K  # noqa: E402
import common as C  # noqa: E402
import data as D  # noqa: E402

COST = {"crypto": 0.0015, "stocks": 0.0003}
HOLDS = [1, 2, 3, 5, 10]
PERIODS = {
    "crypto": {"fit": ("2018-01-01", "2024-01-01"), "score": ("2024-01-01", "2026-12-01")},
    "stocks": {"fit": ("1993-02-01", "2016-01-01"), "score": ("2016-01-01", "2026-12-01")},
}


# ---------------------------------------------------------------------------------------------------------------
# markets

def _oo(o, c, t, div=None, cutoff_ms=D.GAP_CUT_MS):
    """Open-to-next-open return per bar (the last bar of a series, or before a long gap, uses its close)."""
    n = len(o)
    nxt = np.empty(n)
    nxt[:-1] = o[1:] + (div[1:] if div is not None else 0.0)
    nxt[-1] = c[-1]
    gap = np.zeros(n, bool)
    gap[:-1] = (t[1:] - t[:-1]) > cutoff_ms
    nxt[gap] = c[gap]
    return nxt / o - 1.0


def _cc(c, div=None):
    """Close-to-close return aligned to the bar held (bar k: close k-1 -> close k), for the trade-at-close variant."""
    out = np.zeros(len(c))
    out[1:] = (c[1:] + (div[1:] if div is not None else 0.0)) / c[:-1] - 1.0
    return out


def _cut(bars, until):
    """Drop bars at or after `until` (ms) before anything is computed (fit.py never sees the scored period)."""
    if until is None:
        return bars
    keep = bars["t"] < until
    return {k: (v[keep] if isinstance(v, np.ndarray) else [x for x, f in zip(v, keep) if f])
            for k, v in bars.items()}


def build_crypto(tf, until=None):
    """tf '4h' or '1d': assets for every base in universe.json, with signals (24/7 rules) and strict counts."""
    uni = D.universe()
    bases = sorted({b for cs in uni["years"].values() for c in cs for b in c["bases"]})
    assets = {}
    for b in bases:
        bars = D.binance_4h(b)
        if bars is None:
            continue
        if tf == "1d":
            bars = D.to_daily(bars)
        bars = _cut(bars, until)
        if len(bars["t"]) == 0:
            continue
        a = dict(bars)
        a["oo"] = _oo(a["o"], a["c"], a["t"])
        a["cc"] = _cc(a["c"])
        a["cash"] = np.zeros(len(a["o"]))
        a["sig"] = K.signals(a["o"], a["h"], a["l"], a["c"], crypto=True)
        a["sig_strict"] = K.signals(a["o"], a["h"], a["l"], a["c"], crypto=True, strict=True)
        assets[b] = a
    return {"kind": "crypto", "tf": tf, "assets": assets, "bar_ms": 4 * 3600_000 if tf == "4h" else D.DAY_MS,
            "per_year": 6 * 365.25 if tf == "4h" else 365.25}


def bad_open_years(a):
    """Calendar years with more than 2% days of a missing/non-positive open or open = high = low = close."""
    yrs = np.array([d[:4] for d in a["date"]])
    bad = ~np.isfinite(a["o"]) | (a["o"] <= 0) | ((a["o"] == a["h"]) & (a["h"] == a["l"]) & (a["l"] == a["c"]))
    out = {}
    for y in np.unique(yrs):
        m = yrs == y
        out[str(y)] = float(bad[m].mean())
    return out, bad


def build_stocks(with_div=True, until=None):
    tb = D.tbill()
    tdates = sorted(tb)
    assets, info = {}, {}
    for t in ("SPY", "QQQ"):
        a = _cut(D.nasdaq(t), until)
        share, bad = bad_open_years(a)
        # widen high/low to include open and close (counted)
        lo = np.fmin(np.fmin(a["l"], a["o"]), a["c"])
        hi = np.fmax(np.fmax(a["h"], a["o"]), a["c"])
        widened = int(((lo < a["l"] * (1 - 1e-4)) | (hi > a["h"] * (1 + 1e-4))).sum())
        a["l"], a["h"] = lo, hi
        y = D.yahoo(t) if with_div else None
        div = np.zeros(len(a["o"]))
        if y is not None:
            idx = {d: i for i, d in enumerate(a["date"])}
            for d, v in y["div"].items():
                if d in idx:
                    div[idx[d]] += v
        a["div"] = div
        a["oo"] = _oo(a["o"], a["c"], a["t"], div, cutoff_ms=10 * D.DAY_MS)
        a["cc"] = _cc(a["c"], div)
        # cash: the latest published T-bill rate on or before the date, / 252 per trading day
        pos = np.searchsorted(tdates, a["date"], side="right") - 1
        rate = np.array([tb[tdates[p]] if p >= 0 else np.nan for p in pos])
        a["cash"] = np.nan_to_num(rate) / 100.0 / 252.0
        a["sig"] = K.signals(a["o"], a["h"], a["l"], a["c"], crypto=False)
        a["bad_year"] = {k for k, v in share.items() if v > 0.02}
        assets[t] = a
        info[t] = {"bad_open_share_by_year": share, "bad_years": sorted(a["bad_year"]), "widened_bars": widened,
                   "dividends": None if y is None else len(y["div"])}
    return {"kind": "stocks", "tf": "1d", "assets": assets, "bar_ms": D.DAY_MS, "per_year": 252.0, "info": info}


def slots(m, period):
    """Slots of the market in a period: list of dicts (asset, k0, k1, early)."""
    p0, p1 = (D.ymd_to_ms(x) for x in PERIODS[m["kind"]][period])
    out = []
    if m["kind"] == "stocks":
        for name, a in m["assets"].items():
            yrs = np.array([d[:4] for d in a["date"]])
            ok = (a["t"] >= p0) & (a["t"] < p1) & ~np.isin(yrs, list(a["bad_year"]))
            out += _runs_to_slots(name, ok, a, p1, m["bar_ms"])
        return out
    uni = D.universe()
    per_base = {}
    for y, coins in uni["years"].items():
        y0, y1 = D.ymd_to_ms(f"{y}-01-01"), D.ymd_to_ms(f"{int(y) + 1}-01-01")
        for c in coins:
            for b in c["bases"]:
                a = m["assets"].get(b)
                if a is None:
                    continue
                t = a["t"]
                idx = np.nonzero((t >= max(y0, p0)) & (t < min(y1, p1)))[0]
                if len(idx) == 0:
                    continue
                k0, k1 = int(idx[0]), int(idx[-1])
                gaps = np.nonzero(np.diff(t[k0:k1 + 1]) > D.GAP_CUT_MS)[0]
                if len(gaps):
                    k1 = k0 + int(gaps[0])
                mask = per_base.setdefault(b, np.zeros(len(t), bool))
                mask[k0:k1 + 1] = True
    for b, mask in per_base.items():
        out += _runs_to_slots(b, mask, m["assets"][b], p1, m["bar_ms"])
    return out


def _runs_to_slots(name, mask, a, p1, bar_ms):
    out = []
    idx = np.nonzero(mask)[0]
    if len(idx) == 0:
        return out
    breaks = np.nonzero(np.diff(idx) > 1)[0]
    starts = np.r_[idx[0], idx[breaks + 1]]
    ends = np.r_[idx[breaks], idx[-1]]
    for k0, k1 in zip(starts, ends):
        early = bool(a["t"][k1] + bar_ms < p1 - 1)  # sold before the period's end (delisting, leaving)
        out.append({"asset": name, "k0": int(k0), "k1": int(k1), "early": early})
    return out


def grid(m, sl):
    """Common time grid of a set of slots, each slot's grid positions, and the live-slot count per grid point."""
    times = np.unique(np.concatenate([m["assets"][s["asset"]]["t"][s["k0"]:s["k1"] + 1] for s in sl]))
    n = np.zeros(len(times), int)
    for s in sl:
        t = m["assets"][s["asset"]]["t"]
        g0, g1 = np.searchsorted(times, t[s["k0"]]), np.searchsorted(times, t[s["k1"]])
        s["g"] = np.searchsorted(times, t[s["k0"]:s["k1"] + 1])
        n[g0:g1 + 1] += 1
    for s in sl:
        s["w"] = 1.0 / n[s["g"]]
    return times, n


# ---------------------------------------------------------------------------------------------------------------
# rules

def slot_signals(m, s, patterns, key="sig"):
    """Net signal per slot bar (+1 bullish, -1 bearish, 0) from the chosen patterns (a tie counts as 0)."""
    a = m["assets"][s["asset"]]
    sl = slice(s["k0"], s["k1"] + 1)
    net = np.zeros(s["k1"] - s["k0"] + 1)
    for p in patterns:
        net += K.DIRECTION[p] * a[key][p][sl]
    return np.sign(net)


def positions(net, rule, H):
    """Position held over each slot bar (0/1) for rule 'buy', 'sell' or 'both' with hold H bars."""
    n = len(net)
    bull = (net > 0).astype(float)
    bear = (net < 0).astype(float)
    if rule in ("buy", "sell"):
        x = bull if rule == "buy" else bear
        c = np.concatenate([[0.0], np.cumsum(x)])
        k = np.arange(n)
        lo = np.maximum(k - H, 0)
        recent = (c[k] - c[lo]) > 0  # a signal at some j in [k-H, k-1]
        return recent.astype(float) if rule == "buy" else (~recent).astype(float)
    pos = np.zeros(n)
    long_, until = False, -1
    for k in range(1, n):
        if net[k - 1] > 0:
            long_, until = True, k - 1 + H
        elif net[k - 1] < 0:
            long_ = False
        elif long_ and k > until:
            long_ = False
        pos[k] = 1.0 if long_ else 0.0
    return pos


def slot_returns(a, s, pos, cost, ret_key="oo", cash_rate=None):
    """Net return of the slot's money per slot bar."""
    sl = slice(s["k0"], s["k1"] + 1)
    r = a[ret_key][sl]
    cash = a["cash"][sl] if cash_rate is None else np.full(len(pos), cash_rate)
    prev = np.r_[0.0, pos[:-1]]
    out = pos * r + (1 - pos) * cash - cost * np.abs(pos - prev)
    if s["early"]:
        out[-1] -= cost * pos[-1]
    return out


def run(m, sl, times, patterns, rule, H, ret_key="oo", cash_rate=None, hold=False):
    """Portfolio bar returns and per-slot positions for one rule (hold=True: always in)."""
    cost = COST[m["kind"]]
    port = np.zeros(len(times))
    pos_all = []
    for s in sl:
        a = m["assets"][s["asset"]]
        n = s["k1"] - s["k0"] + 1
        pos = np.ones(n) if hold else positions(slot_signals(m, s, patterns), rule, H)
        pos_all.append(pos)
        np.add.at(port, s["g"], s["w"] * slot_returns(a, s, pos, cost, ret_key, cash_rate))
    return port, pos_all


def daily(m, times, port):
    """Daily portfolio returns (4-hour bars compounded within each UTC day)."""
    if m["tf"] == "1d":
        return times, port
    day = times // D.DAY_MS
    u, start = np.unique(day, return_index=True)
    return u * D.DAY_MS, np.exp(np.add.reduceat(np.log1p(port), start)) - 1.0


def episodes(pos, target):
    """(start, end) inclusive of the maximal runs where pos == target."""
    x = (pos == target).astype(int)
    d = np.diff(np.r_[0, x, 0])
    return np.nonzero(d == 1)[0], np.nonzero(d == -1)[0] - 1


# ---------------------------------------------------------------------------------------------------------------
# random entries: the rule's own trades placed at random in each slot (PLAN.md 7)

def placements(n, lens, reps, rng):
    """Random non-overlapping starts (reps x K) for episodes of the given lengths in n bars: a random order, the idle
    time split uniformly at random. Returns (starts, lengths in placement order)."""
    Kn = len(lens)
    idle = n - int(lens.sum())
    order = np.argsort(rng.random((reps, Kn)), axis=1)
    L = lens[order]
    cuts = np.minimum(np.floor(np.sort(rng.random((reps, Kn)), axis=1) * (idle + 1)).astype(int), idle)
    starts = cuts + np.concatenate([np.zeros((reps, 1), int), np.cumsum(L, axis=1)[:, :-1]], axis=1)
    return starts, L


def random_stats(m, sl, pos_all, rule, reps, rng, ret_key="oo", cash_rate=None, chunk=1000):
    """Sum over bars of the portfolio's net return for `reps` random placements (array), and the rule's own value by
    the same episode arithmetic (a check against run()). Divide by the number of bars for the mean."""
    cost = COST[m["kind"]]
    target = 0.0 if rule == "sell" else 1.0
    total = np.zeros(reps)
    own = 0.0
    for s, pos in zip(sl, pos_all):
        a = m["assets"][s["asset"]]
        seg = slice(s["k0"], s["k1"] + 1)
        w = s["w"]
        r = a[ret_key][seg]
        cash = a["cash"][seg] if cash_rate is None else np.full(len(pos), cash_rate)
        n = len(pos)
        base = float(np.sum(w * cash))
        P = np.concatenate([[0.0], np.cumsum(w * (r - cash))])
        st, en = episodes(pos, target)
        lens = en - st + 1
        own += base + _contrib(P, w, n, st[None, :], lens[None, :], target, cost, s["early"])[0]
        if len(lens) == 0:
            total += base + _contrib(P, w, n, np.zeros((reps, 0), int), np.zeros((reps, 0), int), target, cost,
                                     s["early"])
            continue
        for c0 in range(0, reps, chunk):
            c1 = min(reps, c0 + chunk)
            starts, L = placements(n, lens, c1 - c0, rng)
            total[c0:c1] += base + _contrib(P, w, n, starts, L, target, cost, s["early"])
    return total, own


def random_portfolios(m, sl, times, pos_all, rule, reps, rng, ret_key="oo", cash_rate=None):
    """Full bar-return paths of `reps` random placements (for the median random investor's dollars)."""
    cost = COST[m["kind"]]
    target = 0.0 if rule == "sell" else 1.0
    out = np.zeros((reps, len(times)))
    for s, pos in zip(sl, pos_all):
        a = m["assets"][s["asset"]]
        n = len(pos)
        st, en = episodes(pos, target)
        lens = en - st + 1
        if len(lens):
            starts, L = placements(n, lens, reps, rng)
        for i in range(reps):
            p = np.full(n, 1.0 - target)
            if len(lens):
                for x, ln in zip(starts[i], L[i]):
                    p[x:x + ln] = target
            np.add.at(out[i], s["g"], s["w"] * slot_returns(a, s, p, cost, ret_key, cash_rate))
    return out


def _contrib(P, w, n, starts, lens, target, cost, early):
    """Slot contribution beyond cash for episodes (reps x K) of pos == target, with adjacent episodes merged."""
    reps = starts.shape[0]
    if starts.shape[1] == 0:
        if target == 0.0:  # never out: held all along
            return np.full(reps, P[n] - cost * w[0] - (cost * w[n - 1] if early else 0.0))
        return np.zeros(reps)
    ends = starts + lens  # first bar after the episode
    gain = (P[ends] - P[starts]).sum(axis=1)
    wext = np.r_[w, 0.0]
    adj = np.zeros(reps)
    if starts.shape[1] > 1:
        touch = starts[:, 1:] == ends[:, :-1]  # adjacent episodes: no trade between them
        adj = (touch * 2 * cost * wext[starts[:, 1:]]).sum(axis=1)
    at_end = ends[:, -1] >= n
    if target == 1.0:
        c = cost * w[starts].sum(axis=1) + cost * (wext[np.minimum(ends, n)] * (ends < n)).sum(axis=1)
        c += np.where(at_end & early, cost * w[n - 1], 0.0)
        return gain - c + adj
    # 'sell': in by default; episodes are the times out
    held = P[n] - gain
    first_out_at0 = starts[:, 0] == 0
    c = np.where(first_out_at0, 0.0, cost * w[0])  # initial buy
    c = c + cost * (w[starts] * (starts > 0)).sum(axis=1)  # each sale (none if out from the first bar)
    c = c + cost * (wext[np.minimum(ends, n)] * (ends < n)).sum(axis=1)  # each buy-back
    c = c + np.where(~at_end & early, cost * w[n - 1], 0.0)  # sold when the slot ends early
    return held - c + adj


# ---------------------------------------------------------------------------------------------------------------
# statistics

def block_bootstrap(d, block, reps, rng):
    """Circular block bootstrap means of d: returns (centred P, uncentred share <= 0, resampled means)."""
    T = len(d)
    nb = int(np.ceil(T / block))
    ext = np.r_[d, d[:block]]
    c = np.concatenate([[0.0], np.cumsum(ext)])
    starts = rng.integers(0, T, size=(reps, nb))
    sums = c[starts + block] - c[starts]
    # trim the last block so each resample has exactly T days
    extra = nb * block - T
    if extra:
        last = starts[:, -1]
        sums[:, -1] = c[last + block - extra] - c[last]
    means = sums.sum(axis=1) / T
    mu = d.mean()
    p_c = (1 + np.sum(means - mu >= mu)) / (reps + 1)
    p_u = float(np.mean(means <= 0))
    return float(p_c), p_u, means


def summary(m, times, port, cash_daily=None):
    """CAGR, total, Sharpe (over cash), worst drawdown, years and $2,000's end value for a bar-return series."""
    dt, dr = daily(m, times, port)
    eq = np.cumprod(1 + dr)
    if m["kind"] == "crypto":
        years = len(dr) / 365.25
    else:
        years = (dt[-1] - dt[0]) / (365.25 * D.DAY_MS) + 1 / 252
    total = float(eq[-1] - 1)
    cagr = float(eq[-1] ** (1 / years) - 1) if eq[-1] > 0 else -1.0
    ex = dr - (cash_daily if cash_daily is not None else 0.0)
    ann = 365.25 if m["kind"] == "crypto" else 252.0
    sharpe = float(ex.mean() / ex.std() * np.sqrt(ann)) if ex.std() > 0 else 0.0
    curve = np.r_[1.0, eq]
    dd = float(np.min(curve / np.maximum.accumulate(curve) - 1))
    return {"total": total, "cagr": cagr, "sharpe": sharpe, "max_dd": dd, "years": float(years),
            "usd_2000": float(2000 * eq[-1]), "days": int(len(dr))}


def trade_stats(m, sl, pos_all, rule, ret_key="oo"):
    """Trades (round trips) and their hit rate; for 'sell' the trades are the times out (a hit = the coin fell by
    more than the round trip's costs while out)."""
    cost = COST[m["kind"]]
    target = 0.0 if rule == "sell" else 1.0
    res, bars_in, bars = [], 0, 0
    for s, pos in zip(sl, pos_all):
        a = m["assets"][s["asset"]]
        r = a[ret_key][s["k0"]:s["k1"] + 1]
        st, en = episodes(pos, target)
        for x, y in zip(st, en):
            g = float(np.prod(1 + r[x:y + 1]) - 1)
            res.append(g - 2 * cost if target == 1.0 else -g - 2 * cost)
        bars_in += int(pos.sum())
        bars += len(pos)
    res = np.array(res)
    return {"trades": int(len(res)), "hit_net": float(np.mean(res > 0)) if len(res) else None,
            "mean_net": float(res.mean()) if len(res) else None, "time_in": bars_in / bars if bars else 0.0}


def pattern_table(m, sl, times, H_list=HOLDS, key="sig"):
    """Per pattern and hold: signals, hit rate vs base rate, mean move, excess over drift (SE clustered by day)."""
    cost = COST[m["kind"]]
    day_of = (times // D.DAY_MS)
    out = {}
    slot_years = sum((s["k1"] - s["k0"] + 1) for s in sl) / m["per_year"]
    for H in H_list:
        recs = {p: [] for p in K.ALL}
        base_hits = {1: [], -1: []}
        for s in sl:
            a = m["assets"][s["asset"]]
            seg = slice(s["k0"], s["k1"] + 1)
            lr = np.log1p(a["oo"][seg])
            n = len(lr)
            c = np.concatenate([[0.0], np.cumsum(lr)])
            k = np.arange(n - H) if n > H else np.arange(0)
            RH = c[k + 1 + H] - c[k + 1]  # entry at the open of k+1, exit at the open of k+1+H
            if len(RH) == 0:
                continue
            mH = RH.mean()
            base_hits[1].append(RH > 0)
            base_hits[-1].append(RH < 0)
            for p in K.ALL:
                sig = a[key][p][seg][k]
                if not sig.any():
                    continue
                d = K.DIRECTION[p]
                x = RH[sig]
                recs[p].append(np.c_[d * (np.exp(x) - 1), d * (x - mH), day_of[s["g"][k[sig]]]])
        tab = {}
        for p in K.ALL:
            if not recs[p]:
                tab[p] = {"n": 0}
                continue
            z = np.vstack(recs[p])
            mv, ex, dy = z[:, 0], z[:, 1], z[:, 2]
            u, inv = np.unique(dy, return_inverse=True)
            day_ex = np.bincount(inv, ex) / np.bincount(inv)  # cluster by signal day
            se = float(day_ex.std(ddof=1) / np.sqrt(len(u))) if len(u) > 1 else None
            d = K.DIRECTION[p]
            tab[p] = {"n": int(len(mv)), "per_slot_year": len(mv) / slot_years, "hit": float(np.mean(mv > 0)),
                      "base": float(np.mean(np.concatenate(base_hits[d]))), "hit_net": float(np.mean(mv - 2 * cost > 0)),
                      "mean_move": float(mv.mean()), "net_per_trade": float(mv.mean() - 2 * cost),
                      "excess": float(ex.mean()), "excess_se": se}
        out[H] = tab
    return out
