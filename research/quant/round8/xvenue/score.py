"""Score the frozen pairs (PLAN.md sections 5-8, 10): gaps, episodes, the five variants, null 1, the bar, the account.

    python -I score.py --period fit  --data <scratch> --out results_fit.json
    python -I score.py --period test --data <scratch> --out results_test.json

<scratch> holds: prices/kalshi.jsonl, prices/poly.jsonl (fetch_prices.py), kalshi_list/sealed_outcomes.jsonl,
poly_list/sealed_outcomes.jsonl, treasury/bills_*.csv, explore/fee_changes.json, snap/spreads.json and
snap/capacity.json (snapshot.py, live_report.py). pairs.csv comes from this folder.
"""
import argparse
import csv
import glob
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, FIT_END, HOUR, SEED, TEST_END, kalshi_fee, poly_fee, ts  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX_SERIES = ("INX", "NASDAQ100", "KXINX", "KXNASDAQ100")
VARIANTS = ["V1", "V2", "V3", "V4", "V5"]
PRICE_GROUPS = [(0, 0.05), (0.05, 0.15), (0.15, 0.35), (0.35, 0.501)]
VOL_GROUPS = [(0, 1e5), (1e5, 1e6), (1e6, 1e18)]


# ---- inputs ----------------------------------------------------------------------------------------------------
def load_tbill(folder):
    rates = {}
    for p in sorted(glob.glob(os.path.join(folder, "treasury", "bills_*.csv"))):
        for r in csv.DictReader(open(p)):
            try:
                d = datetime.strptime(r["Date"], "%m/%d/%Y").replace(tzinfo=timezone.utc).timestamp()
                rates[d] = float(r["13 WEEKS BANK DISCOUNT"]) / 100.0
            except (ValueError, KeyError):
                continue
    days = np.array(sorted(rates))
    vals = np.array([rates[d] for d in days])
    return days, vals


def tbill_at(tb, t):
    days, vals = tb
    i = np.searchsorted(days, t, side="right") - 1
    return float(vals[max(i, 0)])


def load_fee_changes(folder):
    j = json.load(open(os.path.join(folder, "explore", "fee_changes.json")))["series_fee_change_arr"]
    out = defaultdict(list)
    for x in j:
        out[x["series_ticker"]].append((ts(x["scheduled_ts"]), float(x["fee_multiplier"])))
    for k in out:
        out[k].sort()
    return out


def kalshi_mult(changes, series, t):
    m = 0.5 if series in INDEX_SERIES else 1.0
    for when, mult in changes.get(series, []):
        if when <= t:
            m = mult
    return m


def half_spread_table(folder):
    snap = json.load(open(os.path.join(folder, "snap", "spreads.json")))["markets"]
    cells, groups = defaultdict(list), defaultdict(list)
    for m in snap:
        mid = (m["bid"] + m["ask"]) / 2
        if not (0 < mid < 1) or m["ask"] < m["bid"]:
            continue
        x = min(mid, 1 - mid)
        g = next(i for i, (a, b) in enumerate(PRICE_GROUPS) if a <= x < b)
        v = next(i for i, (a, b) in enumerate(VOL_GROUPS) if a <= m["volume"] < b)
        h = (m["ask"] - m["bid"]) / 2
        cells[(g, v)].append(h)
        groups[g].append(h)
    tab = {}
    for g in range(len(PRICE_GROUPS)):
        for v in range(len(VOL_GROUPS)):
            c = cells.get((g, v), [])
            tab[(g, v)] = float(np.median(c)) if len(c) >= 20 else float(np.median(groups[g]))
    return tab, {f"{g},{v}": (round(tab[(g, v)], 4), len(cells.get((g, v), []))) for (g, v) in tab}


def half_spread(tab, mid, volume):
    x = min(mid, 1 - mid)
    g = next((i for i, (a, b) in enumerate(PRICE_GROUPS) if a <= x < b), len(PRICE_GROUPS) - 1)
    v = next(i for i, (a, b) in enumerate(VOL_GROUPS) if a <= volume < b)
    return tab[(g, v)]


