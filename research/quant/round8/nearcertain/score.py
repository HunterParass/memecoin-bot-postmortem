"""Score the near-certain rules on one period (PLAN.md sections 4-8).

    python -I score.py --period fit  --data <scratch> --out results_fit.json --choice-out fit_choice.json
    python -I score.py --period test --data <scratch> --out results_test.json --choice fit_choice.json

<scratch> holds poly_list/ (listing and sealed outcomes), sample_<period>.jsonl (+ .counts.json),
trades_<period>/trades.jsonl, res/resolutions.jsonl and treasury/bills_*.csv. Writes aggregates and the list of
upsets (no per-market rows otherwise).
"""
import argparse
import csv
import glob
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAY, HOUR, SEED, poly_fee  # noqa: E402

RULES = {"V1": (0.95, 0.97, False, 1), "V2": (0.97, 0.99, True, 1), "V3": (0.95, 0.97, False, 7),
         "V4": (0.97, 0.99, True, 7), "FULL1": (0.95, 0.99, True, 1), "FULL7": (0.95, 0.99, True, 7)}
BUCKETS = [(0.90, 0.95), (0.95, 0.96), (0.96, 0.97), (0.97, 0.98), (0.98, 0.99), (0.99, 0.9995)]
SNAP_BUCKETS = [(0.5, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 0.95), (0.95, 0.97), (0.97, 0.99), (0.99, 1.0001)]
CATS = ["sports", "politics", "other"]
B = 10000


# ---- inputs ----------------------------------------------------------------------------------------------------
def load_tbill(folder):
    rates = {}
    for p in sorted(glob.glob(os.path.join(folder, "treasury", "bills_*.csv"))):
        for r in csv.DictReader(open(p)):
            try:
                d = datetime.strptime(r["Date"], "%m/%d/%Y").replace(tzinfo=timezone.utc).timestamp()
                rates[d] = float(r["4 WEEKS COUPON EQUIVALENT"]) / 100.0
            except (ValueError, KeyError):
                continue
    days = np.array(sorted(rates))
    return days, np.array([rates[d] for d in days])


def tbill_at(tb, t):
    i = np.searchsorted(tb[0], t, side="right") - 1
    return float(tb[1][max(i, 0)])


def payout_from(op, res_rows):
    """Final payout per outcome token: Gamma's final outcomePrices when they are 0/0.5/1, else the on-chain
    resolution (UMA price for outcome 0, or payouts). Returns (payouts, source, disputed)."""
    disputed = any(r.get("was_disputed") for r in res_rows)
    try:
        v = [float(x) for x in (json.loads(op) if isinstance(op, str) else op)]
    except (TypeError, ValueError):
        v = None
    if v and len(v) == 2 and all(min(abs(x - c) for c in (0, 0.5, 1)) < 1e-3 for x in v) and abs(sum(v) - 1) < 1e-3:
        return [round(x * 2) / 2 for x in v], "gamma", disputed
    for r in res_rows:
        if r.get("status") not in ("resolved", "settled", "finalized"):
            continue
        if r.get("payouts"):
            p = [float(x) / 1e6 for x in r["payouts"]]
            if len(p) == 2 and sum(p) > 0:
                return [x / sum(p) for x in p], "res_payouts", disputed
        if r.get("price") not in (None, "", "69"):
            x = int(r["price"]) / 1e18
            if x in (0, 0.5, 1):
                return [x, 1 - x], "res_price", disputed
    return None, None, disputed


def iso_week(t):
    d = datetime.fromtimestamp(t, timezone.utc).isocalendar()
    return d[0] * 100 + d[1]


def week_start(t):
    """Start of the UTC week (Monday 00:00) holding t; the epoch fell on a Thursday."""
    return math.floor((t - 4 * DAY) / (7 * DAY)) * 7 * DAY + 4 * DAY


# ---- rules -----------------------------------------------------------------------------------------------------
def in_band(p, lo, hi, hi_incl):
    p = round(p, 4)
    return lo <= p and (p <= hi if hi_incl else p < hi)


CONSISTENT = True  # PLAN.md amendment of Dec 1 ~03:05; --as-registered turns it off


