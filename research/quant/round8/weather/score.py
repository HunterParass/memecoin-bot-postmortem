"""Score the weather-markets rules (PLAN.md). Two stages, so the test is read only after X is frozen:

    python -I score.py --stage fit  --data <scratch r8weather folder> --out <this folder>
    python -I score.py --stage test --data <scratch r8weather folder> --out <this folder>

fit: checks the bracket parsing against the CLI, fits the forecast error models (weather only), reads the fit-sample
quotes, chooses X for every rule and writes fit_choice.json + results_fit.json. It never parses a test quote.
test: needs fit_choice.json; scores T1-T5, the placebo, both nulls and the bootstrap once; writes results_test.json.
"""
import argparse
import csv
import json
import math
import os
import sys
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (  # noqa: E402
    ERR_END,
    ERR_START,
    KALSHI,
    ORDER,
    POLY,
    PRICE_MAX,
    PRICE_MIN,
    SEED,
    SPLIT,
    TOP3,
    XGRID,
    ErrModel,
    bracket_prob,
    decision_ts,
    event_date,
    in_bracket,
    kalshi_bet,
    load_jsonl,
    parse_bracket,
    parse_poly_label,
    season,
)

NBOOT, NNULL = 10000, 2000


# ---------------------------------------------------------------- weather data and forecast models
def load_weather(data):
    cli, nbs, asos = {}, {}, {}
    for r in csv.reader(open(os.path.join(data, "iem_cli", "cli.csv"))):
        if r[0] == "#done":
            continue
        try:
            hi = int(float(r[2]))
        except (TypeError, ValueError):
            hi = None
        try:
            nm = int(float(r[3]))
        except (TypeError, ValueError):
            nm = None
        cli[(r[0], date.fromisoformat(r[1]))] = (hi, nm)
    for r in csv.reader(open(os.path.join(data, "iem_nbs", "nbs.csv"))):
        if r[0] == "#done":
            continue
        nbs[(r[0], r[1][:13], r[2][:13])] = int(round(float(r[3])))
    p = os.path.join(data, "iem_asos", "asos.csv")
    if os.path.exists(p):
        for r in csv.reader(open(p)):
            if r[0] == "#done":
                continue
            asos[(r[0], date.fromisoformat(r[1]))] = int(math.floor(float(r[2]) + 0.5))
    return cli, nbs, asos


def txn(nbs, st, d, lead):
    """The NBM daytime max for D from the run used at the decision (PLAN section 2 and amendment 1): the 07 UTC
    run of D (06 UTC after the cycles moved in May 2026) for 10:00 local; the 19 UTC run of D-1 (18 UTC) for
    18:00 local the evening before."""
    f = (d + timedelta(days=1)).isoformat() + " 00"
    if lead == "day":
        runs = [d.isoformat() + " 07", d.isoformat() + " 06"]
    else:
        p = (d - timedelta(days=1)).isoformat()
        runs = [p + " 19", p + " 18"]
    for run in runs:
        v = nbs.get((st, run, f))
        if v is not None:
            return v
    return None


def build_models(cli, nbs, asos, stations, poly_stations):
    """Residual models from the error window only (May 16, 2023 - May 15, 2026)."""
    res = defaultdict(list)       # (st, lead, season) -> residuals (CLI)
    clim = defaultdict(list)      # (st, month) -> high - normal
    pres = defaultdict(list)      # (st, season) -> METAR max - NBM (Polymarket, day lead)
    d = ERR_START
    while d <= ERR_END:
        for st in stations:
            hi, nm = cli.get((st, d), (None, None))
            if hi is None:
                continue
            for lead in ("day", "eve"):
                f = txn(nbs, st, d, lead)
                if f is not None:
                    res[(st, lead, season(d))].append(hi - f)
            if nm is not None:
                clim[(st, d.month)].append(hi - nm)
        for st in poly_stations:
            ob, f = asos.get((st, d)), txn(nbs, st, d, "day")
            if ob is not None and f is not None:
                pres[(st, season(d))].append(ob - f)
        d += timedelta(days=1)
    return ({k: ErrModel(v) for k, v in res.items() if len(v) >= 30},
            {k: ErrModel(v) for k, v in clim.items() if len(v) >= 30},
            {k: ErrModel(v) for k, v in pres.items() if len(v) >= 30})