def settle_value(v):
    """A final Polymarket price as a payout: 1, 0 or 0.5; None when the market isn't cleanly resolved."""
    if v >= 0.99:
        return 1.0
    if v <= 0.01:
        return 0.0
    if 0.49 <= v <= 0.51:
        return 0.5
    return None


def load_outcomes(folder):
    k, p = {}, {}
    for x in open(os.path.join(folder, "kalshi_list", "sealed_outcomes.jsonl")):
        r = json.loads(x)
        res = r.get("result")
        if res not in ("yes", "no", "", None):
            try:
                v = float(r.get("settlement_value_dollars") if r.get("settlement_value_dollars") is not None
                          else float(r.get("settlement_value")) / 100)
                res = f"value:{v}"
            except (TypeError, ValueError):
                pass
        if res or r["ticker"] not in k:
            k[r["ticker"]] = res
    for x in open(os.path.join(folder, "poly_list", "sealed_outcomes.jsonl")):
        r = json.loads(x)
        try:
            vals = [settle_value(float(v)) for v in json.loads(r.get("outcomePrices") or "[]")]
            p[r["id"]] = vals if len(vals) == 2 and None not in vals else None
        except (TypeError, ValueError):
            p[r["id"]] = None
    return k, p


# ---- one pair's hours ------------------------------------------------------------------------------------------
QUALITY = {"on": True}


def observations(candles, points, w0, w1, tol=600, quality=None):
    """Hours H with a Kalshi candle ending at H and a Polymarket point within `tol` seconds; arrays H, bid, ask, mid.

    Data-quality rules (PLAN.md amendment of Nov 30 ~23:45, set on the fit period before any test price was read):
    no hour in the first 6 hours of the window (opening quotes), no Polymarket point before its price first moves
    (an empty book shows 0.50), and no hour where Kalshi's YES spread is wider than 10 cents."""
    if not candles or not points:
        return None
    quality = QUALITY["on"] if quality is None else quality
    pt = np.array([p[0] for p in points], dtype=float)
    pv = np.array([p[1] for p in points], dtype=float)
    first_move = pt[0]
    if quality:
        moved = np.nonzero(pv != pv[0])[0]
        first_move = pt[moved[0]] if len(moved) else np.inf
    H, B, A, M = [], [], [], []
    for c in candles:
        h, bid, ask = c[0], c[1], c[2]
        if h is None or h < w0 or h > w1:
            continue
        if quality and (h < w0 + 6 * HOUR or h < first_move or (
                bid is not None and ask is not None and ask - bid > 0.10)):
            continue
        i = np.searchsorted(pt, h)
        best = None
        for j in (i - 1, i):
            if 0 <= j < len(pt) and abs(pt[j] - h) <= tol and (best is None or abs(pt[j] - h) < abs(pt[best] - h)):
                best = j
        if best is None or not (0 < pv[best] < 1):
            continue
        H.append(h)
        B.append(bid if bid is not None else 0.0)
        A.append(ask if ask is not None else 1.0)
        M.append(pv[best])
    if not H:
        return None
    return np.array(H, float), np.array(B, float), np.array(A, float), np.array(M, float)