def entry_for(trades, start, lo, hi, hi_incl, after=None):
    """First confirmation in the band from `start` (and `after`). With CONSISTENT, it counts only if the market's
    previous confirmation, in an earlier second, already put that outcome at 90 cents or more: a lone fill at 99
    cents when the book was empty (a market order sweeping it at kick-off) is not the market's price."""
    prev, cur_t, cur_last = None, None, None
    for t, k, p, s in trades:
        if t != cur_t:
            if cur_last is not None:
                prev = cur_last
            cur_t = t
        if t >= start and (after is None or t >= after) and in_band(p, lo, hi, hi_incl):
            if not CONSISTENT:
                return t, k, p, s
            if prev is not None and (prev[2] if prev[1] == k else 1 - prev[2]) >= 0.90:
                return t, k, p, s
        cur_last = (t, k, p, s)
    return None


def market_entries(m, trades, rules):
    """All rule entries and calibration points for one market (trades sorted by time, labelled outcomes only)."""
    S, closed, pay = m["S"], m["closed"], m["payout"]
    fee = m["fee"]
    out = {}
    for name, (lo, hi, hi_incl, N) in rules.items():
        if not m["complete"][N]:
            continue
        e = entry_for(trades, S - N * DAY, lo, hi, hi_incl)
        if e is None:
            continue
        t, k, p, s = e
        c = p + fee(p, t)
        d = max(closed - t, HOUR) / DAY
        cap = sum(pp * ss for tt, kk, pp, ss in trades if kk == k and t <= tt <= t + 1800 and pp <= p + 1e-9)
        # the other side: the confirmation on the other token closest in time within 30 minutes (after, else before)
        other = None
        aft = [x for x in trades if x[1] == 1 - k and t <= x[0] <= t + 1800]
        bef = [x for x in trades if x[1] == 1 - k and t - 1800 <= x[0] < t]
        o = aft[0] if aft else (bef[-1] if bef else None)
        if o is not None:
            oc = o[2] + fee(o[2], o[0])
            other = pay[1 - k] / oc - 1
        slow = entry_for(trades, S - N * DAY, lo, hi, hi_incl, after=t + 900)
        slow_r = None
        if slow is not None:
            st, sk, sp, _ = slow
            slow_r = (pay[sk] / (sp + fee(sp, st)) - 1, max(closed - st, HOUR) / DAY, st)
        ps = min(p + 0.005, 0.995)
        out[name] = {"t": t, "k": k, "p": p, "c": c, "pay": pay[k], "r": pay[k] / c - 1, "d": d, "cap": cap,
                     "other": other, "slow": slow_r, "slip_r": pay[k] / (ps + fee(ps, t)) - 1, "after_S": t >= S}
    cal = {"1d": [], "7d": [], "snap1d": [], "snap7d": []}
    for N in (1, 7):
        if not m["complete"][N]:
            continue
        for lo, hi in BUCKETS:
            e = entry_for(trades, S - N * DAY, lo, hi, False)
            if e is not None:
                cal[f"{N}d"].append((f"{lo:.2f}-{hi:.2f}", e[2], pay[e[1]]))
        # snapshot (descriptive, added Dec 1 ~03:05): the last confirmation in the hour before S - N days
        t0 = S - N * DAY
        if closed > t0:
            last = [x for x in trades if t0 - HOUR <= x[0] < t0]
            if last:
                _, k, p, _ = last[-1]
                q0 = p if k == 0 else 1 - p
                lead, q = (0, q0) if q0 >= 0.5 else (1, 1 - q0)
                for lo, hi in SNAP_BUCKETS:
                    if lo <= round(q, 4) < hi:
                        cal[f"snap{N}d"].append((f"{lo:.2f}-{min(hi, 1):.2f}", q, pay[lead]))
    return out, cal


# ---- statistics ------------------------------------------------------------------------------------------------
def wilson(won, n, z=1.96):
    """95% Wilson interval for a share won / n."""
    ph = won / n
    den = 1 + z * z / n
    mid = (ph + z * z / (2 * n)) / den
    hw = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return mid - hw, mid + hw


