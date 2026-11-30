"""The one scoring run (PLAN.md sections 3, 6-8): every variant on every period, the two tests on the scored periods,
the verdicts for the frozen choices, and the sensitivities. Reads frozen.json; writes results.json.
Run once: python -I score.py   (about 30 minutes on one core)."""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import rules as R  # noqa: E402

K = 36
LEVEL = 0.05 / K
# SMOKE=1: a quick run of every code path with tiny resample counts, written to the scratch folder and not read
SMOKE = os.environ.get("SMOKE") == "1"
NB = 20 if SMOKE else 10000
OUT = os.path.join(C.RAW, "smoke_results.json") if SMOKE else os.path.join(C.HERE, "results.json")
T0 = time.time()
with open(os.path.join(C.HERE, "frozen.json")) as f:
    FROZEN = {k: v["params"] for k, v in json.load(f).items()}


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def summ(fam, pr, ann, net=None):
    net = pr["net"] if net is None else net
    h = pr["held"]
    hb = (h != 2).astype(float) if fam == "GEM" else h
    binary = fam not in ("VOL", "CVOL")
    s = C.summarize(pr["dates"], net, pr["cash"], hb, ann, pr["hold"], pr["level"], 20 if ann == 252 else 30, binary)
    if fam == "GEM":
        s["time_in_intl"] = float((h == 1).mean())
        s["time_in_bonds"] = float((h == 2).mean())
    return s


def hold_summ(pr, ann):
    return C.summarize(pr["dates"], pr["hold"], pr["cash"], np.ones(len(pr["hold"])), ann, pr["hold"], binary=False)


def tests(fam, pr, ann, block, B=NB, N=NB):
    net, hold, cash = pr["net"], pr["hold"], pr["cash"]
    obs_s, obs_d = C.sharpe(net, cash, ann), C.max_dd(net)
    pb_s, pb_d = C.block_bootstrap(net, hold, cash, ann, block, B=B)
    kind = {"VOL": "blocks", "CVOL": "blocks", "GEM": "spells"}.get(fam, "binary")
    pr_s, pr_d = C.random_timing(pr["held"], kind, pr["make"], cash, ann, obs_s, obs_d, N=N, block_id=pr["block"])
    return {"sharpe_minus_hold": obs_s - C.sharpe(hold, cash, ann), "dd_minus_hold": obs_d - C.max_dd(hold),
            "P_boot_sharpe": pb_s, "P_rand_sharpe": pr_s, "P_sharpe": max(pb_s, pr_s),
            "P_boot_dd": pb_d, "P_rand_dd": pr_d, "P_dd": max(pb_d, pr_d)}


def years_table(pr, net):
    a = C.year_returns(pr["dates"], net, 1)
    b = C.year_returns(pr["dates"], pr["hold"], 1)
    n = pd.Series(pr["dates"]).dt.year.value_counts().sort_index()
    return [{"year": int(y), "days": int(n[y]), "rule": float(a[y]), "hold": float(b[y])} for y in a.index]


def evaluate(fam, a, periods, tested, block, frozen_label):
    """All variants of a family on one asset. periods: {name: (start, end)}; tested: names that get P values."""
    ann = a.attrs["ann"]
    out = {}
    for p in R.GRID[fam]:
        lab = R.label(p)
        o = R.run(fam, p, a)
        first = a.index[int(np.argmax(~np.isnan(o["held"])))]
        res = {}
        for name, (s, e) in periods.items():
            s = max(pd.Timestamp(s), first)
            if s >= pd.Timestamp(e):
                continue
            pr = R.period_returns(fam, a, o, s, e)
            r = {"rule": summ(fam, pr, ann), "hold": hold_summ(pr, ann)}
            if name in tested:
                r["tests"] = tests(fam, pr, ann, block)
            if lab == frozen_label:
                r["years"] = years_table(pr, pr["net"])
                w = r["rule"]["time_in"]
                if fam != "GEM":
                    mix = C.fixed_mix(pr["hold"], pr["cash"], w, pr["dates"])
                    r["fixed_mix"] = C.summarize(pr["dates"], mix, pr["cash"], np.full(len(mix), w), ann,
                                                 pr["hold"], binary=False)
                if name in tested:
                    r["tests_1month_blocks"] = dict(zip(("P_boot_sharpe", "P_boot_dd"), C.block_bootstrap(
                        pr["net"], pr["hold"], pr["cash"], ann, 21 if ann == 252 else 30, B=NB)))
                    o0 = R.run(fam, p, a, lag=0)                  # same-close trading
                    if not np.isnan(o0["held"][a.index >= s]).any():
                        p0 = R.period_returns(fam, a, o0, s, e)
                        r["same_close"] = summ(fam, p0, ann)
            res[name] = r
        out[lab] = res
    return out