def gaps(pr, obs, ctx, kmeta=None):
    """Per hour: net gap and cost in each direction (A: K YES + P other; B: K NO + P aligned), D and y."""
    H, B, A, M = obs
    km = kmeta or pr
    n = len(H)
    gA, gB, cA, cB = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan)
    pA, pB = np.full(n, np.nan), np.full(n, np.nan)
    tags = json.loads(pr["p_tags"] or "[]")
    sched = json.loads(pr["p_fee_schedule"] or "null")
    fe = pr["p_fees_enabled"] == "True"
    vol = float(pr["p_volume"] or 0)
    for i in range(n):
        mult = kalshi_mult(ctx["fee_changes"], km["k_series"], H[i])
        h = half_spread(ctx["hs"], M[i], vol) * ctx.get("hs_mult", 1.0) + ctx.get("hs_add", 0.0)
        if 0 < A[i] < 1:
            pk = A[i]
            po = min(0.999, 1 - M[i] + h)
            pA[i] = po
            cA[i] = pk + kalshi_fee(pk, mult) + po + poly_fee(po, H[i], fe, sched, tags, pr["p_fee_type"])
            gA[i] = 1 - cA[i]
        if 0 < B[i] < 1:
            pk = 1 - B[i]
            pa = min(0.999, M[i] + h)
            pB[i] = pa
            cB[i] = pk + kalshi_fee(pk, mult) + pa + poly_fee(pa, H[i], fe, sched, tags, pr["p_fee_type"])
            gB[i] = 1 - cB[i]
    end = max(float(pr["p_sched_end"]), float(km["k_sched_end"]))
    D = np.maximum((end - H) / DAY, 1 / 24)
    y = np.array([tbill_at(ctx["tb"], h) for h in H])
    return gA, gB, cA, cB, D, y, pA, pB


def best_dir(gA, gB, cA, cB):
    useA = np.nan_to_num(gA, nan=-9) >= np.nan_to_num(gB, nan=-9)
    g = np.where(useA, gA, gB)
    c = np.where(useA, cA, cB)
    return g, c, np.where(useA, "A", "B")


def qualifies(g, c, D, y):
    with np.errstate(invalid="ignore", divide="ignore"):
        return (np.nan_to_num(g, nan=-9) >= 0.01) & (np.nan_to_num(g / c * 365 / D, nan=-9) >= y + 0.05)


# ---- payouts ---------------------------------------------------------------------------------------------------
def payout(direction, kres, ppay, p_side, k_price_paid):
    """$ paid on one pair. A = K YES + P other token; B = K NO + P aligned token. A Kalshi void refunds its leg."""
    pa = ppay[p_side]
    po = ppay[1 - p_side]
    if kres == "yes":
        ky = 1.0
    elif kres == "no":
        ky = 0.0
    elif isinstance(kres, str) and kres.startswith("value:"):
        ky = float(kres[6:])       # settled at a set price (a "fair price" or a 50/50)
    else:
        ky = None
    if direction == "A":
        kleg = ky if ky is not None else k_price_paid
        return kleg + po
    kleg = (1 - ky) if ky is not None else k_price_paid
    return kleg + pa


def resolves_differently(kres, ppay, p_side):
    if kres not in ("yes", "no") or ppay is None:
        return True
    return (1.0 if kres == "yes" else 0.0) != ppay[p_side]


# ---- the bar ---------------------------------------------------------------------------------------------------
def excess_stats(trades, rng, n_boot=10000):
    if not trades:
        return None
    prof = np.array([t["profit"] for t in trades])
    L = np.array([t["cost"] * t["days"] / 365 for t in trades])
    TB = np.array([t["cost"] * t["y"] * t["days"] / 365 for t in trades])
    capped = np.array([min(t["payout"], 1.0) - t["cost"] for t in trades])
    R, T = prof.sum() / L.sum(), TB.sum() / L.sum()
    weeks = np.array([int(datetime.fromtimestamp(t["H"], timezone.utc).strftime("%G%V")) for t in trades])
    uw = np.unique(weeks)
    idx = [np.where(weeks == w)[0] for w in uw]
    sp = np.array([prof[i].sum() for i in idx])
    sl = np.array([L[i].sum() for i in idx])
    st = np.array([TB[i].sum() for i in idx])
    sc = np.array([capped[i].sum() for i in idx])
    draws = rng.integers(0, len(uw), size=(n_boot, len(uw)))
    den = sl[draws].sum(1)
    E = (sp[draws].sum(1) - st[draws].sum(1)) / den
    Ec = (sc[draws].sum(1) - st[draws].sum(1)) / den
    return {"trades": len(trades), "weeks": int(len(uw)), "mean_net_return": float((prof / np.array(
        [t["cost"] for t in trades])).mean()), "median_days": float(np.median([t["days"] for t in trades])),
        "R": float(R), "T": float(T), "E": float(R - T), "E_lo90": float(np.percentile(E, 5)),
        "E_hi90": float(np.percentile(E, 95)), "P": float((E <= 0).mean()),
        "E_capped": float((capped.sum() - TB.sum()) / L.sum()), "P_capped": float((Ec <= 0).mean()),
        "profit_per_pair_cents": float(prof.mean() * 100), "mismatched": int(sum(t["differs"] for t in trades)),
        "mismatch_cost": float(sum(t["payout"] - 1 for t in trades if t["differs"])),
        "locked_dollar_years": float(L.sum())}