# ---------------------------------------------------------------- Kalshi events and quotes
def load_kalshi_events(data):
    ms = {}
    for m in load_jsonl(os.path.join(data, "klist", "markets.jsonl")):
        if m["series"] in KALSHI and m["result"] in ("yes", "no"):
            ms.setdefault(m["ticker"], m)
    ev = defaultdict(list)
    for m in ms.values():
        br = parse_bracket(m)
        ev[m["event_ticker"]].append({"ticker": m["ticker"], "br": br, "won": m["result"] == "yes",
                                      "series": m["series"], "volume": float(m.get("volume_fp") or 0)})
    return ev


def parse_check(ev, cli):
    """Each event: exactly one YES bracket, and the CLI high inside it (no prices involved)."""
    n = one_yes = agree = have = bad_parse = 0
    for e, L in ev.items():
        n += 1
        if any(x["br"] is None for x in L):
            bad_parse += 1
            continue
        ys = [x for x in L if x["won"]]
        if len(ys) == 1:
            one_yes += 1
            st = KALSHI[L[0]["series"]][0]
            hi = cli.get((st, event_date(e)), (None, None))[0]
            if hi is not None:
                have += 1
                agree += in_bracket(hi, ys[0]["br"])
    return {"events": n, "unparsed": bad_parse, "exactly_one_yes": one_yes, "with_cli": have,
            "cli_in_yes_bracket": agree}


def quote_at(candles, t):
    best = None
    for row in candles or []:
        if row[0] is not None and row[0] <= t:
            if best is None or row[0] > best[0]:
                best = row
    if best is None:
        return None
    def f(x):
        return float(x) if x not in (None, "") else None
    vol = sum(float(r[4] or 0) for r in candles if r[0] == t)
    return {"bid": f(best[1]), "ask": f(best[2]), "hour_vol": vol}


def kalshi_rows(data, ev, period, cli, nbs, models, climm):
    """One row per bracket for every event of the given period that has quotes."""
    out = defaultdict(list)
    for x in load_jsonl(os.path.join(data, "kquotes", "candles.jsonl")):
        if x["period"] != period:
            continue
        out[x["event"]].append(x)
    rows = []
    for e, qs in out.items():
        L = {m["ticker"]: m for m in ev.get(e, [])}
        if not L or any(m["br"] is None for m in L.values()):
            continue
        series = next(iter(L.values()))["series"]
        st, tz = KALSHI[series]
        d = event_date(e)
        pm = {}
        for lead in ("day", "eve"):
            f = txn(nbs, st, d, lead)
            mod = models.get((st, lead, season(d)))
            pm[lead] = mod.pmf(f) if (f is not None and mod) else None
        nm = cli.get((st, d), (None, None))[1]
        cm = climm.get((st, d.month))
        pm["clim"] = cm.pmf(nm) if (nm is not None and cm) else None
        tday, teve = decision_ts(d, tz, "day"), decision_ts(d, tz, "eve")
        for q in qs:
            m = L.get(q["ticker"])
            if m is None:
                continue
            r = {"event": e, "series": series, "d": d.isoformat(), "ticker": q["ticker"], "won": m["won"],
                 "volume": m["volume"]}
            for k, t in (("day", tday), ("eve", teve)):
                qq = quote_at(q["candles"], t) if q["candles"] else None
                r["ask_" + k] = qq["ask"] if qq else None
                r["bid_" + k] = qq["bid"] if qq else None
                r["hvol_" + k] = qq["hour_vol"] if qq else None
            for k in ("day", "eve", "clim"):
                r["p_" + k] = bracket_prob(pm[k], m["br"]) if pm[k] else None
            rows.append(r)
    return rows


