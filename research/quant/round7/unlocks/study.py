"""The token-unlock study: event paths, the 50 rule variants, both nulls and the month-block bootstrap (PLAN.md).

  python -I study.py fit    fitting period only: prices are cut at 2024-11-30 when loaded -> train_results.json,
                            paths_fit.csv
  python -I study.py test   the scored period, once, with frozen.json committed -> results.json, paths_test.csv,
                            trades_test.csv

Inputs: usable.csv and events_all.csv (this folder); spot/perp/funding parquet files (scratch, from prices.py).
"""
import csv
import json
import math
import os
import sys
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import HERE, PERP_FEE, SCRATCH, SPOT_FEE, perp_slippage  # noqa: E402

D0 = pd.Timestamp("2020-01-01")
FILTERS = ["ALL", "BIG", "TEAMINV", "ECO", "LINEAR"]
WINDOWS = {"A": (-30, 0), "B": (-7, 3), "C": (-14, 14), "D": (-30, 14), "E": (0, 14), "F": (0, 30)}
RULES = {"R1": ["A", "B", "C", "D"], "R2": ["A", "B", "C", "D"], "R3": ["E", "F"]}
VARIANTS = [(r, f, w) for r in RULES for f in FILTERS for w in RULES[r]]
K = len(VARIANTS)  # 50
BAR = 0.05 / K
PERIODS = {  # first day 0, last day 0, last price day
    "fit": (date(2020, 3, 1), date(2024, 10, 31), date(2024, 11, 30)),
    "test": (date(2024, 12, 1), date(2026, 10, 30), date(2026, 11, 29)),
}
R2_LAST_EXIT = {"fit": date(2024, 11, 30), "test": date(2026, 10, 31)}  # funding files end Oct 2026
SEASON = 45  # days of Binance history needed before day 0
PATH_T = list(range(-30, 31))
SHOW_T = [-30, -14, -7, -3, -1, 0, 3, 7, 14, 30]
NBOOT = 20000
LIQ = 1.9  # a 1x short is liquidated when a daily high reaches 1.9x the entry


def dn(x):
    return int((pd.Timestamp(x) - D0).days)


def day_str(n):
    return (D0 + pd.Timedelta(days=int(n))).date().isoformat()


def fnum(x):
    return float(x) if x not in ("", None) else 0.0