results = {"meta": {"k": K, "level": LEVEL, "frozen": FROZEN}}

# ---------------------------------------------------------------- stocks: SPY, QQQ (and the French index, shown)
stocks = {}
for t in ("SPY", "QQQ"):
    a = R.stock_asset(t)
    end = str(a.index[-1].date())
    stocks[t] = {}
    for fam in R.STOCK_FAMILIES:
        periods = {"before": ("1900-01-01", R.TUNE_END[fam]), "after": (R.AFTER[fam], end), "last3": (R.LAST3, end)}
        stocks[t][fam] = evaluate(fam, a, periods, {"after", "last3"}, 63, FROZEN[fam])
        log(t, fam, "done")
fr = R.french_asset()
fr_end = str(fr.index[-1].date())
stocks["FRENCH"] = {}
for fam in R.STOCK_FAMILIES:
    periods = {"before": ("1900-01-01", R.TUNE_END[fam]), "after": (R.AFTER[fam], fr_end)}
    stocks["FRENCH"][fam] = evaluate(fam, fr, periods, set(), 63, FROZEN[fam])
log("French done")
results["stocks"] = stocks

# ---------------------------------------------------------------- GEM (SPY, VEU, AGG)
g = R.gem_assets(train=False)
gend = str(g.index[-1].date())
results["gem"] = evaluate("GEM", g, {"before": ("1900-01-01", R.TUNE_END["GEM"]), "after": (R.AFTER["GEM"], gend),
                                     "last3": (R.LAST3, gend)}, {"after", "last3"}, 63, FROZEN["GEM"])
log("GEM done")

# ---------------------------------------------------------------- crypto
crypto = {}
for sym in R.COINS:
    a = R.crypto_asset(sym)
    end = str(a.index[-1].date())
    crypto[sym] = {}
    for fam in R.CRYPTO_FAMILIES:
        periods = {"tuning": ("2000-01-01", R.CRYPTO_TUNE_END), "holdout": (R.LAST3, end)}
        crypto[sym][fam] = evaluate(fam, a, periods, {"holdout"}, 91, FROZEN[fam])
    log(sym, "done")
results["crypto"] = crypto

# ---------------------------------------------------------------- crypto sensitivities (frozen variants, holdout)
sens = {}
for sym in R.COINS:
    for name, kw in (("cash_5pct", {"cash_rate": C.USDC_RATE}), ("unstaked", {"staked": False})):
        if name == "unstaked" and sym != "SOLUSDT":
            continue
        a = R.crypto_asset(sym, **kw)
        end = str(a.index[-1].date())
        for fam in R.CRYPTO_FAMILIES:
            p = next(q for q in R.GRID[fam] if R.label(q) == FROZEN[fam])
            o = R.run(fam, p, a)
            pr = R.period_returns(fam, a, o, R.LAST3, end)
            sens[f"{sym}_{fam}_{name}"] = {"rule": summ(fam, pr, 365), "hold": hold_summ(pr, 365)}
results["crypto_sensitivity"] = sens


# ---------------------------------------------------------------- verdicts (frozen choices only)
def verdict(primary, confirm=None):
    t = primary["tests"]
    better, safer = t["P_sharpe"] < LEVEL, t["P_dd"] < LEVEL
    v = "better" if better else ("safer for less" if safer else "no evidence")
    note = ""
    if confirm is not None and v != "no evidence":
        c = confirm["tests"]
        lately = c["sharpe_minus_hold"] > 0 if better else c["dd_minus_hold"] > 0
        note = "" if lately else "not confirmed lately"
    return {"verdict": v, "note": note, "P_sharpe": t["P_sharpe"], "P_dd": t["P_dd"]}


ver = {}
for t in ("SPY", "QQQ"):
    for fam in R.STOCK_FAMILIES:
        r = stocks[t][fam][FROZEN[fam]]
        ver[f"{fam} {t}"] = verdict(r["after"], r["last3"])
r = results["gem"][FROZEN["GEM"]]
ver["GEM"] = verdict(r["after"], r["last3"])
for sym in R.COINS:
    for fam in R.CRYPTO_FAMILIES:
        ver[f"{fam} {sym}"] = verdict(crypto[sym][fam][FROZEN[fam]]["holdout"])
results["verdicts"] = ver
results["meta"]["seconds"] = time.time() - T0

with open(OUT, "w") as f:
    json.dump(results, f, indent=1, default=float)
if not SMOKE:
    for k, v in ver.items():
        log(k, v)