# ---------------------------------------------------------------- Polymarket rows
def poly_rows(data, period, nbs, asos, pmodels, half):
    rows = []
    for x in load_jsonl(os.path.join(data, "pmprices", "prices.jsonl")):
        if x["period"] != period:
            continue
        st, tz = POLY[x["city"]]
        d = date.fromisoformat(x["day"])
        f = txn(nbs, st, d, "day")
        mod = pmodels.get((st, season(d)))
        pmf = mod.pmf(f) if (f is not None and mod) else None
        for m in x["markets"]:
            br = parse_poly_label(m["label"])
            if br is None or m["resolved_yes"] is None:
                continue
            pts = [h for h in (m["history"] or []) if h.get("t") is not None and h["t"] <= x["decision_ts"]]
            mid = float(max(pts, key=lambda h: h["t"])["p"]) if pts else None
            ask = None
            if mid is not None:
                ask = round(mid + half_spread(half, mid), 4)
            rows.append({"event": x["slug"], "series": x["city"], "d": d.isoformat(), "ticker": m["label"],
                         "won": bool(m["resolved_yes"]), "ask_day": ask, "bid_day": None if mid is None else
                         round(mid - half_spread(half, mid), 4), "mid_day": mid, "hvol_day": None, "volume": None,
                         "p_day": bracket_prob(pmf, br) if pmf else None})
    return rows


def half_spread(half, mid):
    for lo, hi, v in half:
        if lo <= mid < hi:
            return v
    return half[-1][2]


def poly_half_spreads(data):
    """Median half-spread of today's open US weather books in 4 price groups (PLAN section 4)."""
    snap = json.load(open(os.path.join(data, "pmsnap", "snapshot.json")))
    groups = [(0.0, 0.10), (0.10, 0.30), (0.30, 0.70), (0.70, 1.01)]
    out = []
    for lo, hi in groups:
        hs = []
        for r in snap:
            try:
                b, a = float(r["bid"]), float(r["ask"])
            except (TypeError, ValueError):
                continue
            if 0 < b < a < 1:
                mid = (a + b) / 2
                if lo <= mid < hi:
                    hs.append((a - b) / 2)
        out.append((lo, hi, float(np.median(hs)) if hs else 0.01))
    return out


# ---------------------------------------------------------------- the rule
def poly_bet(ask):
    n = ORDER / ask
    fee = n * 0.01 * ask * (1 - ask)
    return n, fee, n * ask + fee


def bet_of(r, k, venue):
    ask = r.get("ask_" + k)
    if ask is None or not (PRICE_MIN <= ask <= PRICE_MAX):
        return None
    b = kalshi_bet(ask) if venue == "kalshi" else poly_bet(ask)
    if b is None:
        return None
    n, fee, cost = b
    payout = n if r["won"] else 0.0
    return {"n": n, "fee": fee, "cost": cost, "profit": payout - cost, "ask": ask,
            "profit_nofee": payout - n * ask, "cost_nofee": n * ask}


def run_rule(rows, k, pkey, X, venue, universe=None):
    by = defaultdict(list)
    for r in rows:
        if universe and r["series"] not in universe:
            continue
        by[r["event"]].append(r)
    bets = []
    for e, L in by.items():
        best = None
        for r in L:
            p = r.get(pkey)
            b = bet_of(r, k, venue)
            if p is None or b is None:
                continue
            edge = p - b["ask"] - b["fee"] / b["n"]
            if best is None or edge > best[0]:
                best = (edge, r, b)
        if best and best[0] > X:
            edge, r, b = best
            bets.append(dict(b, event=e, series=r["series"], d=r["d"], p=r[pkey], edge=edge, won=r["won"],
                             ticker=r["ticker"], hvol=r.get("hvol_" + k), volume=r.get("volume"),
                             bid=r.get("bid_" + k)))
    return bets