class Data:
    """Price matrices (token x day number), masked before each token's usable start and after the price cut."""

    def __init__(self, period):
        self.period = period
        first0, last0, last_price = PERIODS[period]
        self.first0, self.last0, self.last_price = dn(first0), dn(last0), dn(last_price)
        self.r2_last_exit = dn(R2_LAST_EXIT[period])
        uni = list(csv.DictReader(open(os.path.join(HERE, "usable.csv"))))
        self.toks = [u["slug"] for u in uni]
        self.ti = {t: i for i, t in enumerate(self.toks)}
        n, nd = len(uni), self.last_price + 1
        self.nd = nd
        self.usable_from = np.array([dn(u["usable_from"]) for u in uni])
        self.has_teaminv = np.array([int(u["has_teaminv"]) for u in uni], bool)
        self.sym = [u["spot"] for u in uni]
        cut = D0 + pd.Timedelta(days=self.last_price)
        spot = pd.read_parquet(os.path.join(SCRATCH, "spot.parquet"))
        spot = spot[spot["date"] <= cut]  # nothing after the period's last price day is ever loaded
        perp = pd.read_parquet(os.path.join(SCRATCH, "perp.parquet"))
        perp = perp[perp["date"] <= cut]
        fund = pd.read_parquet(os.path.join(SCRATCH, "funding.parquet"))
        fund = fund[fund["time"] < cut + pd.Timedelta(days=1)]
        self.S = np.full((n, nd), np.nan)
        self.SV = np.full((n, nd), np.nan)
        self.P = np.full((n, nd), np.nan)
        self.H = np.full((n, nd), np.nan)
        self.V = np.full((n, nd), np.nan)
        F = np.zeros((n, nd))
        sp = {s: g for s, g in spot.groupby("sym")}
        pp = {s: g for s, g in perp.groupby("sym")}
        ff = {s: g for s, g in fund.groupby("sym")}
        for i, u in enumerate(uni):
            g = sp.get(u["spot"])
            if g is not None:
                d = ((g["date"] - D0).dt.days).to_numpy()
                ok = (d >= self.usable_from[i]) & (d >= 0) & (d < nd)
                self.S[i, d[ok]] = g["close"].to_numpy()[ok]
                self.SV[i, d[ok]] = g["quote_vol"].to_numpy()[ok]
            if u["perp"]:
                g = pp.get(u["perp"])
                if g is not None:
                    d = ((g["date"] - D0).dt.days).to_numpy()
                    # a day with no volume is a delisted contract's flat placeholder, not a tradable price
                    ok = (d >= self.usable_from[i]) & (d >= 0) & (d < nd) & (g["quote_vol"].to_numpy() > 0)
                    self.P[i, d[ok]] = g["close"].to_numpy()[ok]
                    self.H[i, d[ok]] = g["high"].to_numpy()[ok]
                    self.V[i, d[ok]] = g["quote_vol"].to_numpy()[ok]
                g = ff.get(u["perp"])
                if g is not None:
                    d = ((g["time"].dt.normalize() - D0).dt.days).to_numpy()
                    ok = (d >= 0) & (d < nd)
                    np.add.at(F[i], d[ok], g["rate"].to_numpy()[ok])
        b = spot[spot["sym"] == "BTCUSDT"]
        self.btc = np.full(nd, np.nan)
        d = ((b["date"] - D0).dt.days).to_numpy()
        ok = (d >= 0) & (d < nd)
        self.btc[d[ok]] = b["close"].to_numpy()[ok]
        s = spot[spot["sym"] == "SOLUSDT"]
        self.sol = np.full(nd, np.nan)
        d = ((s["date"] - D0).dt.days).to_numpy()
        ok = (d >= 0) & (d < nd)
        self.sol[d[ok]] = s["close"].to_numpy()[ok]
        # funding received by a short from the entry close (day a) to the exit close (day b):
        # sum over days d in (a, b] of rate(d) x P(d-1) / P(a); cumQ makes it a difference of two sums
        Pf = pd.DataFrame(self.P.T).ffill().to_numpy().T
        Q = np.zeros_like(F)
        Q[:, 1:] = F[:, 1:] * np.nan_to_num(Pf[:, :-1])
        self.cumQ = np.cumsum(Q, axis=1)
        # finite-perp counts for "P finite on every day a..b" and "7 days of history before a"
        self.Pok = np.isfinite(self.P)
        self.cumPok = np.concatenate([np.zeros((n, 1)), np.cumsum(self.Pok, axis=1)], axis=1)
        self.Sok = np.isfinite(self.S)
        self.cumSok = np.concatenate([np.zeros((n, 1)), np.cumsum(self.Sok, axis=1)], axis=1)
        self.load_events()

    def load_events(self):
        n = len(self.toks)
        horizon = dn(date(2028, 12, 31))
        self.LE = np.zeros((n, horizon + 1), dtype=np.int32)  # large events (any filter) by day
        rows = []
        for e in csv.DictReader(open(os.path.join(HERE, "events_all.csv"))):
            i = self.ti.get(e["slug"])
            if i is None:
                continue
            d0 = dn(e["day0"])
            if d0 < 0 or d0 > horizon:
                continue
            ti, eco, lin = fnum(e["pct_cliff_teaminv"]), fnum(e["pct_cliff_eco"]), fnum(e["pct_lin30_teaminv"])
            fl = {"ALL": ti + eco >= 1, "BIG": ti + eco >= 5, "TEAMINV": ti >= 1, "ECO": eco >= 1, "LINEAR": lin >= 1}
            if not any(fl.values()):
                continue
            self.LE[i, d0] = 1
            rows.append({"tok": i, "d0": d0, "ti": ti, "eco": eco, "lin": lin, **fl})
        self.cumLE = np.concatenate([np.zeros((n, 1), np.int32), np.cumsum(self.LE, axis=1)], axis=1)
        ev = pd.DataFrame(rows)
        # eligible: day 0 in the period, spot closes for the token and BTC on every day -45..+30
        okp = (ev["d0"] >= self.first0) & (ev["d0"] <= self.last0)
        ev = ev[okp].copy()
        good = []
        for r in ev.itertuples():
            a, b = r.d0 - SEASON, r.d0 + 30
            good.append(a >= 0 and b < self.nd and self.cumSok[r.tok, b + 1] - self.cumSok[r.tok, a] == b - a + 1
                        and np.isfinite(self.btc[a:b + 1]).all())
        ev["eligible"] = good
        self.events_period_all = ev
        self.events = ev[ev["eligible"]].sort_values(["tok", "d0"]).reset_index(drop=True)

    # --- helpers -----------------------------------------------------------------------------------------
    def any_large(self, i, lo, hi):
        lo, hi = max(lo, 0), min(hi, self.cumLE.shape[1] - 2)
        return self.cumLE[i, hi + 1] - self.cumLE[i, lo] > 0

    def perp_ok(self, i, a, b):
        if a - 30 < 0 or b >= self.nd or b > self.r2_last_exit:
            return False
        if self.cumPok[i, b + 1] - self.cumPok[i, a] != b - a + 1:
            return False
        return self.cumPok[i, a] - self.cumPok[i, a - 30] >= 7

    def short(self, i, a, b):
        """Net return of a 1x perpetual short from the close of day a to the close of day b, and its details."""
        pa, pb = self.P[i, a], self.P[i, b]
        fund = (self.cumQ[i, b] - self.cumQ[i, a]) / pa
        vols = self.V[i, a - 30:a]
        slip = perp_slippage(float(np.nanmedian(vols)) if np.isfinite(vols).any() else 0.0)
        hi = float(np.nanmax(self.H[i, a + 1:b + 1])) if b > a else pa
        liq = hi >= LIQ * pa
        g = -1.0 if liq else -(pb / pa - 1) + fund - 2 * (PERP_FEE + slip)
        return g, hi / pa - 1, fund, slip, liq

    def spot_g(self, rule, i, a, b, extra_slip=False):
        r = self.S[i, b] / self.S[i, a] - 1
        cost = 2 * SPOT_FEE
        if extra_slip:
            vols = self.SV[i, a - 30:a]
            cost += 2 * perp_slippage(float(np.nanmedian(vols)) if np.isfinite(vols).any() else 0.0)
        return (-r if rule == "R1" else r) - cost

    def basket(self, rule, i, d0, a, b, extra_slip=False):
        """Mean gain of the same rule on similar tokens without a large unlock from a-7 to b+30 (N1)."""
        n = len(self.toks)
        if a < 0 or b >= self.nd:
            return None, 0
        cand = []
        for m in range(n):
            if m == i or not self.has_teaminv[m] or self.usable_from[m] > a - SEASON:
                continue
            if not (self.Sok[m, a] and self.Sok[m, b]):
                continue
            if self.any_large(m, a - 7, b + 30):
                continue
            if rule == "R2" and not self.perp_ok(m, a, b):
                continue
            cand.append(m)
        young = d0 - self.usable_from[i] < 365
        same = [m for m in cand if (d0 - self.usable_from[m] < 365) == young]
        mem = same if len(same) >= 5 else cand
        if len(mem) < 3:
            return None, len(mem)
        if rule == "R2":
            gs = [self.short(m, a, b)[0] for m in mem]
        else:
            gs = [self.spot_g(rule, m, a, b, extra_slip) for m in mem]
        return float(np.mean(gs)), len(mem)

    def null_same_token(self, rule, i, wa, wb, delay=0, extra_slip=False, cache=None):
        """Mean gain of the same rule on the same token, at every stand-in day 0 of the period with no large event
        within 7 days either side (N2). None if fewer than 20 such days."""
        key = (rule, i, wa, wb, delay, extra_slip)
        if cache is not None and key in cache:
            return cache[key]
        gs = []
        for x in range(self.first0, self.last0 + 1):
            if x - SEASON < self.usable_from[i]:
                continue
            a, b = x + wa + delay, x + wb + delay
            if a < 0 or b >= self.nd:
                continue
            if self.any_large(i, x - 7, x + 7):
                continue
            if rule == "R2":
                if not self.perp_ok(i, a, b):
                    continue
                gs.append(self.short(i, a, b)[0])
            else:
                if not (self.Sok[i, a] and self.Sok[i, b]):
                    continue
                gs.append(self.spot_g(rule, i, a, b, extra_slip))
        out = (float(np.mean(gs)), len(gs)) if len(gs) >= 20 else (None, len(gs))
        if cache is not None:
            cache[key] = out
        return out


