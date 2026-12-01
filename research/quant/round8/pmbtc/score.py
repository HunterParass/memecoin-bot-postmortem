"""Score the rule (PLAN.md sections 7-8): fit X on the fit period, then the test period once.

    python -I score.py fit  --data <scratch> --obs <scratch>/obs/obs.csv --out results_fit.json   (writes frozen.json)
    python -I score.py test --data <scratch> --obs <scratch>/obs/obs.csv --out results_test.json
          [--add-cent] [--label backward] [--kalshi <scratch>/obs/obs_kalshi.csv]

Outcomes are read from the sealed files only here, and only for the period being scored: the test period's only
when frozen.json exists (the fitted X's committed before the test is read).
"""
import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SEED, kalshi_fee  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = os.path.join(HERE, "frozen.json")
GRID = [1, 2, 3, 4, 5, 7, 10, 15, 20]
NBOOT = 10000
K_TESTS = 5
VARIANTS = {  # name: (horizon, near-the-money only, direction, fixed X or None)
    "V1 daily": ("daily", False, "toward", None),
    "V2 weekly horizon": ("weekly", False, "toward", None),
    "V3 near the money": ("daily", True, "toward", None),
    "V4 fixed 5 points": ("daily", False, "toward", 5),
    "V5 the reverse": ("daily", False, "reverse", None),
}
PERIOD_WEEKS = {"fit": (datetime(2025, 1, 1, tzinfo=timezone.utc), datetime(2026, 7, 1, tzinfo=timezone.utc)),
                "test": (datetime(2026, 7, 1, tzinfo=timezone.utc), datetime(2026, 12, 1, tzinfo=timezone.utc))}


def fnum(x):
    try:
        return None if x in ("", None, "None") else float(x)
    except ValueError:
        return None


def tbill_rates(data):
    """13-week T-bill rate (coupon equivalent, decimal) by date, from the Treasury's daily bill-rate CSVs."""
    out = {}
    for y in (2025, 2026):
        p = os.path.join(data, "treasury", f"bills_{y}.csv")
        for r in csv.DictReader(open(p)):
            col = next((k for k in r if "13 WEEKS COUPON" in k.upper()), None)
            v = fnum(r.get(col)) if col else None
            if v is None:
                continue
            m, d, yy = r["Date"].split("/")
            out[f"{yy}-{int(m):02d}-{int(d):02d}"] = v / 100.0
    keys = sorted(out)
    return keys, out


def rate_on(t, rates):
    keys, out = rates
    day = datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")
    i = np.searchsorted(keys, day, side="right") - 1
    return out[keys[max(i, 0)]]


def week_of(t):
    y, w, _ = datetime.fromtimestamp(t, timezone.utc).isocalendar()
    return f"{y}-{w:02d}"


def poly_outcomes(data, ids):
    """YES-side payout (1, 0 or 0.5) of the given Polymarket market ids, from the sealed listing file."""
    frame = {r["id"]: r for r in csv.DictReader(open(os.path.join(data, "frame", "frame.csv")))}
    out = {}
    for x in open(os.path.join(data, "poly_list", "sealed_outcomes.jsonl")):
        r = json.loads(x)
        if r["id"] not in ids:
            continue
        outs = json.loads(r["outcomes"]) if isinstance(r["outcomes"], str) else r["outcomes"]
        pr = json.loads(r["outcomePrices"]) if isinstance(r["outcomePrices"], str) else r["outcomePrices"]
        if not outs or not pr:
            continue
        i = outs.index(frame[r["id"]]["yes_name"])
        v = float(pr[i])
        for w in (0.0, 0.5, 1.0):
            if abs(v - w) < 0.01:
                out[r["id"]] = w
    return out


def kalshi_outcomes(data, tickers):
    out, settle = {}, {}
    for x in open(os.path.join(data, "kalshi", "sealed_outcomes.jsonl")):
        r = json.loads(x)
        if r["ticker"] in tickers and r.get("result") in ("yes", "no"):
            out[r["ticker"]] = 1.0 if r["result"] == "yes" else 0.0
            st = r.get("settlement_ts")
            if st:
                settle[r["ticker"]] = datetime.fromisoformat(st.replace("Z", "+00:00")).timestamp()
    return out, settle