def pooled(bets, key="profit", ckey="cost"):
    c = sum(b[ckey] for b in bets)
    return sum(b[key] for b in bets) / c if c else float("nan")


def choose_x(rows, k, pkey, venue, universe, min_bets):
    table = []
    for X in XGRID:
        bets = run_rule(rows, k, pkey, X, venue, universe)
        table.append({"X": X, "bets": len(bets), "ret": pooled(bets) if bets else None})
    ok = [t for t in table if t["bets"] >= min_bets and t["ret"] is not None]
    if not ok:
        return 0.05, table
    best = max(ok, key=lambda t: (round(t["ret"], 12), -t["X"]))
    return best["X"], table


# ---------------------------------------------------------------- statistics
def week_of(d):
    y, w, _ = date.fromisoformat(d).isocalendar()
    return f"{y}-W{w:02d}"


def bootstrap(bets, rng):
    wk = defaultdict(lambda: [0.0, 0.0])
    for b in bets:
        wk[week_of(b["d"])][0] += b["profit"]
        wk[week_of(b["d"])][1] += b["cost"]
    P = np.array([v[0] for v in wk.values()])
    C = np.array([v[1] for v in wk.values()])
    idx = rng.integers(0, len(P), size=(NBOOT, len(P)))
    r = P[idx].sum(1) / C[idx].sum(1)
    return {"weeks": len(P), "P_le_0": float((r <= 0).mean()), "ci90": [float(np.quantile(r, 0.05)),
                                                                      float(np.quantile(r, 0.95))]}


def nulls(bets, rows, k, venue, universe, rng):
    trad = defaultdict(list)
    pool = []
    for r in rows:
        if universe and r["series"] not in universe:
            continue
        b = bet_of(r, k, venue)
        if b is None:
            continue
        trad[r["event"]].append((b["profit"], b["cost"]))
        pool.append((b["ask"], b["profit"], b["cost"]))
    pool.sort()
    asks = np.array([x[0] for x in pool])
    pp = np.array([x[1] for x in pool])
    pc = np.array([x[2] for x in pool])
    obs = pooled(bets)
    s1p = np.zeros(NNULL)
    s1c = np.zeros(NNULL)
    s2p = np.zeros(NNULL)
    s2c = np.zeros(NNULL)
    for b in bets:
        c = trad[b["event"]]
        j = rng.integers(0, len(c), NNULL)
        s1p += np.array([c[i][0] for i in range(len(c))])[j]
        s1c += np.array([c[i][1] for i in range(len(c))])[j]
        lo = np.searchsorted(asks, b["ask"] - 0.02 - 1e-9, "left")
        hi = np.searchsorted(asks, b["ask"] + 0.02 + 1e-9, "right")
        j2 = rng.integers(lo, hi, NNULL)
        s2p += pp[j2]
        s2c += pc[j2]
    r1, r2 = s1p / s1c, s2p / s2c
    return {"same_event": {"mean": float(r1.mean()), "share_ge_rule": float((r1 >= obs).mean())},
            "same_price": {"mean": float(r2.mean()), "share_ge_rule": float((r2 >= obs).mean())}}