# ---- main ------------------------------------------------------------------------------------------------------
def load_trades(path):
    """Polymarket taker BUYs by pair and side ("aligned"/"other"): arrays of time, price, size."""
    out = {}
    if not os.path.exists(path):
        return out
    for x in open(path):
        r = json.loads(x)
        d = {}
        for side in ("aligned", "other"):
            rows = [t for t in r["trades"] if t[1] == r[side]]
            d[side] = (np.array([t[0] for t in rows], float), np.array([t[2] for t in rows], float),
                       np.array([t[3] for t in rows], float))
        d["complete"] = r["complete"]
        out[r["pair"]] = d
    return out


def confirmed(tr_by, pair, side, h, ask, window=1800):
    """A modelled Polymarket ask counts only if someone actually bought that token at or below it within half an
    hour of the hour (PLAN.md amendment of Dec 1 ~00:10). Returns (confirmed, shares bought there)."""
    d = tr_by.get(pair)
    if d is None or np.isnan(ask):
        return False, 0.0
    t, p, z = d[side]
    k = (np.abs(t - h) <= window) & (p <= ask + 1e-9)
    return bool(k.any()), float(z[k].sum())


def period_of(pr):
    t = max(float(pr["p_paid"]), float(pr["k_paid"]))
    if t < FIT_END:
        return "fit"
    if t < TEST_END:
        return "test"
    return None


