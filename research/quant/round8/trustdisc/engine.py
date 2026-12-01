"""Monthly table, the five frozen tests, the nulls and the statistics (PLAN.md sections 4-8)."""
import bisect
import datetime as dt
import math
import os
import pickle
import statistics
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402

FLOORS = [(5e6, 0.0010), (5e5, 0.0025), (0.0, 0.0050)]
SLIP = 0.0010
SPOT_COST = 0.0015   # Binance spot fee 0.10% + slippage 0.05%, a side
PERP_COST = 0.0010   # Binance perp fee 0.05% + slippage 0.05%, a side
LIQ = 1.9            # 1x short: wiped out if the coin reaches 1.9x the entry price inside the month


def load_panel(root):
    with open(os.path.join(root, "work", f"panel{C.SUFFIX}.pkl"), "rb") as f:
        return pickle.load(f)


def decision_dates(cal, last=C.LAST_DECISION):
    """Last trading day of each month from Aug 2017 to `last`, plus the data end as the final holding-month end."""
    out = []
    for i, day in enumerate(cal):
        if day < dt.date(2017, 8, 1) or day > last:
            continue
        nxt = cal[i + 1] if i + 1 < len(cal) else None
        if nxt is None or nxt.month != day.month:
            out.append(day)
    return out


def ar_spread(rows, days):
    """Abdi-Ranaldo (2017) spread estimate from close, high, low over consecutive days (None if too few)."""
    terms = []
    for a, b in zip(days, days[1:]):
        ra, rb = rows.get(a), rows.get(b)
        if not ra or not rb:
            continue
        c = math.log(ra["close"])
        eta_a = (math.log(ra["high"]) + math.log(ra["low"])) / 2
        eta_b = (math.log(rb["high"]) + math.log(rb["low"])) / 2
        terms.append((c - eta_a) * (c - eta_b))
    if len(terms) < 20:
        return None
    return math.sqrt(max(4 * statistics.fmean(terms), 0.0))


def first_label_month(t):
    """(year, month) of the first conversion-affected holding month of trust t, or None (PLAN.md section 7)."""
    _, _, _, a12, s1 = C.TRUSTS[t]
    cands = []
    if s1:
        cands.append((int(s1[:4]), int(s1[5:7])))
    if a12:
        cands.append(C.month_add((int(a12[:4]), int(a12[5:7])), -6))
    return min(cands) if cands else None


def last_close_upto(rows, cal_idx, cal, day, floor_day):
    i = cal_idx[day]
    while i >= 0 and cal[i] >= floor_day:
        if cal[i] in rows:
            return cal[i], rows[cal[i]]["close"]
        i -= 1
    return None, None


def px_upto(px, cal_idx, cal, day, back=3):
    i = cal_idx[day]
    for k in range(back + 1):
        if i - k >= 0 and cal[i - k] in px:
            return px[cal[i - k]]
    return None