def make_trades(D, rule, filt, win, delay=0, extra_slip=False, min_age=0, cache=None):
    wa, wb = WINDOWS[win]
    out = []
    ev = D.events[D.events[filt]]
    for i, g in ev.groupby("tok"):
        last_exit = -10 ** 9
        for r in g.sort_values("d0").itertuples():
            d0 = int(r.d0)
            if d0 - D.usable_from[i] < min_age:
                continue
            a, b = d0 + wa + delay, d0 + wb + delay
            if a <= last_exit or b >= D.nd:
                continue
            rec = {"tok": D.toks[i], "d0": d0, "a": a, "b": b, "size_pct": round(r.ti + r.eco, 3),
                   "lin_pct": round(r.lin, 3)}
            if rule == "R2":
                if not D.perp_ok(i, a, b):
                    continue
                gval, mae, fund, slip, liq = D.short(i, a, b)
                rec.update({"mae": mae, "funding": fund, "slip": slip, "liquidated": bool(liq)})
            else:
                if not (D.Sok[i, a] and D.Sok[i, b]):
                    continue
                gval = D.spot_g(rule, i, a, b, extra_slip)
                if rule == "R1":
                    rec["mae"] = float(np.nanmax(D.S[i, a:b + 1]) / D.S[i, a] - 1)
            bval, nb = D.basket(rule, i, d0, a, b, extra_slip)
            tval, nt = D.null_same_token(rule, i, wa, wb, delay, extra_slip, cache)
            rec.update({"G": gval, "B": bval, "n_basket": nb, "T": tval, "n_null_days": nt,
                        "D1": None if bval is None else gval - bval, "D2": None if tval is None else gval - tval})
            out.append(rec)
            last_exit = b
    return out