def run(a):
    QUALITY["on"] = not a.as_registered
    rng = np.random.default_rng(SEED)
    pairs = list(csv.DictReader(open(os.path.join(HERE, "pairs.csv"))))
    pairs = [p for p in pairs if period_of(p) == a.period]
    ctx = {"tb": load_tbill(a.data), "fee_changes": load_fee_changes(a.data), "hs_mult": a.hs_mult, "hs_add": a.hs_add}
    ctx["hs"], hs_table = half_spread_table(a.data)
    kc = {}
    for x in open(os.path.join(a.data, "prices", "kalshi.jsonl")):
        r = json.loads(x)
        kc[r["pair"]] = r["candles"]
    pp = {}
    for x in open(os.path.join(a.data, "prices", "poly.jsonl")):
        r = json.loads(x)
        pp[r["pair"]] = r["points"]
    kout, pout = load_outcomes(a.data)
    cap = json.load(open(os.path.join(a.data, "snap", "capacity.json")))
    tpath = os.path.join(a.data, "trades", "trades.jsonl")
    confirm = (not a.as_registered) and (not a.no_confirm) and a.need_trades is None
    tr_by = load_trades(tpath) if confirm else {}
    need = {}
    res = {"period": a.period, "pairs_in_period": len(pairs), "half_spread_table": hs_table}

    # gaps, episodes, trades
    hours = defaultdict(int)
    gap_hours = defaultdict(lambda: defaultdict(int))
    pairs_with = defaultdict(lambda: defaultdict(int))
    sizes, episodes = [], []
    trades = {v: [] for v in VARIANTS}
    per_pair = {}
    diff = {"all": [0, 0]}
    for pr in pairs:
        ppay = pout.get(pr["p_id"])
        kres = kout.get(pr["k_ticker"])
        if ppay is not None and kres:
            d = resolves_differently(kres, ppay, int(pr["p_side"]))
            for key in ("all", "flag:" + (pr["flags"] or "none"), "cat:" + pr["category"]):
                diff.setdefault(key, [0, 0])
                diff[key][0] += 1
                diff[key][1] += int(d)
        obs = observations(kc.get(pr["pair"]), pp.get(pr["pair"]), float(pr["w0"]), float(pr["w1"]))
        if obs is None:
            continue
        gA, gB, cA, cB, D, y, pA, pB = gaps(pr, obs, ctx)
        g, c, dr = best_dir(gA, gB, cA, cB)
        H = obs[0]
        pask = np.where(dr == "A", pA, pB)
        on1 = np.nan_to_num(g, nan=-9) >= 0.01
        if on1.any():
            need[pr["pair"]] = [int(H[on1].min() - HOUR), int(H[on1].max() + HOUR)]
        cf = np.ones(len(H), bool)
        tsize = np.zeros(len(H))
        if confirm:
            cf[:] = False
            for i in np.nonzero(on1)[0]:
                cf[i], tsize[i] = confirmed(tr_by, pr["pair"], "other" if dr[i] == "A" else "aligned", H[i], pask[i])
        per_pair[pr["pair"]] = (H, g, c, dr, D, y, obs)
        cat = pr["category"]
        for key in ("all", cat):
            hours[key] += len(H)
            for thr, name in ((0.0, ">0"), (0.01, ">=1c"), (0.03, ">=3c"), (0.05, ">=5c")):
                k = (np.nan_to_num(g, nan=-9) > 0) if name == ">0" else (np.nan_to_num(g, nan=-9) >= thr)
                gap_hours[key][name] += int(k.sum())
                pairs_with[key][name] += int(k.any())
            gap_hours[key][">=1c confirmed"] += int((on1 & cf).sum())
            pairs_with[key][">=1c confirmed"] += int((on1 & cf).any())
            pairs_with[key]["n"] += 1
        q = qualifies(g, c, D, y) & cf
        sizes += [float(x) for x in g[np.nan_to_num(g, nan=-9) > 0]]
        # episodes: consecutive hours with g >= 1 cent in the same direction
        run_len, run_max, prev_h, prev_d, run_h0 = 0, 0.0, None, None, None
        for i in range(len(H)):
            on = bool(on1[i] and cf[i])
            if on and prev_h is not None and H[i] - prev_h == HOUR and dr[i] == prev_d and run_len > 0:
                run_len += 1
                run_max = max(run_max, g[i])
            elif on:
                if run_len:
                    episodes.append((pr["pair"], run_len, run_max, cat, run_h0))
                run_len, run_max, run_h0 = 1, g[i], H[i]
            else:
                if run_len:
                    episodes.append((pr["pair"], run_len, run_max, cat, run_h0))
                run_len = 0
            prev_h, prev_d = H[i], dr[i]
        if run_len:
            episodes.append((pr["pair"], run_len, run_max, cat, run_h0))
        if ppay is None or not kres:
            continue
        paid = max(float(pr["p_paid"]), float(pr["k_paid"]))
        for v in VARIANTS:
            ok = q.copy()
            if v == "V2":
                ok &= np.nan_to_num(g, nan=-9) >= 0.03
            if v == "V3":
                ok &= D <= 30
            if v == "V4" and pr["flags"]:
                ok[:] = False
            if v == "V5":
                prevq = np.zeros_like(ok)
                for i in range(1, len(H)):
                    prevq[i] = q[i - 1] and H[i] - H[i - 1] == HOUR and dr[i] == dr[i - 1]
                ok &= prevq
            idx = np.where(ok)[0]
            if not len(idx):
                continue
            i = idx[0]
            kpaid = obs[2][i] if dr[i] == "A" else 1 - obs[1][i]
            pay = payout(dr[i], kres, ppay, int(pr["p_side"]), kpaid)
            trades[v].append({"pair": pr["pair"], "H": float(H[i]), "dir": str(dr[i]), "gap": float(g[i]),
                              "cost": float(c[i]), "payout": float(pay), "profit": float(pay - c[i]),
                              "days": max((paid - H[i]) / DAY, 1 / 24), "y": float(y[i]), "D": float(D[i]),
                              "differs": bool(resolves_differently(kres, ppay, int(pr["p_side"]))),
                              "category": pr["category"], "flags": pr["flags"], "family": pr["family"],
                              "p_trade_size": float(tsize[i])})
    if a.need_trades:
        json.dump(need, open(a.need_trades, "w"))
        print("pairs needing trades", len(need))
        return
    res["trade_confirmed"] = confirm
    res["hours"] = dict(hours)
    res["gap_hours"] = {k: dict(v) for k, v in gap_hours.items()}
    res["pairs_with_gap"] = {k: dict(v) for k, v in pairs_with.items()}
    res["resolves_differently"] = diff
    res["gap_size_cents"] = ({"n": len(sizes), "median": float(np.median(sizes)) * 100,
                              "p90": float(np.percentile(sizes, 90)) * 100} if sizes else None)
    dur = [e[1] for e in episodes]
    res["episodes"] = {"n": len(episodes), "hours_median": float(np.median(dur)) if dur else None,
                       "share_1h": float(np.mean([d == 1 for d in dur])) if dur else None,
                       "share_ge6h": float(np.mean([d >= 6 for d in dur])) if dur else None,
                       "max_gap_median_cents": float(np.median([e[2] for e in episodes]) * 100) if dur else None}
    res["episode_list"] = [[e[0], e[1], round(float(e[2]), 4), e[3]] for e in episodes]
    res["episode_starts"] = [[e[0], float(e[4])] for e in episodes]
    res["variants"] = {v: excess_stats(trades[v], rng) for v in VARIANTS}
    res["variants_by_category"] = {
        v: {cat: excess_stats([t for t in trades[v] if t["category"] == cat], rng, 2000)
            for cat in sorted({t["category"] for t in trades[v]})} for v in VARIANTS}
    res["trades"] = trades
    res["null1"] = null1(pairs, per_pair, kc, ctx, kout, pout, rng)
    res["account"] = {v: {str(s): account(trades[v], s, cap) for s in (700, 2000)} for v in VARIANTS}
    json.dump(res, open(a.out, "w"), indent=1, default=float)
    for v in VARIANTS:
        s = res["variants"][v]
        if s:
            print(v, s["trades"], "R %.3f T %.3f E %.3f P %.4f" % (s["R"], s["T"], s["E"], s["P"]))
    print("hours", res["hours"], "gap_hours", res["gap_hours"].get("all"))