def poly_fee(p, row):
    if not row["fees"] or row["fees"] == "0":
        return 0.0
    rate = fnum(row["fee_rate"]) or 0.0
    ex = fnum(row["fee_exp"]) or 1.0
    return rate * (p * (1 - p)) ** ex


def load_obs(path, add_cent=0.0, venue="poly"):
    rows = []
    for r in csv.DictReader(open(path)):
        p = fnum(r["p_opt"])
        if p is None or not (0.02 <= p <= 0.98):
            continue
        cy, cn = fnum(r["c_yes"]), fnum(r["c_no"])
        if cy is None and cn is None:
            continue
        o = {"id": r.get("id") or r.get("ticker"), "horizon": r["horizon"], "t0": int(float(r["t0"])),
             "T": int(float(r["T"])), "period": r["period"], "p": p, "kind": r.get("kind", "kalshi")}
        for s, c in (("yes", cy), ("no", cn)):
            if c is None:
                o["cost_" + s] = None
                continue
            c = min(c + add_cent, 0.999)
            fee = kalshi_fee(c) if venue == "kalshi" else poly_fee(c, r)
            o["cost_" + s] = c + fee
            o["price_" + s] = c
        o["cap_yes"] = fnum(r.get("cap_yes")) or 0.0
        o["cap_no"] = fnum(r.get("cap_no")) or 0.0
        ct = fnum(r.get("closed_time"))
        o["pay_t"] = ct if ct and ct > o["T"] - 3600 else o["T"] + (3600 if venue == "poly" else 300)
        rows.append(o)
    return rows


def pick(o, X, direction):
    """The side bet at threshold X (fraction), or None."""
    gaps = {}
    for s, ps in (("yes", o["p"]), ("no", 1 - o["p"])):
        if o["cost_" + s] is not None:
            gaps[s] = ps - o["cost_" + s]
    good = [(g, s) for s, g in gaps.items() if g > X]
    if not good:
        return None
    s = max(good)[1]
    if direction == "reverse":
        s = "no" if s == "yes" else "yes"
        if o["cost_" + s] is None:
            return None
    return s


def bets_for(rows, variant, X, outcomes, rates):
    hz, ntm, direction, _ = variant
    out = []
    for o in rows:
        if o["horizon"] != hz or o["id"] not in outcomes:
            continue
        if ntm and not (0.25 <= o["p"] <= 0.75):
            continue
        s = pick(o, X / 100.0, direction)
        if s is None:
            continue
        pay_yes = outcomes[o["id"]]
        pay = pay_yes if s == "yes" else 1 - pay_yes
        ret = pay / o["cost_" + s] - 1
        days = max(o["pay_t"] - o["t0"], 3600) / 86400
        tb = rate_on(o["t0"], rates) * days / 365
        alt = {}
        for s2 in ("yes", "no"):
            if o["cost_" + s2] is not None:
                p2 = pay_yes if s2 == "yes" else 1 - pay_yes
                alt[s2] = p2 / o["cost_" + s2] - 1 - tb
        out.append({"id": o["id"], "t0": o["t0"], "pay_t": o["pay_t"], "side": s, "cost": o["cost_" + s],
                    "price": o["price_" + s], "p": o["p"], "win": pay, "ret": ret, "tb": tb, "ex": ret - tb,
                    "cap": o["cap_" + s], "alt": alt, "week": week_of(o["t0"]), "gap": (o["p"] if s == "yes" else
                                                                                       1 - o["p"]) - o["cost_" + s]})
    return out


def boot_weeks(bets, key="ex", seed=SEED):
    wk = defaultdict(lambda: [0.0, 0])
    for b in bets:
        wk[b["week"]][0] += b[key]
        wk[b["week"]][1] += 1
    sums = np.array([v[0] for v in wk.values()])
    cnts = np.array([v[1] for v in wk.values()])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(NBOOT, len(sums)))
    means = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1)
    return means