def months_of(D):
    first = D0 + pd.Timedelta(days=D.first0)
    last = D0 + pd.Timedelta(days=D.last0)
    return pd.period_range(first, last, freq="M")


def boot(D, trades, key, seed):
    """Mean of trades[key] and its one-sided P (mean > 0) by a circular moving-block bootstrap over months."""
    months = months_of(D)
    pos = {p: k for k, p in enumerate(months)}
    vals = [(pos[(D0 + pd.Timedelta(days=t["d0"])).to_period("M")], t[key]) for t in trades if t[key] is not None]
    if len(vals) < 2:
        return None, None, len(vals)
    mi = np.array([v[0] for v in vals])
    x = np.array([v[1] for v in vals], float)
    nm = len(months)
    sums = np.bincount(mi, weights=x, minlength=nm)
    cnts = np.bincount(mi, minlength=nm).astype(float)
    T = sums.sum() / cnts.sum()
    rng = np.random.default_rng(seed)
    block = 2
    nb = math.ceil(nm / block)
    starts = rng.integers(0, nm, size=(NBOOT, nb))
    idx = ((starts[:, :, None] + np.arange(block)[None, None, :]) % nm).reshape(NBOOT, -1)[:, :nm]
    S, C = sums[idx].sum(1), cnts[idx].sum(1)
    ok = C > 0
    Ts = S[ok] / C[ok]
    p = (1 + np.sum(Ts - T >= T)) / (1 + ok.sum())
    return float(T), float(p), len(vals)


def summarize(D, trades, seed, rule):
    n = len(trades)
    res = {"n": n, "tokens": len({t["tok"] for t in trades})}
    if n == 0:
        return res
    G = np.array([t["G"] for t in trades])
    span_days = D.last0 - D.first0 + 1
    res.update({
        "trades_per_month": round(n / (span_days / 30.44), 2),
        "mean_G": float(G.mean()), "median_G": float(np.median(G)), "win_rate": float((G > 0).mean()),
        "worst_G": float(G.min()), "best_G": float(G.max()),
        "avg_open_at_once": round(sum(t["b"] - t["a"] for t in trades) / span_days, 2),
        "usd_per_trade_2000": round(2000 * float(G.mean()), 1),
        "usd_per_year_2000_each": round(2000 * float(G.mean()) * n / (span_days / 365.25), 0),
    })
    w = trades[int(np.argmin(G))]
    res["worst_trade"] = {"tok": w["tok"], "day0": day_str(w["d0"]), "G": w["G"], "mae": w.get("mae"),
                          "liquidated": w.get("liquidated")}
    for key, s in (("G", 0), ("D1", 1), ("D2", 2)):
        m, p, k = boot(D, trades, key, seed * 10 + s)
        res[f"mean_{key}_boot"], res[f"P_{key}"], res[f"n_{key}"] = m, p, k
    if rule == "R2":
        res["liquidations"] = int(sum(t["liquidated"] for t in trades))
        alive = [t["funding"] for t in trades if not t["liquidated"]]  # a liquidated short stops paying funding
        res["mean_funding"] = float(np.mean(alive)) if alive else None
        res["mean_slip"] = float(np.mean([t["slip"] for t in trades]))
        res["worst_mae"] = float(max(t["mae"] for t in trades))
    return res