def null1(pairs, per_pair, kc, ctx, kout, pout, rng):
    """Each pair's Polymarket market against the Kalshi market of 5 other pairs of the same category whose hours
    overlap it by 24 or more; the same counts and the same variants."""
    bycat = defaultdict(list)
    for pr in pairs:
        if pr["pair"] in per_pair:
            bycat[pr["category"]].append(pr)
    stats = {"hours": 0, ">0": 0, ">=1c": 0, ">=3c": 0}
    trades = {v: [] for v in VARIANTS}
    for cat, group in bycat.items():
        for pr in group:
            Hi = set(per_pair[pr["pair"]][0].tolist())
            others = [o for o in group if o["pair"] != pr["pair"]
                      and len(Hi & set(per_pair[o["pair"]][0].tolist())) >= 24]
            if not others:
                continue
            pick = rng.choice(len(others), size=min(5, len(others)), replace=False)
            ppay = pout.get(pr["p_id"])
            for j in pick:
                o = others[j]
                own = per_pair[pr["pair"]][6]
                kH = {h: (b, a) for h, b, a in zip(per_pair[o["pair"]][6][0], per_pair[o["pair"]][6][1],
                                                     per_pair[o["pair"]][6][2])}
                keep = [i for i, h in enumerate(own[0]) if h in kH]
                H = own[0][keep]
                obs = (H, np.array([kH[h][0] for h in H]), np.array([kH[h][1] for h in H]), own[3][keep])
                gA, gB, cA, cB, D, y, pA, pB = gaps(pr, obs, ctx, kmeta=o)
                g, c, dr = best_dir(gA, gB, cA, cB)
                stats["hours"] += len(H)
                stats[">0"] += int((np.nan_to_num(g, nan=-9) > 0).sum())
                stats[">=1c"] += int((np.nan_to_num(g, nan=-9) >= 0.01).sum())
                stats[">=3c"] += int((np.nan_to_num(g, nan=-9) >= 0.03).sum())
                kres = kout.get(o["k_ticker"])
                if ppay is None or not kres:
                    continue
                q = qualifies(g, c, D, y)
                paid = max(float(pr["p_paid"]), float(o["k_paid"]))
                for v in VARIANTS:
                    ok = q.copy()
                    if v == "V2":
                        ok &= np.nan_to_num(g, nan=-9) >= 0.03
                    if v == "V3":
                        ok &= D <= 30
                    if v == "V4" and (pr["flags"] or o["flags"]):
                        ok[:] = False
                    if v == "V5":
                        prevq = np.zeros_like(ok)
                        for i in range(1, len(H)):
                            prevq[i] = q[i - 1] and H[i] - H[i - 1] == HOUR and dr[i] == dr[i - 1]
                        ok &= prevq
                    idx = np.where(ok)[0]
                    if not len(idx):
                        continue
                    i = idx[0]
                    kpaid = obs[2][i] if dr[i] == "A" else 1 - obs[1][i]
                    pay = payout(dr[i], kres, ppay, int(pr["p_side"]), kpaid)
                    trades[v].append({"H": float(H[i]), "cost": float(c[i]), "payout": float(pay),
                                      "profit": float(pay - c[i]), "days": max((paid - H[i]) / DAY, 1 / 24),
                                      "y": float(y[i]), "differs": False})
    return {"gap_counts": stats,
            "variants": {v: excess_stats(trades[v], np.random.default_rng(SEED), 2000) for v in VARIANTS}}