def summarize(bets, rows, k, venue, universe, rng, with_nulls=True):
    if not bets:
        return {"bets": 0}
    wk = defaultdict(float)
    for b in bets:
        wk[week_of(b["d"])] += b["profit"]
    days = (date.fromisoformat(max(b["d"] for b in bets)) - date.fromisoformat(min(b["d"] for b in bets))).days + 1
    out = {"bets": len(bets), "bets_per_week": len(bets) / (days / 7), "win_rate": float(np.mean([b["won"] for b in
                                                                                                    bets])),
           "avg_ask": float(np.mean([b["ask"] for b in bets])), "avg_p": float(np.mean([b["p"] for b in bets])),
           "net_ret": pooled(bets), "nofee_ret": pooled(bets, "profit_nofee", "cost_nofee"),
           "profit_dollars": float(sum(b["profit"] for b in bets)), "staked_dollars": float(sum(b["cost"] for b in
                                                                                                bets)),
           "worst_week_dollars": float(min(wk.values())), "best_week_dollars": float(max(wk.values())),
           "losing_weeks": int(sum(1 for v in wk.values() if v < 0)), "weeks": len(wk),
           "fees_dollars": float(sum(b["fee"] for b in bets))}
    out["bootstrap"] = bootstrap(bets, rng)
    if with_nulls:
        out["nulls"] = nulls(bets, rows, k, venue, universe, rng)
    hv = [b["hvol"] for b in bets if b.get("hvol") is not None]
    vv = [b["volume"] for b in bets if b.get("volume") is not None]
    if hv:
        out["decision_hour_volume_contracts"] = {"median": float(np.median(hv)), "q25": float(np.quantile(hv, .25))}
    if vv:
        out["market_volume_contracts"] = {"median": float(np.median(vv)), "q25": float(np.quantile(vv, .25))}
    nb = out["bets"]
    passed = (out["net_ret"] > 0 and out["bootstrap"]["P_le_0"] < 0.01 and nb >= 50 and with_nulls and
              out["nulls"]["same_event"]["share_ge_rule"] < 0.01 and out["nulls"]["same_price"]["share_ge_rule"] < 0.01)
    out["passes"] = bool(passed)
    return out


def calibration(rows, k="day"):
    edges = [0, 0.05, 0.15, 0.30, 0.50, 0.70, 0.85, 0.95, 1.0001]
    by_mid, by_p = defaultdict(list), defaultdict(list)
    br_m, br_f, br_c, n = 0.0, 0.0, 0.0, 0
    for r in rows:
        a, b = r.get("ask_" + k), r.get("bid_" + k)
        if a is None:
            continue
        mid = r.get("mid_" + k)
        if mid is None:
            mid = (a + (b or 0.0)) / 2
        p, c = r.get("p_" + k), r.get("p_clim")
        y = 1.0 if r["won"] else 0.0
        i = next(j for j in range(len(edges) - 1) if edges[j] <= mid < edges[j + 1])
        by_mid[i].append((mid, y, p))
        if p is not None:
            i2 = next(j for j in range(len(edges) - 1) if edges[j] <= p < edges[j + 1])
            by_p[i2].append((p, y, mid))
            if c is not None:
                br_m += (mid - y) ** 2
                br_f += (p - y) ** 2
                br_c += (c - y) ** 2
                n += 1

    def tab(d):
        return [{"bucket": f"{edges[i]:.2f}-{min(edges[i + 1], 1):.2f}", "n": len(v),
                 "mean_x": float(np.mean([x[0] for x in v])), "won": float(np.mean([x[1] for x in v])),
                 "mean_other": (float(np.mean([x[2] for x in v if x[2] is not None]))
                                if any(x[2] is not None for x in v) else None)} for i, v in sorted(d.items())]
    return {"by_market_mid": tab(by_mid), "by_forecast_p": tab(by_p),
            "brier": {"n": n, "market_mid": br_m / n if n else None, "forecast": br_f / n if n else None,
                      "climatology": br_c / n if n else None}}


def forecast_check(cli, nbs, models, stations, lo, hi):
    """Calibration of the forecast alone against the CLI (no prices): share of days the high falls in the
    forecast's central 50% and 90% ranges, and the integer log score, over [lo, hi]."""
    in50 = in90 = n = 0
    ll = 0.0
    d = lo
    while d <= hi:
        for st in stations:
            hi_ = cli.get((st, d), (None, None))[0]
            f = txn(nbs, st, d, "day")
            mod = models.get((st, "day", season(d)))
            if hi_ is None or f is None or not mod:
                continue
            pmf = mod.pmf(f)
            ks = sorted(pmf)
            cdf, acc = {}, 0.0
            for kk in ks:
                acc += pmf[kk]
                cdf[kk] = acc
            below = cdf.get(hi_ - 1, 0.0)
            at = pmf.get(hi_, 0.0)
            u = below + at / 2
            in50 += 0.25 <= u <= 0.75
            in90 += 0.05 <= u <= 0.95
            ll += math.log(max(at, 1e-9))
            n += 1
        d += timedelta(days=1)
    return {"days": n, "share_in_central_50": in50 / n if n else None, "share_in_central_90": in90 / n if n else None,
            "mean_log_score": ll / n if n else None}