def summary(E, tb, rng, weights=None, extra=True):
    """E: list of entry dicts (with y, cat, w). Returns the PLAN.md section 7 numbers."""
    n = len(E)
    if n == 0:
        return {"n": 0}
    r = np.array([e["r"] for e in E])
    d = np.array([e["d"] for e in E])
    y = np.array([e["y"] for e in E])
    c = np.array([e["c"] for e in E])
    pay = np.array([e["pay"] for e in E])
    dy = d / 365.0
    R = r.sum() / dy.sum()
    T = (y * dy).sum() / dy.sum()
    out = {"n": n, "won": int((pay >= 0.999).sum()), "half": int(((pay > 0.001) & (pay < 0.999)).sum()),
           "lost": int((pay <= 0.001).sum()), "upsets": int((pay < c).sum()),
           "win_rate": float((pay >= 0.999).mean()), "mean_price": float(np.mean([e["p"] for e in E])),
           "mean_cost": float(c.mean()), "mean_r": float(r.mean()), "median_days": float(np.median(d)),
           "mean_days": float(d.mean()), "R": float(R), "T": float(T), "E": float(R - T),
           "breakeven_loss_rate": float(1 - c.mean()), "after_S_share": float(np.mean([e["after_S"] for e in E])),
           "median_cap": float(np.median([e["cap"] for e in E])), "mean_cap": float(np.mean([e["cap"] for e in E]))}
    if not extra:
        return out
    # trade level: whole ISO weeks of entry
    wk = defaultdict(lambda: np.zeros(3))
    for e, ri, dyi, yi in zip(E, r, dy, y):
        wk[iso_week(e["t"])] += (ri, dyi, yi * dyi)
    arr = np.array(list(wk.values()))
    W = len(arr)
    idx = rng.integers(0, W, (B, W))
    s = arr[idx].sum(axis=1)
    Eb = s[:, 0] / s[:, 1] - s[:, 2] / s[:, 1]
    out.update({"weeks": W, "P_trade": float((Eb <= 0).mean()), "E_lo90": float(np.quantile(Eb, 0.05)),
                "E_hi90": float(np.quantile(Eb, 0.95))})
    # portfolio level: weekly series by payout week, money locked by overlap, moving blocks of 4 weeks
    t_entry = np.array([e["t"] for e in E])
    t_pay = t_entry + d * DAY
    w0 = week_start(t_entry.min())
    nw = int((t_pay.max() - w0) // (7 * DAY)) + 1
    prof, lock, bill = np.zeros(nw), np.zeros(nw), np.zeros(nw)
    for i in range(n):
        prof[int((t_pay[i] - w0) // (7 * DAY))] += r[i]
        a, b_ = t_entry[i], t_pay[i]
        j0, j1 = int((a - w0) // (7 * DAY)), int((b_ - w0) // (7 * DAY))
        for j in range(j0, j1 + 1):
            ov = (min(b_, w0 + (j + 1) * 7 * DAY) - max(a, w0 + j * 7 * DAY)) / DAY / 365.0
            if ov > 0:
                lock[j] += ov
                bill[j] += ov * y[i]
    nb = math.ceil(nw / 4)
    starts = rng.integers(0, max(nw - 3, 1), (B, nb))
    ix = (starts[:, :, None] + np.arange(4)[None, None, :]).reshape(B, -1)[:, :nw] % nw
    lk = lock[ix].sum(axis=1)
    ok = lk > 0  # a resample of only empty weeks has no money locked: left out
    ex = (prof - bill)[ix].sum(axis=1)[ok] / lk[ok]
    weekly = (prof - bill)
    out.update({"P_portfolio": float((ex <= 0).mean()), "E_portfolio": float((prof - bill).sum() / lock.sum()),
                "weeks_span": nw, "worst_week_per_entry_dollar": float(weekly.min()),
                "worst_week_index": int(weekly.argmin())})
    # fair-price null (uncentred): outcomes redrawn at the price paid
    p = np.array([e["p"] for e in E])
    ge = 0
    for _ in range(B // 1000):
        win = rng.random((1000, n)) < p[None, :]
        rn = win / c[None, :] - 1
        En = rn.sum(axis=1) / dy.sum() - T
        ge += int((En >= R - T).sum())
    out["P_fair_null"] = ge / B
    # weighted to the frame (inverse sampling share of each stratum)
    w = np.array([e["w"] for e in E])
    out["frame_weighted_mean_r"] = float((w * r).sum() / w.sum())
    out["frame_weighted_E"] = float((w * r).sum() / (w * dy).sum() - (w * y * dy).sum() / (w * dy).sum())
    return out


def account(E, start, frac=0.10):
    """$start run through the entries in time order (PLAN.md section 8)."""
    E = sorted(E, key=lambda e: e["t"])
    cash, open_, week_pnl, taken = start, [], defaultdict(float), 0
    locked_time = 0.0
    last_t = E[0]["t"] if E else 0
    for e in E:
        open_.sort(key=lambda x: x[0])
        while open_ and open_[0][0] <= e["t"]:
            tp, sh, cost, pay = open_.pop(0)
            cash += sh * pay
            week_pnl[iso_week(tp)] += sh * pay - cost
        locked = sum(x[2] for x in open_)
        locked_time += locked * (e["t"] - last_t)
        last_t = e["t"]
        equity = cash + locked
        stake = min(frac * equity, e["cap"], cash)
        if stake < 1:
            continue
        sh = stake / e["c"]
        cash -= stake
        taken += 1
        open_.append((e["t"] + e["d"] * DAY, sh, stake, e["pay"]))
    for tp, sh, cost, pay in sorted(open_):
        cash += sh * pay
        week_pnl[iso_week(tp)] += sh * pay - cost
    span = (max(e["t"] + e["d"] * DAY for e in E) - E[0]["t"]) if E else 1
    return {"start": start, "end": cash, "trades_taken": taken, "worst_week": min(week_pnl.values(), default=0),
            "best_week": max(week_pnl.values(), default=0), "avg_locked": locked_time / span if span else 0}


def calibration_tables(cal):
    """{key: {"bucket|category": n, mean price, won, lost, Wilson 95%}} from rows (bucket, cat, price, payout)."""
    out = {}
    for key, allrows in cal.items():
        tab = {}
        for b in sorted({x[0] for x in allrows}):
            for c in ["all"] + CATS:
                rows = [x for x in allrows if x[0] == b and (c == "all" or x[1] == c)]
                if not rows:
                    continue
                n = len(rows)
                won = sum(1 for x in rows if x[3] >= 0.999)
                wl, wh = wilson(won, n)
                tab[f"{b}|{c}"] = {"n": n, "mean_price": float(np.mean([x[2] for x in rows])),
                                   "mean_payout": float(np.mean([x[3] for x in rows])), "won": won,
                                   "lost": sum(1 for x in rows if x[3] <= 0.001), "win_lo95": wl, "win_hi95": wh}
        out[key] = tab
    return out


# ---- main ------------------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=["fit", "test"], required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--choice", default=None)
    ap.add_argument("--choice-out", default=None)
    ap.add_argument("--as-registered", action="store_true", help="no consistency check on the entry (as planned)")
    a = ap.parse_args()
    global CONSISTENT
    CONSISTENT = not a.as_registered
    rng = np.random.default_rng(SEED)
    D = a.data
    sample = [json.loads(x) for x in open(os.path.join(D, f"sample_{a.period}.jsonl"))]
    counts = json.load(open(os.path.join(D, f"sample_{a.period}.jsonl.counts.json")))["strata"]
    ids = {m["id"] for m in sample}
    meta = {}
    for p in glob.glob(os.path.join(D, "poly_list", "markets_*.jsonl")):
        for line in open(p):
            x = json.loads(line)
            if x["id"] in ids:
                meta[x["id"]] = x
    sealed = {}
    for line in open(os.path.join(D, "poly_list", "sealed_outcomes.jsonl")):
        x = json.loads(line)
        if x["id"] in ids:
            sealed[x["id"]] = x["outcomePrices"]
    res = defaultdict(list)
    rp = os.path.join(D, "res", "resolutions.jsonl")
    if os.path.exists(rp):
        for line in open(rp):
            x = json.loads(line)
            res[x["asked"].lower()] += x["rows"]
    trades = {}
    for line in open(os.path.join(D, f"trades_{a.period}", "trades.jsonl")):
        x = json.loads(line)
        trades[x["id"]] = x
    tb = load_tbill(D)
    rules = dict(RULES)
    choice = json.load(open(a.choice)) if a.choice else None
    stats = defaultdict(int)
    entries = defaultdict(list)
    cal = defaultdict(list)
    pay_src = defaultdict(int)
    agree = [0, 0]
    for m in sample:
        x = trades.get(m["id"])
        if x is None:
            stats["not fetched"] += 1
            continue
        mt = meta[m["id"]]
        pay, src, disputed = payout_from(sealed.get(m["id"]), res.get(m["conditionId"].lower(), []))
        if pay is None:
            stats["no final payout"] += 1
            continue
        pay_src[src] += 1
        # cross-check Gamma against the on-chain price where both exist (outcome 0 = UMA price)
        for r in res.get(m["conditionId"].lower(), []):
            if src == "gamma" and r.get("price") not in (None, "", "69"):
                agree[0] += int(abs(int(r["price"]) / 1e18 - pay[0]) < 1e-6)
                agree[1] += 1
                break
        tr = sorted(t for t in x["trades"] if t[1] in (0, 1))
        earliest = x.get("earliest")
        complete = {N: bool(x["complete"]) or (earliest is not None and earliest < m["S"] - N * DAY) for N in (1, 7)}
        if not complete[7]:
            stats["7-day window not complete"] += 1
        if not complete[1]:
            stats["1-day window not complete"] += 1
        tags = mt.get("tags")

        def fee(p, t, mt=mt, tags=tags):
            return poly_fee(p, t, mt.get("feesEnabled"), mt.get("feeSchedule"), tags, mt.get("feeType"))

        mm = {"S": m["S"], "closed": m["closed"], "payout": pay, "fee": fee, "complete": complete}
        got, cl = market_entries(mm, tr, rules)
        st = counts.get(f"{m['month']}|{m['cat']}", {"frame": 1, "sampled": 1})
        w = st["frame"] / max(st["sampled"], 1)
        for name, e in got.items():
            e.update({"id": m["id"], "cat": m["cat"], "y": tbill_at(tb, e["t"]), "w": w, "disputed": disputed,
                      "question": mt.get("question"), "event": mt.get("event_title"), "outcome": m["outcomes"][e["k"]]})
            entries[name].append(e)
        for key, rows in cl.items():
            for b, p, py in rows:
                cal[key].append((b, m["cat"], p, py))
        stats["scored"] += 1
    if choice:
        h, cat = choice["headline"], choice["v5_category"]
        entries["V5"] = [e for e in entries[h] if e["cat"] == cat]
    out = {"period": a.period, "markets": dict(stats), "payout_source": dict(pay_src),
           "gamma_vs_onchain_agree": agree, "variants": {}, "calibration": {}}
    for name in sorted(entries):
        E = entries[name]
        v = {"all": summary(E, tb, rng)}
        for c in CATS:
            v[c] = summary([e for e in E if e["cat"] == c], tb, rng, extra=False)
        # sensitivities
        v["slip_0.5c"] = summary([dict(e, r=e["slip_r"]) for e in E], tb, rng, extra=False)
        v["days_plus_1"] = summary([dict(e, d=e["d"] + 1) for e in E], tb, rng, extra=False)
        slow = [dict(e, r=e["slow"][0], d=e["slow"][1], t=e["slow"][2]) for e in E if e["slow"] is not None]
        v["slow_15min"] = summary(slow, tb, rng, extra=False)
        v["slow_15min"]["missed"] = len(E) - len(slow)
        oth = [e["other"] for e in E if e["other"] is not None]
        v["other_side"] = {"n": len(oth), "mean_r": float(np.mean(oth)) if oth else None,
                           "won": int(sum(1 for o in oth if o > 0))}
        v["no_fee_mean_r"] = float(np.mean([e["pay"] / e["p"] - 1 for e in E])) if E else None
        if E:
            v["account_2000"] = account(E, 2000.0)
            v["account_700"] = account(E, 700.0)
            span_years = (max(e["t"] for e in E) - min(e["t"] for e in E)) / DAY / 365.0
            v["ceiling_per_year"] = float(sum(e["cap"] * e["r"] * e["w"] for e in E) / max(span_years, 1e-9))
        v["upsets"] = [{"question": e["question"], "event": e["event"], "outcome": e["outcome"], "cat": e["cat"],
                        "price": e["p"], "pay": e["pay"], "disputed": e["disputed"], "after_S": e["after_S"],
                        "date": datetime.fromtimestamp(e["t"], timezone.utc).strftime("%Y-%m-%d %H:%M"),
                        "days_to_pay": round(e["d"], 2)} for e in sorted(E, key=lambda e: e["t"]) if e["pay"] < e["c"]]
        out["variants"][name] = v
    out["calibration"] = calibration_tables(cal)
    json.dump(out, open(a.out, "w"), indent=1)
    if a.choice_out:
        cands = [(out["variants"][v]["all"]["E"], v) for v in ("V1", "V2", "V3", "V4")
                 if v in out["variants"] and out["variants"][v]["all"]["n"] >= 100]
        h = max(cands)[1] if cands else None
        cc = [(out["variants"][h][c]["E"], c) for c in CATS if h and out["variants"][h][c].get("n", 0) >= 100]
        json.dump({"headline": h, "v5_category": max(cc)[1] if cc else None,
                   "fit_E": {v: out["variants"][v]["all"]["E"] for v in out["variants"]},
                   "fit_E_by_cat_headline": {c: out["variants"][h][c].get("E") for c in CATS} if h else None},
                  open(a.choice_out, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("markets", "payout_source", "gamma_vs_onchain_agree")}))
    for name, v in out["variants"].items():
        s = v["all"]
        if s["n"]:
            print(name, s["n"], "win", round(s["win_rate"], 4), "upsets", s["upsets"], "mean_r", round(s["mean_r"], 4),
                  "E", round(s["E"], 3), "P", s.get("P_trade"), "Pp", s.get("P_portfolio"))


if __name__ == "__main__":
    main()
