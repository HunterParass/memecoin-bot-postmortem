"""Score the rule (PLAN.md sections 4-7) on one period.

    python -I score.py --period fit --jobs <scratch>/jobs/jobs.jsonl --data <scratch>/kfit --klist <scratch>/klist \
        --out results_fit.json
    python -I score.py --period test ... --x4 <fitted X, from fit_choice.json> --out results_test.json

Builds every market's two sides at each decision time (the quote from the hourly candle, confirmed by a taker trade on
that side in the hour before, price = max(quote, last such trade)), the nowcast's probabilities, the rule's bets for
V1-V4, the no-change placebo, the random-bracket null, calibration, capacity and the account runs.
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime

import numpy as np
from scipy.special import ndtr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ET, SEED, kalshi_fee  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = "2025-01-01"
VARIANTS = {"V1": ("headline", "db", 0.05), "V2": ("core", "db", 0.05), "V3": ("headline", "mo", 0.05),
            "V4": ("headline", "db", None)}
K = 4
ALPHA = 0.05 / K
NB = 10000


# ---- the nowcast side ------------------------------------------------------------------------------------------
def load_nowcast():
    rel = {r["month"]: r for r in csv.DictReader(open(os.path.join(HERE, "releases.csv")))}
    daily = {}
    for r in csv.DictReader(open(os.path.join(HERE, "nowcast_daily.csv"))):
        daily.setdefault(r["month"], []).append(r)
    return rel, daily


def fnum(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def fit_errors(rel, kind, mode="nowcast", since=None):
    """Fit-period errors: first-release actual minus the forecast (the nowcast the day before the BLS release, or
    last month's first actual for the placebo), months with a BLS release before 2025-01-01."""
    col = "cpi" if kind == "headline" else "core"
    out = []
    for r in rel.values():
        if not r["release"] or r["release"] >= SPLIT or (since and r["release"] < since):
            continue
        a = fnum(r["actual_" + col])
        f = fnum(r["nowcast_" + col]) if mode == "nowcast" else fnum(r["prev_actual_" + col])
        if a is not None and f is not None:
            out.append(a - f)
    return np.array(out)


class Model:
    def __init__(self, errors, gaussian=False):
        self.e = errors
        self.g = gaussian
        self.h = 1.06 * errors.std(ddof=1) * len(errors) ** (-0.2)
        self.mu, self.sd = errors.mean(), errors.std(ddof=1)

    def p_yes(self, n, t):
        """P(unrounded change >= t + 0.05), i.e. the published single-decimal figure is above t."""
        if self.g:
            return float(ndtr((n + self.mu - t - 0.05) / self.sd))
        return float(ndtr((n + self.e - t - 0.05) / self.h).mean())


def nowcast_at(daily, month, kind, T):
    col = "nowcast_cpi" if kind == "headline" else "nowcast_core"
    t = datetime.fromtimestamp(T, ET)
    best = None
    for r in daily.get(month, []):
        d = r["date"]
        v = fnum(r[col])
        if v is None:
            continue
        td = t.date().isoformat()
        if d < td or (d == td and t.hour >= 11):
            if best is None or d > best[0]:
                best = (d, v)
    return best


# ---- the market side -------------------------------------------------------------------------------------------
def quote_at(candles, T):
    """Last hourly candle ending at or before T, within 6 hours: (yes_bid, yes_ask)."""
    best = None
    for row in candles:
        e = row[0]
        if e is None or e > T or e < T - 6 * 3600:
            continue
        if best is None or e > best[0]:
            best = row
    if best is None:
        return None, None
    return best[1], best[2]


def sides_at(job, candles, trades, T, quote_only=False):
    """The market's tradable sides at T: list of dicts (side, p, quote, last, spread, cap_contracts)."""
    bid, ask = quote_at(candles, T)
    win = [tr for tr in trades if T - 3600 <= tr[0] <= T]
    out = []
    spread = None if bid is None or ask is None else ask - bid
    for side in ("yes", "no"):
        if side == "yes":
            q = ask if ask is not None and 0 < ask < 1 else None
        else:
            q = 1 - bid if bid is not None and 0 < bid < 1 else None
        conf = [tr for tr in win if tr[2] == side]
        if q is None or not conf:
            continue
        last = conf[-1][1] if side == "yes" else 1 - conf[-1][1]
        p = q if quote_only else max(q, last)
        p = round(p, 4)
        cap = sum(tr[3] for tr in conf if ((tr[1] if side == "yes" else 1 - tr[1]) <= p + 1e-9))
        elig = 0.05 <= p <= 0.95 and spread is not None and spread <= 0.10 + 1e-9
        out.append({"side": side, "p": p, "quote": q, "last": last, "spread": spread, "cap": cap, "elig": elig})
    return out


def last_trade_price(trades, T):
    win = [tr for tr in trades if T - 3600 <= tr[0] <= T]
    return win[-1][1] if win else None


# ---- build every (release, decision, market) row ---------------------------------------------------------------
def build(a, rel, daily, models, quote_only=False):
    jobs = [json.loads(x) for x in open(a.jobs)]
    jobs = [j for j in jobs if j["period"] == a.period]
    cand = {json.loads(x)["key"]: json.loads(x) for x in open(os.path.join(a.data, "candles.jsonl"))}
    trad = {json.loads(x)["key"]: json.loads(x) for x in open(os.path.join(a.data, "trades.jsonl"))}
    res = {}
    for s in ("KXCPI", "KXCPICORE"):
        for x in open(os.path.join(a.klist, f"sealed_{s}.jsonl")):
            r = json.loads(x)
            res[r["ticker"]] = r.get("result")
    rows, missing = [], 0
    for j in jobs:
        c, t = cand.get(j["key"]), trad.get(j["key"])
        if c is None or t is None:
            missing += 1
            continue
        for dec in ("db", "mo"):
            if dec == "mo" and not j["has_mo"]:
                continue
            T = j[dec]
            nc = nowcast_at(daily, j["month"], j["kind"], T)
            prev = fnum(rel.get(j["month"], {}).get("prev_actual_" + ("cpi" if j["kind"] == "headline" else "core")))
            out = res.get(j["ticker"])
            row = {"ticker": j["ticker"], "kind": j["kind"], "month": j["month"], "R": j["R"], "dec": dec, "T": T,
                   "strike": j["strike"], "result": out, "nowcast": nc[1] if nc else None,
                   "nowcast_day": nc[0] if nc else None, "prev": prev,
                   "last_trade": last_trade_price(t["trades"], T),
                   "sides": sides_at(j, c["candles"], t["trades"], T, quote_only)}
            for name, m in models[j["kind"]].items():
                f = row["prev"] if name == "placebo" else row["nowcast"]
                row["p_" + name] = None if f is None else m.p_yes(f, j["strike"])
            rows.append(row)
    return rows, missing


# ---- the rule, the nulls, the statistics ------------------------------------------------------------------------
def bets_for(rows, kind, dec, X, prob="nowcast"):
    bets = []
    for r in rows:
        if r["kind"] != kind or r["dec"] != dec or r["result"] not in ("yes", "no"):
            continue
        py = r.get("p_" + prob)
        if py is None:
            continue
        for s in r["sides"]:
            if not s["elig"]:
                continue
            P = py if s["side"] == "yes" else 1 - py
            fee = kalshi_fee(s["p"])
            edge = P - s["p"] - fee
            if edge > X + 1e-12:
                won = r["result"] == s["side"]
                bets.append({"R": r["R"], "month": r["month"], "ticker": r["ticker"], "strike": r["strike"],
                             "side": s["side"],
                             "p": s["p"], "fee": fee, "P": round(P, 4), "edge": round(edge, 4), "won": won,
                             "pnl": (1.0 if won else 0.0) / (s["p"] + fee) - 1.0, "cap": s["cap"],
                             "cap_usd": s["cap"] * s["p"], "T": r["T"]})
    return bets


def releases_of(rows, kind, dec):
    return sorted({r["R"] for r in rows if r["kind"] == kind and r["dec"] == dec})


def pooled(bets):
    return float(np.mean([b["pnl"] for b in bets])) if bets else None


def boot(bets, rels, rng):
    by = {R: [b["pnl"] for b in bets if b["R"] == R] for R in rels}
    s = np.array([sum(by[R]) for R in rels])
    n = np.array([len(by[R]) for R in rels])
    idx = rng.integers(0, len(rels), size=(NB, len(rels)))
    S, N = s[idx].sum(1), n[idx].sum(1)
    Rb = np.where(N > 0, S / np.maximum(N, 1), 0.0)
    return float((Rb <= 0).mean()), float(np.percentile(Rb, 5)), float(np.percentile(Rb, 95))


def random_null(rows, kind, dec, bets, rng):
    """Same releases, same number of bets, random eligible sides (distinct markets) at the same time and prices."""
    need = {}
    for b in bets:
        need[b["R"]] = need.get(b["R"], 0) + 1
    pools = {}
    for r in rows:
        if r["kind"] != kind or r["dec"] != dec or r["R"] not in need or r["result"] not in ("yes", "no"):
            continue
        for s in r["sides"]:
            if s["elig"]:
                fee = kalshi_fee(s["p"])
                pnl = (1.0 if r["result"] == s["side"] else 0.0) / (s["p"] + fee) - 1.0
                pools.setdefault(r["R"], []).append((r["ticker"], pnl))
    out = np.zeros(NB)
    tot = sum(need.values())
    for i in range(NB):
        acc = 0.0
        for R, n in need.items():
            pool = pools[R]
            order = rng.permutation(len(pool))
            seen, k = set(), 0
            for o in order:
                tk, pnl = pool[o]
                if tk in seen:
                    continue
                seen.add(tk)
                acc += pnl
                k += 1
                if k == n:
                    break
        out[i] = acc / tot
    return out


def buy_all(rows, kind, dec):
    pnls = []
    for r in rows:
        if r["kind"] != kind or r["dec"] != dec or r["result"] not in ("yes", "no"):
            continue
        for s in r["sides"]:
            if s["elig"]:
                fee = kalshi_fee(s["p"])
                pnls.append((1.0 if r["result"] == s["side"] else 0.0) / (s["p"] + fee) - 1.0)
    return {"bets": len(pnls), "R": float(np.mean(pnls)) if pnls else None}


def account(bets, start):
    """Each release: every bet stakes min(10% of the account at the start of the release, its capacity)."""
    v = start
    by = {}
    for b in bets:
        by.setdefault(b["R"], []).append(b)
    staked = []
    for R in sorted(by):
        v0 = v
        for b in by[R]:
            stake = min(0.10 * v0, b["cap_usd"])
            staked.append(stake)
            v += stake * b["pnl"]
    return {"end": round(v, 2), "stakes_median": round(float(np.median(staked)), 2) if staked else 0,
            "stakes_total": round(float(np.sum(staked)), 2)}


def calibration(rows, kind, dec):
    """Kalshi's last trade price in the hour before T (YES probability) vs outcomes and vs the model."""
    pts = [(r["last_trade"], r["p_nowcast"], r["p_placebo"], 1.0 if r["result"] == "yes" else 0.0) for r in rows
           if r["kind"] == kind and r["dec"] == dec and r["result"] in ("yes", "no") and r["last_trade"] is not None
           and r["p_nowcast"] is not None]
    if not pts:
        return None
    A = np.array([[x if x is not None else np.nan for x in p] for p in pts])
    mk, md, pl, y = A[:, 0], A[:, 1], A[:, 2], A[:, 3]
    bins = [0, 0.05, 0.2, 0.4, 0.6, 0.8, 0.95, 1.0001]
    tab = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (mk >= lo) & (mk < hi)
        if m.sum():
            tab.append({"bin": f"{lo:.2f}-{min(hi, 1):.2f}", "n": int(m.sum()), "price": round(float(mk[m].mean()), 3),
                        "model": round(float(md[m].mean()), 3), "freq": round(float(y[m].mean()), 3)})
    ok = ~np.isnan(pl)
    return {"n": len(pts), "brier_market": round(float(((mk - y) ** 2).mean()), 4),
            "brier_nowcast": round(float(((md - y) ** 2).mean()), 4),
            "brier_placebo": round(float(((pl[ok] - y[ok]) ** 2).mean()), 4) if ok.any() else None,
            "brier_blend": round(float(((0.5 * mk + 0.5 * md - y) ** 2).mean()), 4), "bins": tab}


def score_variant(rows, name, kind, dec, X, rng, prob="nowcast", null=True):
    bets = bets_for(rows, kind, dec, X, prob)
    rels = releases_of(rows, kind, dec)
    out = {"variant": name, "kind": kind, "dec": dec, "X": X, "prob": prob, "releases": len(rels),
           "bets": len(bets), "releases_with_bets": len({b["R"] for b in bets}), "R": pooled(bets),
           "wins": sum(b["won"] for b in bets)}
    if bets:
        out["P"], out["lo90"], out["hi90"] = boot(bets, rels, rng)
        if null:
            nl = random_null(rows, kind, dec, bets, rng)
            out["null_mean"] = float(nl.mean())
            out["null_pos"] = float((nl >= out["R"] - 1e-12).mean())
        out["cap_usd_median"] = float(np.median([b["cap_usd"] for b in bets]))
        out["cap_usd_total"] = float(np.sum([b["cap_usd"] for b in bets]))
        out["acct2000"] = account(bets, 2000.0)
        out["acct700"] = account(bets, 700.0)
        out["passes"] = bool(out["R"] > 0 and out["P"] < ALPHA and out.get("null_pos", 1) < ALPHA
                             and out["bets"] >= 10 and out["releases_with_bets"] >= 5)
    else:
        out["passes"] = False
    out["by_release"] = {}
    for R in rels:
        bb = [b for b in bets if b["R"] == R]
        out["by_release"][R] = {"bets": len(bb), "pnl": round(sum(b["pnl"] for b in bb), 4),
                                "detail": [f"above {b['strike']:g}: {b['side']} @{b['p']:.2f} P={b['P']:.2f} "
                                           f"{'won' if b['won'] else 'lost'}" for b in bb]}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=["fit", "test"], required=True)
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--klist", required=True)
    ap.add_argument("--x4", type=float, default=None, help="V4's X (test period: from fit_choice.json)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--rows-out", default=None, help="write the per-market rows here (scratch)")
    a = ap.parse_args()
    rng = np.random.default_rng(SEED)
    rel, daily = load_nowcast()
    models = {}
    for kind in ("headline", "core"):
        e, e0 = fit_errors(rel, kind), fit_errors(rel, kind, "placebo")
        models[kind] = {"nowcast": Model(e), "placebo": Model(e0), "gauss": Model(e, gaussian=True),
                        "recent": Model(fit_errors(rel, kind, since="2021-01-01"))}
    rows, missing = build(a, rel, daily, models)
    if a.rows_out:
        with open(a.rows_out, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    out = {"period": a.period, "markets_missing": missing, "rows": len(rows),
           "errors": {k: {"n": len(m["nowcast"].e), "mean": round(float(m["nowcast"].mu), 4),
                          "sd": round(float(m["nowcast"].sd), 4), "h": round(float(m["nowcast"].h), 4),
                          "placebo_sd": round(float(m["placebo"].sd), 4), "recent_n": len(m["recent"].e),
                          "recent_sd": round(float(m["recent"].sd), 4)} for k, m in models.items()},
           "coverage": {}}
    for kind in ("headline", "core"):
        for dec in ("db", "mo"):
            rr = [r for r in rows if r["kind"] == kind and r["dec"] == dec]
            out["coverage"][f"{kind}_{dec}"] = {
                "markets": len(rr), "releases": len({r["R"] for r in rr}),
                "with_trade_in_hour": sum(r["last_trade"] is not None for r in rr),
                "eligible_sides": sum(s["elig"] for r in rr for s in r["sides"]),
                "eligible_releases": len({r["R"] for r in rr if any(s["elig"] for s in r["sides"])})}
    # V4's X: chosen on the fit period
    if a.period == "fit":
        grid = []
        for xp in range(0, 21):
            b = bets_for(rows, "headline", "db", xp / 100)
            grid.append({"X": xp, "bets": len(b), "R": pooled(b)})
        ok = [g for g in grid if g["bets"] >= 20 and g["R"] is not None]
        x4 = max(ok, key=lambda g: (g["R"], -g["X"]))["X"] / 100 if ok else 0.05
        out["x_grid"] = grid
    else:
        x4 = a.x4
    out["x4"] = x4
    out["variants"] = {}
    for name, (kind, dec, X) in VARIANTS.items():
        X = x4 if X is None else X
        out["variants"][name] = score_variant(rows, name, kind, dec, X, rng)
        out["variants"][name + "_placebo"] = score_variant(rows, name, kind, dec, X, rng, "placebo", null=False)
        out["variants"][name + "_gauss"] = score_variant(rows, name, kind, dec, X, rng, "gauss", null=False)
        out["variants"][name + "_recent"] = score_variant(rows, name, kind, dec, X, rng, "recent", null=False)
    # sensitivity: price = the quote alone
    rows_q, _ = build(a, rel, daily, models, quote_only=True)
    for name, (kind, dec, X) in VARIANTS.items():
        X = x4 if X is None else X
        out["variants"][name + "_quoteonly"] = score_variant(rows_q, name, kind, dec, X, rng, null=False)
    out["buy_all"] = {f"{k}_{d}": buy_all(rows, k, d) for k in ("headline", "core") for d in ("db", "mo")}
    out["calibration"] = {f"{k}_{d}": calibration(rows, k, d) for k in ("headline", "core") for d in ("db", "mo")}
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1)
    for name in VARIANTS:
        v = out["variants"][name]
        print(name, "bets", v["bets"], "rel", v["releases_with_bets"], "R", v["R"], "P", v.get("P"),
              "null", v.get("null_pos"), "pass", v["passes"], "| placebo R", out["variants"][name + "_placebo"]["R"])
    print("x4", x4, "missing", missing)


if __name__ == "__main__":
    main()