# --- event paths -------------------------------------------------------------------------------------------
def paths(D):
    """Average price path from the close of day -31, against BTC and against the basket, by bucket."""
    rows = []
    for r in D.events.itertuples():
        i, d0 = int(r.tok), int(r.d0)
        base = d0 - 31
        days = np.array(PATH_T) + d0
        if base < 0 or days[-1] >= D.nd:
            continue
        tok = D.S[i, days] / D.S[i, base]
        btc = D.btc[days] / D.btc[base]
        # basket: similar tokens with closes on every day of the span, no large event from day -38 to day +60
        cand = []
        for m in range(len(D.toks)):
            if m == i or not D.has_teaminv[m] or D.usable_from[m] > base - SEASON:
                continue
            if D.cumSok[m, days[-1] + 1] - D.cumSok[m, base] != days[-1] - base + 1:
                continue
            if D.any_large(m, base - 7, days[-1] + 30):
                continue
            cand.append(m)
        young = d0 - D.usable_from[i] < 365
        same = [m for m in cand if (d0 - D.usable_from[m] < 365) == young]
        mem = same if len(same) >= 5 else cand
        bask = np.mean(D.S[mem][:, days] / D.S[mem, base][:, None], axis=0) if len(mem) >= 3 else None
        size = r.ti + r.eco
        if r.ALL:
            sb = "1-2%" if size < 2 else "2-5%" if size < 5 else "5-10%" if size < 10 else ">=10%"
            grp = "team/investor" if r.eco < 0.1 else "ecosystem" if r.ti < 0.1 else "both"
        else:
            sb = grp = ""
        rows.append({"tok": i, "d0": d0, "ALL": bool(r.ALL), "LINEAR": bool(r.LINEAR), "size_bucket": sb,
                     "group": grp, "age": "<1y" if young else ">=1y", "vs_btc": tok / btc - 1,
                     "vs_basket": None if bask is None else tok / bask - 1, "raw": tok - 1})
    buckets = {"all large cliffs (ALL)": lambda x: x["ALL"], "linear starts (LINEAR)": lambda x: x["LINEAR"]}
    for sb in ("1-2%", "2-5%", "5-10%", ">=10%"):
        buckets[f"size {sb}"] = lambda x, sb=sb: x["size_bucket"] == sb
    for g in ("team/investor", "ecosystem", "both"):
        buckets[f"recipient {g}"] = lambda x, g=g: x["group"] == g
    for a in ("<1y", ">=1y"):
        buckets[f"on Binance {a} (ALL)"] = lambda x, a=a: x["ALL"] and x["age"] == a
    out = []
    for name, f in buckets.items():
        sel = [x for x in rows if f(x)]
        for kind in ("raw", "vs_btc", "vs_basket"):
            arr = np.array([x[kind] for x in sel if x[kind] is not None])
            if len(arr) == 0:
                continue
            for t in SHOW_T:
                j = PATH_T.index(t)
                out.append({"bucket": name, "measure": kind, "day": t, "n": len(arr),
                            "tokens": len({x["tok"] for x in sel if x[kind] is not None}),
                            "mean": round(float(arr[:, j].mean()), 5), "median": round(float(np.median(arr[:, j])), 5)})
    return out, rows


def per_month_counts(D):
    ev = D.events
    m = (D0 + pd.to_timedelta(ev["d0"], unit="D")).dt.to_period("M")
    nmonths = len(months_of(D))
    return {f: round(float(ev[f].sum()) / nmonths, 2) for f in FILTERS} | {
        "months": nmonths, "eligible_events": {f: int(ev[f].sum()) for f in FILTERS},
        "eligible_tokens": {f: int(ev[ev[f]]["tok"].nunique()) for f in FILTERS},
        "schedule_events_in_period": {f: int(D.events_period_all[f].sum()) for f in FILTERS},
        "busiest_month_ALL": str(m[ev["ALL"]].value_counts().idxmax()) if ev["ALL"].any() else ""}