def perp_leg(data, coin, d0, d1):
    """(perp return, funding received by a short per unit of entry notional, liquidated?) from 16:00 NY on d0 to d1."""
    pp = data["perp_px"].get(coin, {})
    if d0 not in pp:
        return None
    p0 = pp[d0]
    if d1 in pp:
        p1 = pp[d1]
    elif d1 == C.DATA_END and data["coin_px"][coin].get(d1) and data["coin_px"][coin].get(d0):
        # Nov 30, 2026's perp file is not published yet: the spot move stands in (PLAN.md Amendment 3)
        p1 = p0 * data["coin_px"][coin][d1] / data["coin_px"][coin][d0]
    else:
        return None
    t0, t1 = C.ny_close_hour_ms(d0) + 3_600_000, C.ny_close_hour_ms(d1) + 3_600_000
    hourly = data["perp_hourly"][coin]
    fr = data["funding"][coin]
    if not fr or fr[0][0] > t0 + 8 * 3_600_000:
        return None  # no funding data for the start of the month: no hedge (PLAN.md Amendment 2)
    fund = 0.0
    for ts, rate in fr:
        if t0 < ts <= t1:
            k = (ts // 3_600_000) * 3_600_000 - 3_600_000
            bar = hourly.get(k) or hourly.get(k - 3_600_000)
            fund += rate * ((bar[3] if bar else p1) / p0)
    gap_from = max(fr[-1][0], t0)
    if t1 - gap_from > 8 * 3_600_000:
        # Nov 2026's funding file is not published yet: October's average rate per hour for the rest (Amendment 2)
        octo = [r for ts, r in fr if C.ny_close_hour_ms(dt.date(2026, 10, 1)) <= ts < C.ny_close_hour_ms(
            dt.date(2026, 11, 1))]
        if octo:
            fund += sum(octo) / (31 * 24) * (t1 - gap_from) / 3_600_000
    keys = _KEYS.get(coin)
    if keys is None:
        keys = _KEYS[coin] = sorted(hourly)
    lo, hi_i = bisect.bisect_left(keys, t0), bisect.bisect_left(keys, t1)
    hi = max((hourly[k][1] for k in keys[lo:hi_i]), default=p1)
    return p1 / p0 - 1, fund, hi >= LIQ * p0


_KEYS = {}


def build_months(data, first=dt.date(2017, 8, 1), last=C.LAST_DECISION):
    """One record per decision date d in [first, last]: the holding month to the next decision date, T-bills,
    event flag, and per trust (with a price at d) its eligibility, discount, costs and returns."""
    cal = data["cal"]
    cal_idx = {x: i for i, x in enumerate(cal)}
    decs = decision_dates(cal)
    decs = decs + [C.DATA_END] if decs[-1] < C.DATA_END else decs
    tb = data["tbill"]
    events = [C.d(e) for e in C.EVENTS]
    months = []
    for k in range(len(decs) - 1):
        d0, d1 = decs[k], decs[k + 1]
        if d0 < first or d0 > last:
            continue
        i0 = cal_idx[d0]
        dm1 = cal[i0 - 1]
        win = cal[i0 - 63:i0]  # the 63 trading days up to d-1
        label = C.month_add((d0.year, d0.month), 1)
        rec = {"d": d0, "d1": d1, "label": label, "tbill": C.tbill_return(tb, d0, d1),
               "event": any(d0 < e <= d1 for e in events), "trusts": {}}
        for t, p in data["panel"].items():
            rows = p["rows"]
            if d0 not in rows:
                continue
            first_day = min(rows)
            vals = [rows[x]["close"] * rows[x]["volume"] if x in rows else 0.0 for x in win]
            med = statistics.median(vals)
            traded = sum(1 for x in win if x in rows and rows[x]["volume"])
            spread = ar_spread(rows, win)
            floor = next(c for lim, c in FLOORS if med >= lim)
            cost = max(floor, min(0.05, 0.5 * spread) if spread is not None else floor) + SLIP
            r_dm1 = rows.get(dm1)
            ratio = r_dm1["ratio"] if r_dm1 else None
            listed = p["listed"]
            why = []
            if r_dm1 is None:
                why.append("no price d-1")
            if cal_idx[first_day] > i0 - 63:
                why.append("young")
            if med < C.MIN_VALUE or traded < 40:
                why.append("thin")
            if ratio is None or r_dm1.get("spike") or not 0.1 <= ratio <= 20:
                why.append("no discount")
            if listed is not None and d0 >= listed:
                why.append("listed")
            coin = p["coin"]
            c0 = data["coin_px"][coin].get(d0)
            if c0 is None:
                why.append("no coin price")
            # exit before listing
            exit_day = d1
            if listed is not None and d0 < listed <= d1:
                j = cal_idx.get(listed)
                if j is None:
                    j = next(i for i, x in enumerate(cal) if x >= listed)
                exit_day = max(cal[j - 1], d0)
            e_day, pe = last_close_upto(rows, cal_idx, cal, exit_day, d0)
            divs = sum(a for x, a in p["divs"] if d0 < x <= exit_day)
            r_tr = (pe + divs) / rows[d0]["close"] - 1
            ce = px_upto(data["coin_px"][coin], cal_idx, cal, exit_day)
            r_coin = ce / c0 - 1 if (c0 and ce) else None
            rest = C.tbill_return(tb, exit_day, d1) if exit_day < d1 else 0.0
            perp = perp_leg(data, coin, d0, exit_day) if exit_day > d0 else (0.0, 0.0, False)
            fl = first_label_month(t)
            affected = fl is not None and label >= fl
            rec["trusts"][t] = {
                "eligible": not why, "why": why, "D": ratio - 1 if ratio else None, "cost": cost, "value": med,
                "spread": spread, "coin": coin, "exit": exit_day, "exited": exit_day < d1,
                "r_trust": (1 + r_tr) * (1 + rest) - 1, "r_coin": (1 + r_coin) * (1 + rest) - 1
                if r_coin is not None else None, "rel": r_tr - r_coin if r_coin is not None else None,
                "perp": perp, "rest": rest, "affected": affected}
        months.append(rec)
    return months


# ---------------- portfolios ----------------

def simulate(steps, cost_scale=1.0):
    """steps: per month (weights {asset: w}, returns {asset: R}, costs {asset: per-side cost}, exited set).
    Returns the list of monthly net returns. Costs are charged on |target - drifted| at each rebalance (from all
    cash at the start) and on forced exits inside the month; exited assets turn into cash."""
    drift = {}
    out = []
    for w, R, cost, exited in steps:
        assets = set(w) | set(drift)
        tc = cost_scale * sum(abs(w.get(a, 0.0) - drift.get(a, 0.0)) * cost.get(a, 0.006)
                              for a in assets if a != "CASH")
        gross = sum(wa * R[a] for a, wa in w.items() if a != "CASH") + w.get("CASH", 0.0) * R.get("CASH", 0.0)
        xc = cost_scale * sum(w[a] * (1 + R[a]) * cost.get(a, 0.006) for a in w if a in exited)
        net = gross - tc - xc
        out.append(net)
        tot = 1 + gross - xc
        drift = {}
        for a, wa in w.items():
            v = wa * (1 + R.get(a, 0.0)) / tot if tot > 0 else 0.0
            key = "CASH" if a in exited else a
            drift[key] = drift.get(key, 0.0) + v
    return out


def pool(m, exconv):
    """Eligible trusts of month m (without conversion-affected ones when exconv)."""
    return sorted(t for t, r in m["trusts"].items() if r["eligible"] and r["r_coin"] is not None
                  and not (exconv and r["affected"]))


def perp_pool(m, exconv):
    return [t for t in pool(m, exconv) if m["trusts"][t]["perp"] is not None]


def widest(m, ts, n):
    return sorted(ts, key=lambda t: (m["trusts"][t]["D"], t))[:n]


def _trust_step(m, picks, weights=None):
    tr = m["trusts"]
    w = weights or ({f"T:{t}": 1 / len(picks) for t in picks} if picks else {"CASH": 1.0})
    R = {f"T:{t}": tr[t]["r_trust"] for t in tr}
    R["CASH"] = m["tbill"]
    cost = {f"T:{t}": tr[t]["cost"] for t in tr}
    exited = {f"T:{t}" for t in picks if tr[t]["exited"]}
    return w, R, cost, exited


def _coin_step(m, picks):
    tr = m["trusts"]
    w = {}
    for t in picks:
        k = f"C:{tr[t]['coin']}"
        w[k] = w.get(k, 0.0) + 1 / len(picks)
    if not w:
        w = {"CASH": 1.0}
    R = {"CASH": m["tbill"]}
    exited = set()
    for t in picks:
        R[f"C:{tr[t]['coin']}"] = tr[t]["r_coin"]
        if tr[t]["exited"]:
            exited.add(f"C:{tr[t]['coin']}")
    cost = {a: SPOT_COST for a in w}
    return w, R, cost, exited


def _hedged_step(m, picks):
    tr = m["trusts"]
    if not picks:
        return {"CASH": 1.0}, {"CASH": m["tbill"]}, {}, set()
    w, R, cost, exited = {}, {"CASH": m["tbill"]}, {}, set()
    for t in picks:
        r = tr[t]
        w[f"T:{t}"] = 0.5 / len(picks)
        w[f"S:{t}"] = 0.5 / len(picks)
        R[f"T:{t}"] = r["r_trust"]
        pr, fund, liq = r["perp"]
        short = -1.0 if liq else -pr + fund
        R[f"S:{t}"] = (1 + short) * (1 + r["rest"]) - 1
        cost[f"T:{t}"] = r["cost"]
        cost[f"S:{t}"] = PERP_COST
        if r["exited"]:
            exited |= {f"T:{t}", f"S:{t}"}
    return w, R, cost, exited


def scored_months(months, exconv, need):
    """Indices of months counted in a trading test (enough eligible trusts; event months dropped when exconv)."""
    out = []
    for i, m in enumerate(months):
        if exconv and m["event"]:
            continue
        if len(pool(m, exconv)) >= need:
            out.append(i)
    return out


def run_t2(months, n, exconv):
    idx = scored_months(months, exconv, 2)
    rule = simulate([_trust_step(months[i], widest(months[i], pool(months[i], exconv), n)) for i in idx])
    bask = simulate([_trust_step(months[i], pool(months[i], exconv)) for i in idx])
    return idx, np.array(rule), np.array(bask)


def t3_picks(m, x, exconv):
    return [t for t in pool(m, exconv) if m["trusts"][t]["D"] <= -x]


def run_t3(months, x, exconv):
    idx = scored_months(months, exconv, 1)
    picks = [t3_picks(months[i], x, exconv) for i in idx]
    rule = simulate([_trust_step(months[i], p) for i, p in zip(idx, picks)])
    coins = simulate([_coin_step(months[i], p) for i, p in zip(idx, picks)])
    held = sum(len(p) for p in picks)
    return idx, np.array(rule), np.array(coins), held, picks


def run_t5(months, n, exconv):
    idx = [i for i in scored_months(months, exconv, 2) if perp_pool(months[i], exconv)]
    picks = [widest(months[i], perp_pool(months[i], exconv), n) for i in idx]
    rule = simulate([_hedged_step(months[i], p) for i, p in zip(idx, picks)])
    tb = np.array([months[i]["tbill"] for i in idx])
    return idx, np.array(rule), tb, picks


def t1_rows(months, exconv):
    rows = []
    for i, m in enumerate(months):
        if exconv and m["event"]:
            continue
        for t in pool(m, exconv):
            r = m["trusts"][t]
            rows.append((i, t, r["D"], r["rel"]))
    return rows


def slope(rows):
    x = np.array([r[2] for r in rows])
    y = np.array([r[3] for r in rows])
    if len(x) < 3 or x.var() == 0:
        return float("nan")
    return float(np.cov(x, y, bias=True)[0, 1] / x.var())


# ---------------- statistics ----------------

def block_indices(n, rng, block=3):
    starts = rng.integers(0, n, size=math.ceil(n / block))
    return np.concatenate([(s + np.arange(block)) % n for s in starts])[:n]


def boot_p_mean(x, draws=10_000, seed=C.SEED, block=3):
    """One-sided P that the mean of x is above 0: centred circular block bootstrap."""
    x = np.asarray(x, float)
    if len(x) < 3:
        return float("nan")
    rng = np.random.default_rng(seed)
    m = x.mean()
    xc = x - m
    hits = 0
    for _ in range(draws):
        if xc[block_indices(len(x), rng, block)].mean() >= m:
            hits += 1
    return (hits + 1) / (draws + 1)


def boot_p_slope(rows, draws=10_000, seed=C.SEED, block=3):
    """One-sided P that the T1 slope is below 0: resample whole months in circular blocks; centred."""
    months = sorted({r[0] for r in rows})
    by = {i: [r for r in rows if r[0] == i] for i in months}
    b = slope(rows)
    rng = np.random.default_rng(seed)
    hits = 0
    n = len(months)
    for _ in range(draws):
        pick = block_indices(n, rng, block)
        rr = [r for j in pick for r in by[months[j]]]
        if slope(rr) - b <= b:
            hits += 1
    return (hits + 1) / (draws + 1)


def rotation_share(rows, draws=2_000, seed=C.SEED):
    """Share of rotations (each trust's D series shifted circularly) with a slope at or below the observed one."""
    b = slope(rows)
    rng = np.random.default_rng(seed + 1)
    by = {}
    for r in rows:
        by.setdefault(r[1], []).append(r)
    hits = 0
    for _ in range(draws):
        rr = []
        for t, lst in by.items():
            k = int(rng.integers(0, len(lst)))
            ds = [r[2] for r in lst]
            ds = ds[k:] + ds[:k]
            rr += [(r[0], t, dd, r[3]) for r, dd in zip(lst, ds)]
        if slope(rr) <= b:
            hits += 1
    return (hits + 1) / (draws + 1)


def random_share(months, kind, rule_mean, idx, counts, exconv, paths=2_000, seed=C.SEED):
    """Uncentred check: share of random paths (same months, same number of trusts each month, same pool, same
    costs, scored like the rule) whose mean monthly score reaches the rule's."""
    rng = np.random.default_rng(seed + 7)
    hits = 0
    means = []
    for _ in range(paths):
        steps, base = [], []
        for i, n in zip(idx, counts):
            m = months[i]
            pl = perp_pool(m, exconv) if kind == "t5" else pool(m, exconv)
            k = min(n, len(pl))
            pick = sorted(rng.choice(pl, size=k, replace=False).tolist()) if k else []
            if kind == "t2":
                steps.append(_trust_step(m, pick))
            elif kind == "t3":
                steps.append(_trust_step(m, pick))
                base.append(_coin_step(m, pick))
            else:
                steps.append(_hedged_step(m, pick))
        r = np.array(simulate(steps))
        if kind == "t3":
            r = r - np.array(simulate(base))
        elif kind == "t5":
            r = r - np.array([months[i]["tbill"] for i in idx])
        means.append(r.mean())
        if r.mean() >= rule_mean:
            hits += 1
    return (hits + 1) / (paths + 1), float(np.mean(means))


def growth(r, start=2000.0):
    return float(start * np.prod(1 + np.asarray(r)))


def a_year(r, months_n=None):
    r = np.asarray(r)
    n = months_n or len(r)
    return float(np.prod(1 + r) ** (12 / n) - 1) if n else float("nan")


def worst_fall(r):
    v = np.cumprod(1 + np.asarray(r))
    peak = np.maximum.accumulate(np.concatenate([[1.0], v]))[1:]
    return float((v / peak - 1).min()) if len(v) else float("nan")