def account(trades, size, cap):
    """A $700 or $2,000 account through the period: half on each venue, rebalanced weekly at no cost, at most 10% of
    the account a pair and at most the modelled capacity; each leg's money returns when that venue pays."""
    if not trades:
        return {"start": size, "end": size, "profit": 0.0, "trades_taken": 0}
    cash = float(size)
    events = []          # (time, amount)
    taken, held_max = 0, 0.0
    for t in sorted(trades, key=lambda x: x["H"]):
        while events and events[0][0] <= t["H"]:
            cash += events.pop(0)[1]
        limit = cap["contracts"]
        if t.get("p_trade_size", 0) > 0:   # trade-confirmed: no more than was actually bought there
            limit = min(limit, t["p_trade_size"])
        n = int(min(limit, 0.10 * size // t["cost"], cash // t["cost"]))
        if n <= 0:
            continue
        cash -= n * t["cost"]
        taken += 1
        events.append((t["H"] + t["days"] * DAY, n * t["payout"]))
        events.sort()
        held_max = max(held_max, sum(e[1] for e in events))
    end = cash + sum(e[1] for e in events)
    return {"start": size, "end": round(end, 2), "profit": round(end - size, 2), "trades_taken": taken}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=["fit", "test"], required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hs-mult", type=float, default=1.0, help="sensitivity: Polymarket half-spread x this")
    ap.add_argument("--hs-add", type=float, default=0.0, help="sensitivity: plus this many dollars")
    ap.add_argument("--as-registered", action="store_true", help="without the data-quality rules (as first planned)")
    ap.add_argument("--no-confirm", action="store_true", help="quality rules but no trade confirmation")
    ap.add_argument("--need-trades", help="only write the pairs/hours that need Polymarket trades, then stop")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