def random_null(bets, seed=SEED):
    rng = np.random.default_rng(seed + 1)
    a = np.array([[b["alt"].get("yes", np.nan), b["alt"].get("no", np.nan)] for b in bets])
    a[:, 0] = np.where(np.isnan(a[:, 0]), a[:, 1], a[:, 0])
    a[:, 1] = np.where(np.isnan(a[:, 1]), a[:, 0], a[:, 1])
    means = []
    for _ in range(NBOOT // 1000):
        pickr = rng.integers(0, 2, size=(1000, len(bets)))
        means.append(np.where(pickr == 0, a[:, 0], a[:, 1]).mean(1))
    return np.concatenate(means)


def summary(bets, period):
    if not bets:
        return {"bets": 0}
    ex = np.array([b["ex"] for b in bets])
    ret = np.array([b["ret"] for b in bets])
    a, z = PERIOD_WEEKS[period]
    weeks = (z - a).days / 7
    s = {"bets": len(bets), "bets_per_week": round(len(bets) / weeks, 2), "weeks_with_bets": len({b["week"] for b in
                                                                                                  bets}),
         "win_rate": round(float(np.mean([b["win"] for b in bets])), 4),
         "mean_ret": round(float(ret.mean()), 5), "mean_excess": round(float(ex.mean()), 5),
         "mean_tbill": round(float(np.mean([b["tb"] for b in bets])), 6),
         "mean_cost": round(float(np.mean([b["cost"] for b in bets])), 4),
         "median_gap_pts": round(100 * float(np.median([b["gap"] for b in bets])), 2),
         "yes_share": round(float(np.mean([b["side"] == "yes" for b in bets])), 3),
         "median_capacity_usd": round(float(np.median([b["cap"] for b in bets])), 2),
         "total_capacity_usd": round(float(np.sum([b["cap"] for b in bets])), 0)}
    if len({b["week"] for b in bets}) >= 2:
        bm = boot_weeks(bets)
        s["ci90"] = [round(float(np.quantile(bm, 0.05)), 5), round(float(np.quantile(bm, 0.95)), 5)]
        s["P_boot"] = round(float(np.mean(bm <= 0)), 4)
        nm = random_null(bets)
        s["null_mean_excess"] = round(float(nm.mean()), 5)
        s["P_null"] = round(float(np.mean(nm >= ex.mean())), 4)
    return s


def account(bets, start):
    """Each bet stakes 5% of equity at t0, capped by the capacity and the free cash; money back at payout."""
    ev = []
    for i, b in enumerate(bets):
        ev.append((b["t0"], 1, i))
        ev.append((b["pay_t"], 0, i))
    ev.sort()
    cash, locked, stake = start, 0.0, {}
    for t, kind, i in ev:
        b = bets[i]
        if kind == 1:
            st = min(0.05 * (cash + locked), b["cap"], cash)
            if st < 1.0:
                continue
            stake[i] = st
            cash -= st
            locked += st
        elif i in stake:
            st = stake.pop(i)
            locked -= st
            cash += st * (1 + b["ret"])
    return round(cash + locked, 2)


def calibration(rows, outcomes, horizon, period):
    sel = []
    for o in rows:
        if o["horizon"] != horizon or o["period"] != period or o["id"] not in outcomes:
            continue
        py = o.get("price_yes") if o["cost_yes"] is not None else None
        pn = o.get("price_no") if o["cost_no"] is not None else None
        pm = (py + 1 - pn) / 2 if (py is not None and pn is not None) else (py if py is not None else 1 - pn)
        sel.append((pm, o["p"], outcomes[o["id"]], week_of(o["t0"])))
    if not sel:
        return {"n": 0}
    pm = np.array([x[0] for x in sel])
    po = np.array([x[1] for x in sel])
    y = np.array([x[2] for x in sel])
    bins = [0, 0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95, 1.0001]
    table = []
    for name, src in (("market", pm), ("options", po)):
        for lo, hi in zip(bins[:-1], bins[1:]):
            m = (src >= lo) & (src < hi)
            if m.sum():
                table.append({"source": name, "bin": f"{lo:.2f}-{min(hi, 1):.2f}", "n": int(m.sum()),
                              "mean_prob": round(float(src[m].mean()), 4), "won": round(float(y[m].mean()), 4)})

    def ll(p):
        p = np.clip(p, 0.01, 0.99)
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    bd = (pm - y) ** 2 - (po - y) ** 2
    wk = defaultdict(lambda: [0.0, 0])
    for d, x in zip(bd, sel):
        wk[x[3]][0] += d
        wk[x[3]][1] += 1
    sums, cnts = np.array([v[0] for v in wk.values()]), np.array([v[1] for v in wk.values()])
    rng = np.random.default_rng(SEED + 2)
    idx = rng.integers(0, len(sums), size=(NBOOT, len(sums)))
    bm = sums[idx].sum(1) / cnts[idx].sum(1)
    gap = np.abs(po - pm) * 100
    return {"n": len(sel), "brier_market": round(float(np.mean((pm - y) ** 2)), 5),
            "brier_options": round(float(np.mean((po - y) ** 2)), 5), "logloss_market": round(ll(pm), 4),
            "logloss_options": round(ll(po), 4),
            "share_boot_options_better": round(float(np.mean(bm > 0)), 4),
            "brier_diff_ci90": [round(float(np.quantile(bm, 0.05)), 5), round(float(np.quantile(bm, 0.95)), 5)],
            "abs_gap_pts": {"median": round(float(np.median(gap)), 2), "p75": round(float(np.quantile(gap, .75)), 2),
                            "p90": round(float(np.quantile(gap, .9)), 2),
                            "share_gt2": round(float(np.mean(gap > 2)), 3),
                            "share_gt5": round(float(np.mean(gap > 5)), 3),
                            "share_gt10": round(float(np.mean(gap > 10)), 3)},
            "mean_options_minus_market_pts": round(float(np.mean(po - pm) * 100), 2), "table": table}


def persistence(rows, period, X=5):
    by = {(o["id"], o["horizon"]): o for o in rows if o["period"] == period}
    res = {"n": 0}
    g0, g1, g4, still1, still4, gone1, gone4 = [], [], [], 0, 0, 0, 0
    for (i, hz), o in by.items():
        if hz != "daily":
            continue
        s = pick(o, X / 100.0, "toward")
        if s is None:
            continue
        g0.append(((o["p"] if s == "yes" else 1 - o["p"]) - o["cost_" + s]) * 100)
        for lag, glist, key in (("daily+1h", g1, 1), ("daily+4h", g4, 4)):
            o2 = by.get((i, lag))
            if o2 is None or o2["cost_" + s] is None:
                if key == 1:
                    gone1 += 1
                else:
                    gone4 += 1
                continue
            g = ((o2["p"] if s == "yes" else 1 - o2["p"]) - o2["cost_" + s]) * 100
            glist.append(g)
            if g > X:
                if key == 1:
                    still1 += 1
                else:
                    still4 += 1
    if g0:
        res = {"n": len(g0), "threshold_pts": X, "median_gap_t0": round(float(np.median(g0)), 2),
               "priced_1h": len(g1), "median_gap_1h": round(float(np.median(g1)), 2) if g1 else None,
               "still_above_1h": still1, "priced_4h": len(g4),
               "median_gap_4h": round(float(np.median(g4)), 2) if g4 else None, "still_above_4h": still4,
               "not_priced_1h": gone1, "not_priced_4h": gone4}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("period", choices=["fit", "test"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--obs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--add-cent", action="store_true")
    ap.add_argument("--label", default="main")
    ap.add_argument("--kalshi")
    ap.add_argument("--frozen", default=FROZEN, help="the X's to score the test with (default: frozen.json)")
    a = ap.parse_args()
    if a.period == "test" and not os.path.exists(FROZEN):
        sys.exit("refusing: frozen.json (the fitted X's) must exist before the test period is scored")
    rates = tbill_rates(a.data)
    rows = load_obs(a.obs, 0.01 if a.add_cent else 0.0)
    periods = ["fit"] if a.period == "fit" else ["fit", "test"]
    rows = [o for o in rows if o["period"] in periods]
    outcomes = poly_outcomes(a.data, {o["id"] for o in rows})
    res = {"label": a.label, "add_cent": a.add_cent, "obs": len(rows), "variants": {}}
    if a.period == "fit":
        frozen = {}
        for name, v in VARIANTS.items():
            fit_rows = [o for o in rows if o["period"] == "fit"]
            grid = {}
            for X in ([v[3]] if v[3] is not None else GRID):
                b = bets_for(fit_rows, v, X, outcomes, rates)
                grid[X] = {"bets": len(b), "mean_excess": round(float(np.mean([x["ex"] for x in b])), 5) if b else None}
            ok = [(grid[X]["mean_excess"], -X) for X in grid if grid[X]["bets"] >= 30]
            X = v[3] if v[3] is not None else (-max(ok)[1] if ok else 5)
            frozen[name] = X
            b = bets_for(fit_rows, v, X, outcomes, rates)
            res["variants"][name] = {"X": X, "grid": grid, "fit": summary(b, "fit"),
                                     "account_2000": account(b, 2000.0), "account_700": account(b, 700.0)}
        res["calibration_fit"] = {hz: calibration(rows, outcomes, hz, "fit") for hz in ("daily", "weekly")}
        res["persistence_fit"] = persistence(rows, "fit")
        if a.label == "main" and not a.add_cent:
            json.dump(frozen, open(FROZEN, "w"), indent=1)
    else:
        frozen = json.load(open(a.frozen))
        for name, v in VARIANTS.items():
            X = frozen[name]
            out = {"X": X}
            test_rows = [o for o in rows if o["period"] == "test"]
            out["test_grid"] = {}   # every X on the test period: descriptive only, never judged
            for X2 in ([v[3]] if v[3] is not None else GRID):
                b2 = bets_for(test_rows, v, X2, outcomes, rates)
                out["test_grid"][X2] = {"bets": len(b2), "mean_excess": round(float(np.mean([x["ex"] for x in b2])), 5)
                                        if b2 else None}
            for per in ("fit", "test"):
                b = bets_for([o for o in rows if o["period"] == per], v, X, outcomes, rates)
                out[per] = summary(b, per)
                if per == "test":
                    out["account_2000"] = account(b, 2000.0)
                    out["account_700"] = account(b, 700.0)
                    s = out["test"]
                    out["passes"] = bool(s.get("bets", 0) >= 30 and s.get("mean_excess", -1) > 0 and
                                         s.get("P_boot", 1) < 0.05 / K_TESTS and s.get("P_null", 1) < 0.05 / K_TESTS)
            res["variants"][name] = out
        res["calibration"] = {f"{hz}_{per}": calibration(rows, outcomes, hz, per) for hz in ("daily", "weekly")
                              for per in ("fit", "test")}
        res["persistence"] = {per: persistence(rows, per) for per in ("fit", "test")}
        if a.kalshi:
            krows = load_obs(a.kalshi, 0.01 if a.add_cent else 0.0, venue="kalshi")
            kout, ksettle = kalshi_outcomes(a.data, {o["id"] for o in krows})
            for o in krows:
                o["pay_t"] = ksettle.get(o["id"], o["T"] + 300)
            kres = {"obs": len(krows), "with_outcome": sum(1 for o in krows if o["id"] in kout)}
            for name, X in (("V1 rule, X frozen", frozen["V1 daily"]), ("X = 5", 5)):
                b = bets_for(krows, ("daily", False, "toward", None), X, kout, rates)
                kres[name] = dict(summary(b, "test"), X=X, account_2000=account(b, 2000.0))
            kres["calibration"] = calibration(krows, kout, "daily", "test")
            res["kalshi"] = kres
    json.dump(res, open(a.out, "w"), indent=1)
    for name, v in res["variants"].items():
        s = v.get("fit") if a.period == "fit" else v.get("test")
        print(name, "X", v["X"], {k: s.get(k) for k in ("bets", "mean_excess", "P_boot", "P_null", "ci90")})


if __name__ == "__main__":
    main()