# ---------------------------------------------------------------- main
TESTS = {
    "T1": {"venue": "kalshi", "k": "day", "p": "p_day", "universe": None, "x": "fit", "min": 100},
    "T2": {"venue": "kalshi", "k": "eve", "p": "p_eve", "universe": None, "x": "fit", "min": 100},
    "T3": {"venue": "kalshi", "k": "day", "p": "p_day", "universe": TOP3, "x": "fit", "min": 50},
    "T4": {"venue": "kalshi", "k": "day", "p": "p_day", "universe": None, "x": 0.05, "min": 100},
    "T5": {"venue": "poly", "k": "day", "p": "p_day", "universe": None, "x": "fit", "min": 50},
    "placebo": {"venue": "kalshi", "k": "day", "p": "p_clim", "universe": None, "x": "fit", "min": 100},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=["weather", "fit", "test"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cli, nbs, asos = load_weather(a.data)
    stations = sorted({v[0] for v in KALSHI.values()})
    pst = sorted({v[0] for v in POLY.values()})
    models, climm, pmodels = build_models(cli, nbs, asos, stations, pst)
    ev = load_kalshi_events(a.data)
    if a.stage == "weather":     # weather-only checks, no prices: the error window and the parse check
        print(json.dumps({"parse_check": parse_check(ev, cli),
                          "fit_parse_check": parse_check({e: L for e, L in ev.items() if event_date(e) <= SPLIT},
                                                         cli),
                          "forecast_check_errwindow": forecast_check(cli, nbs, models, stations, ERR_START, ERR_END),
                          "cells": len(models), "clim_cells": len(climm), "poly_cells": len(pmodels),
                          "mean_abs_bias_day": float(np.mean([abs(m.mu) for k, m in models.items() if k[1] == "day"])),
                          "mean_sd_day": float(np.mean([m.sd for k, m in models.items() if k[1] == "day"])),
                          "mean_sd_eve": float(np.mean([m.sd for k, m in models.items() if k[1] == "eve"])),
                          "mean_sd_clim": float(np.mean([m.sd for m in climm.values()])),
                          "mean_sd_poly": float(np.mean([m.sd for m in pmodels.values()]))}, indent=1))
        return
    half = poly_half_spreads(a.data)
    period = a.stage
    krows = kalshi_rows(a.data, ev, period, cli, nbs, models, climm)
    prows = poly_rows(a.data, period, nbs, asos, pmodels, half)
    res = {"stage": period, "kalshi_bracket_rows": len(krows), "kalshi_events": len({r["event"] for r in krows}),
           "poly_bracket_rows": len(prows), "poly_events": len({r["event"] for r in prows}),
           "poly_half_spreads": half}
    rng = np.random.default_rng(SEED)
    if period == "fit":
        res["parse_check"] = {"fit": parse_check({e: L for e, L in ev.items() if event_date(e) <= SPLIT}, cli),
                              "all": parse_check(ev, cli)}
        res["error_models"] = {f"{k[0]}|{k[1]}|{k[2]}": {"n": len(m.r), "bias": m.mu, "sd": m.sd}
                               for k, m in sorted(models.items())}
        res["poly_error_models"] = {f"{k[0]}|{k[1]}": {"n": len(m.r), "bias": m.mu, "sd": m.sd}
                                    for k, m in sorted(pmodels.items())}
        res["forecast_check_errwindow"] = forecast_check(cli, nbs, models, stations, ERR_START, ERR_END)
        choice = {}
        for name, t in TESTS.items():
            rows = prows if t["venue"] == "poly" else krows
            if t["x"] == "fit":
                X, table = choose_x(rows, t["k"], t["p"], t["venue"], t["universe"], t["min"])
            else:
                X, table = t["x"], [{"X": t["x"], "bets": len(b), "ret": pooled(b) if b else None}
                                    for b in [run_rule(rows, t["k"], t["p"], t["x"], t["venue"], t["universe"])]]
            choice[name] = X
            bets = run_rule(rows, t["k"], t["p"], X, t["venue"], t["universe"])
            res[name] = {"X": X, "grid": table, "summary": summarize(bets, rows, t["k"], t["venue"], t["universe"],
                                                                     rng)}
        res["calibration_kalshi_day"] = calibration(krows, "day")
        res["calibration_poly_day"] = calibration(prows, "day")
        json.dump(choice, open(os.path.join(a.out, "fit_choice.json"), "w"), indent=1)
        json.dump(res, open(os.path.join(a.out, "results_fit.json"), "w"), indent=1, default=str)
        print(json.dumps(choice), "rows", len(krows), len(prows))
        return
    choice = json.load(open(os.path.join(a.out, "fit_choice.json")))
    res["forecast_check_test"] = forecast_check(cli, nbs, models, stations, SPLIT + timedelta(days=1),
                                                date(2026, 11, 29))
    allbets = {}
    for name, t in TESTS.items():
        rows = prows if t["venue"] == "poly" else krows
        X = choice[name]
        bets = run_rule(rows, t["k"], t["p"], X, t["venue"], t["universe"])
        allbets[name] = bets
        res[name] = {"X": X, "summary": summarize(bets, rows, t["k"], t["venue"], t["universe"], rng)}
        # descriptive only: the same rule at the other X values
        res[name]["other_x"] = [{"X": x, "bets": len(b), "ret": pooled(b) if b else None}
                                for x in XGRID for b in [run_rule(rows, t["k"], t["p"], x, t["venue"],
                                                                  t["universe"])]]
    res["calibration_kalshi_day"] = calibration(krows, "day")
    res["calibration_kalshi_eve"] = calibration(krows, "eve")
    res["calibration_poly_day"] = calibration(prows, "day")
    bycity = defaultdict(list)
    for b in allbets["T1"]:
        bycity[b["series"]].append(b)
    res["T1_by_city"] = {s: {"bets": len(v), "net_ret": pooled(v), "profit": sum(b["profit"] for b in v)}
                         for s, v in sorted(bycity.items())}
    bym = defaultdict(list)
    for b in allbets["T1"]:
        bym[b["d"][:7]].append(b)
    res["T1_by_month"] = {m: {"bets": len(v), "net_ret": pooled(v)} for m, v in sorted(bym.items())}
    json.dump(res, open(os.path.join(a.out, "results_test.json"), "w"), indent=1, default=str)
    with open(os.path.join(a.out, "bets_test.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["test", "event", "ticker", "d", "ask", "p", "edge", "n", "fee", "cost", "won", "profit"])
        for name, bets in allbets.items():
            for b in bets:
                w.writerow([name, b["event"], b["ticker"], b["d"], b["ask"], round(b["p"], 4), round(b["edge"], 4),
                            round(b["n"], 3), round(b["fee"], 4), round(b["cost"], 4), int(b["won"]),
                            round(b["profit"], 4)])
    print(json.dumps({k: {"bets": v["summary"].get("bets"), "ret": v["summary"].get("net_ret"),
                          "P": v["summary"].get("bootstrap", {}).get("P_le_0"), "pass": v["summary"].get("passes")}
                      for k, v in res.items() if k in TESTS}, indent=1))


if __name__ == "__main__":
    main()