def run(period):
    D = Data(period)
    cache = {}
    out = {"period": period, "K": K, "bar": BAR, "first_day0": day_str(D.first0), "last_day0": day_str(D.last0),
           "last_price_day": day_str(D.last_price), "events_per_month": per_month_counts(D), "variants": {}}
    all_trades = {}
    for k, (rule, filt, win) in enumerate(VARIANTS):
        tr = make_trades(D, rule, filt, win, cache=cache)
        name = f"{rule}-{filt}-{win}"
        out["variants"][name] = {"rule": rule, "filter": filt, "window": win, **summarize(D, tr, 1000 + k, rule)}
        all_trades[name] = tr
        v = out["variants"][name]
        print(f"{name:16s} n={v['n']:4d} meanG={v.get('mean_G', float('nan')):+.4f} "
              f"D1={v.get('mean_D1_boot') or float('nan'):+.4f} P1={v.get('P_D1') or float('nan'):.4f} "
              f"D2={v.get('mean_D2_boot') or float('nan'):+.4f} P2={v.get('P_D2') or float('nan'):.4f}", flush=True)
    prows, _ = paths(D)
    with open(os.path.join(HERE, f"paths_{period}.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(prows[0].keys()))
        w.writeheader()
        w.writerows(prows)
    return D, out, all_trades


def main():
    period = sys.argv[1]
    if period == "fit":
        D, out, _ = run("fit")
        json.dump(out, open(os.path.join(HERE, "train_results.json"), "w"), indent=1)
        return
    assert period == "test"
    frozen = json.load(open(os.path.join(HERE, "frozen.json")))
    fit = json.load(open(os.path.join(HERE, "train_results.json")))
    D, out, all_trades = run("test")
    for name, v in out["variants"].items():
        f = fit["variants"][name]
        fit_ok = (f.get("mean_D1_boot") or -1) > 0 and (f.get("mean_D2_boot") or -1) > 0
        v["fit_mean_D1"], v["fit_mean_D2"], v["fit_mean_G"] = f.get("mean_D1_boot"), f.get("mean_D2_boot"), \
            f.get("mean_G")
        v["passes"] = bool(v["n"] >= 30 and v.get("mean_G", -1) > 0 and (v.get("P_D1") or 1) < BAR
                           and (v.get("P_D2") or 1) < BAR and fit_ok)
    out["frozen"] = frozen
    # sensitivities for the picks (shown, never scored)
    sens = {}
    for rule, name in frozen["picks"].items():
        _, filt, win = name.split("-")
        cache = {}
        variants = {"as scored": dict(), "one day later": dict(delay=1), "only tokens on Binance >= 1 year":
                    dict(min_age=365)}
        if rule != "R2":
            variants["spot costs plus volume slippage"] = dict(extra_slip=True)
        sens[name] = {}
        for label, kw in variants.items():
            tr = make_trades(D, rule, filt, win, cache=cache, **kw)
            sens[name][label] = summarize(D, tr, 7, rule)
        tr = all_trades[name]
        if len(tr) >= 20:
            G = np.array([t["G"] for t in tr])
            dev = np.abs(G - np.median(G))
            drop = set(np.argsort(-dev, kind="stable")[: math.ceil(0.01 * len(tr))])  # by rank: ties (e.g. -100%
            keep = [t for j, t in enumerate(tr) if j not in drop]  # liquidations) must not keep everything
            sens[name]["dropping the 1% most extreme trades"] = summarize(D, keep, 7, rule)
    out["sensitivities"] = sens
    # comparisons over the scored span (close of 2024-11-30 to close of 2026-11-29)
    a, b = dn(date(2024, 11, 30)), D.last_price
    yrs = (b - a) / 365.25
    btc, sol = D.btc[b] / D.btc[a] - 1, D.sol[b] / D.sol[a] - 1
    out["benchmarks"] = {"years": round(yrs, 3), "BTC_hold": float(btc), "SOL_hold": float(sol),
                         "SOL_hold_staked_5pct": float((1 + sol) * 1.05 ** yrs - 1),
                         "BTC_per_year": float((1 + btc) ** (1 / yrs) - 1),
                         "SOL_staked_per_year": float(((1 + sol) * 1.05 ** yrs) ** (1 / yrs) - 1)}
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    keep_cols = ["tok", "d0", "a", "b", "size_pct", "lin_pct", "G", "B", "T", "D1", "D2", "mae", "funding", "slip",
                 "liquidated", "n_basket", "n_null_days"]
    with open(os.path.join(HERE, "trades_test.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["variant"] + keep_cols)
        for name, tr in all_trades.items():  # the picks and the ALL filter's variants (keeps the file small)
            if name not in frozen["picks"].values() and "-ALL-" not in name:
                continue
            for t in tr:
                w.writerow([name] + [day_str(t[c]) if c in ("d0", "a", "b") else
                                     (round(t[c], 5) if isinstance(t.get(c), float) else t.get(c, ""))
                                     for c in keep_cols])
    print("passes:", [n for n, v in out["variants"].items() if v["passes"]])


if __name__ == "__main__":
    main()
