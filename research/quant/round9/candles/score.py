"""Score the frozen tests once on the scored period (PLAN.md 7-8) and write results.json.

Usage: R9CANDLES_RAW=<folder> python -I score.py            (the one scored run)
       R9CANDLES_RAW=<folder> python -I score.py --dry-fit  (the same code on the fit period only, written to the raw
                                                            folder: a mechanics check before the scored run)
"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import candles as K  # noqa: E402
import common as C  # noqa: E402
import data as D  # noqa: E402
import engine as E  # noqa: E402
import study as S  # noqa: E402

RAND_PATHS = 200
VAR_REPS = 2000


def cash_daily_for(m, dt):
    if m["kind"] == "crypto":
        return None
    a = m["assets"]["SPY"]
    idx = {int(t): i for i, t in enumerate(a["t"])}
    return np.array([a["cash"][idx[int(t)]] if int(t) in idx else 0.0 for t in dt])


def test_block(m, sl, times, fz, reps, rng, full=True, ret_key="oo", cash_rate=None):
    """Everything reported for one rule on one period."""
    ev = S.evaluate(m, sl, times, fz["patterns"], fz["rule"], fz["H"], reps, rng, ret_key, cash_rate)
    p_c, p_u, _ = E.block_bootstrap(ev["d"], 20, reps, rng)
    own = ev["own_sum"]
    p_rand = float((1 + np.sum(ev["rand_sums"] >= own - 1e-15)) / (reps + 1))
    out = {"D_hold_per_day": ev["D_hold"], "D_rand_per_day": ev["D_rand"], "P_hold": p_c, "P_hold_uncentred": p_u,
           "P_rand": p_rand, "rand_share_at_least_as_good": float(np.mean(ev["rand_sums"] >= own - 1e-15)),
           "days": ev["days"], "bars": ev["bars"], "check_own_vs_run": ev["check_own_vs_run"]}
    if not full:
        return out, ev
    cd = cash_daily_for(m, ev["dt"])
    out["rule"] = E.summary(m, times, ev["port"], cd)
    out["hold"] = E.summary(m, times, ev["hold"], cd)
    out["trades"] = E.trade_stats(m, sl, ev["pos_all"], fz["rule"], ret_key)
    out["trades"]["per_year"] = out["trades"]["trades"] / out["rule"]["years"]
    out["trades"]["per_slot_year"] = out["trades"]["trades"] / (sum(len(p) for p in ev["pos_all"]) / m["per_year"])
    paths = E.random_portfolios(m, sl, times, ev["pos_all"], fz["rule"], RAND_PATHS, rng, ret_key, cash_rate)
    rs = [E.summary(m, times, p, cd) for p in paths]
    out["random_median"] = {k: float(np.median([r[k] for r in rs])) for k in ("total", "cagr", "usd_2000",
                                                                            "max_dd", "sharpe")}
    for b in (5, 60):
        out[f"P_hold_block{b}"] = E.block_bootstrap(ev["d"], b, reps, rng)[0]
    return out, ev


def context(markets, period):
    """Holding BTC, SOL, SPY, QQQ, staked SOL and T-bills over the period (no rule)."""
    out = {}
    cm = markets.get("crypto1d")
    if cm is not None:
        p0, p1 = (D.ymd_to_ms(x) for x in E.PERIODS["crypto"][period])
        for b in ("BTC", "ETH", "SOL"):
            a = cm["assets"][b]
            k = np.nonzero((a["t"] >= p0) & (a["t"] < p1))[0]
            if len(k) == 0:
                continue
            g = float(a["c"][k[-1]] / a["o"][k[0]] * (1 - E.COST["crypto"]))
            yrs = len(k) / 365.25
            out[f"hold_{b}"] = {"total": g - 1, "cagr": g ** (1 / yrs) - 1, "usd_2000": 2000 * g, "years": yrs,
                                "from": D.ms_to_ymd(a["t"][k[0]])}
            if b == "SOL":
                gs = g * 1.05 ** yrs
                out["hold_SOL_staked_5pct"] = {"total": gs - 1, "cagr": gs ** (1 / yrs) - 1, "usd_2000": 2000 * gs}
    sm = markets.get("stocks")
    if sm is not None:
        for kind in ("stocks", "crypto"):
            p0, p1 = E.PERIODS[kind][period]
            a = sm["assets"]["SPY"]
            k = np.nonzero((a["t"] >= D.ymd_to_ms(p0)) & (a["t"] < D.ymd_to_ms(p1)))[0]
            g = float(np.prod(1 + a["cash"][k]))
            yrs = (a["t"][k[-1]] - a["t"][k[0]]) / (365.25 * D.DAY_MS)
            out[f"tbills_{kind}_window"] = {"total": g - 1, "cagr": g ** (1 / yrs) - 1, "usd_2000": 2000 * g}
        p0, p1 = (D.ymd_to_ms(x) for x in E.PERIODS["stocks"][period])
        for t in ("SPY", "QQQ"):
            a = sm["assets"][t]
            k = np.nonzero((a["t"] >= p0) & (a["t"] < p1))[0]
            k = k[k >= int(np.argmax(a["t"] >= D.ymd_to_ms("2001-01-01")))] if period == "fit" else k
            # bought at the first close, dividends reinvested on ex-dates (close to close)
            g = float(np.prod(1 + a["cc"][k[1:]]) * (1 - E.COST["stocks"]))
            yrs = (a["t"][k[-1]] - a["t"][k[0]]) / (365.25 * D.DAY_MS)
            out[f"hold_{t}"] = {"total": g - 1, "cagr": g ** (1 / yrs) - 1, "usd_2000": 2000 * g, "years": yrs,
                                "from": D.ms_to_ymd(a["t"][k[0]])}
    return out


def main(period):
    t0 = time.time()
    frozen = json.load(open(os.path.join(C.HERE, "frozen.json")))
    now = S.code_hash()
    changed = [f for f, h in frozen["code_sha256"].items() if now.get(f) != h]
    rng = np.random.default_rng(C.SEED + (1 if period == "score" else 2))
    res = {"period": period, "code_changed_since_frozen": changed, "tests": {}, "tables": {}, "variants": {},
           "fit_period_of_frozen": {}}
    markets, setups = {}, {}
    for mk in ("crypto1d", "crypto4h", "stocks"):
        markets[mk] = S.build(mk)
        setups[mk] = S.setup(markets[mk], period)
        m, (sl, times, _) = markets[mk], setups[mk]
        res["tables"][mk] = {"slots": len(sl), "bars": len(times), "patterns": E.pattern_table(m, sl, times)}
        if m["kind"] == "crypto":
            res["tables"][mk]["strict_counts"] = {
                p: int(sum(m["assets"][s["asset"]]["sig_strict"][p][s["k0"]:s["k1"] + 1].sum() for s in sl))
                for p in K.ALL}
        print(mk, "slots", len(sl), "bars", len(times), f"{time.time() - t0:.0f}s", flush=True)
    for name, fz in frozen["tests"].items():
        m = markets[fz["market"]]
        sl, times, _ = setups[fz["market"]]
        if fz["H"] is None:
            res["tests"][name] = {"verdict": "no evidence (no pattern survived the fit)"}
            continue
        out, ev = test_block(m, sl, times, fz, frozen["reps"], rng)
        ok = out["D_hold_per_day"] > 0 and out["P_hold"] < S.ALPHA and out["P_rand"] < S.ALPHA
        out["verdict"] = "passes" if ok else "no evidence"
        out["frozen"] = fz
        res["tests"][name] = out
        print(name, fz["label"], f"D_hold {out['D_hold_per_day']:+.5f}/day P_hold {out['P_hold']:.4f} "
              f"P_rand {out['P_rand']:.4f} -> {out['verdict']}  {time.time() - t0:.0f}s", flush=True)
        # the same frozen rule on the fit period (no verdict)
        if period == "score":
            sl_f, times_f, _ = S.setup(m, "fit")
            o2, _ = test_block(m, sl_f, times_f, fz, VAR_REPS, rng)
            res["fit_period_of_frozen"][name] = o2
    # variants, no verdict
    var = res["variants"]
    for name, t in S.TESTS.items():
        m = markets[t["market"]]
        for per in (("fit", "score") if period == "score" else ("fit",)):
            sl, times, _ = S.setup(m, per)
            for H in E.HOLDS:
                fz = {"rule": t["rule"], "patterns": t["candidates"], "H": H}
                o, ev = test_block(m, sl, times, fz, VAR_REPS, rng, full=False)
                o["cagr_rule"] = E.summary(m, times, ev["port"])["cagr"]
                o["cagr_hold"] = E.summary(m, times, ev["hold"])["cagr"]
                var.setdefault("no_selection", {}).setdefault(name, {}).setdefault(per, {})[H] = o
        print("variants", name, f"{time.time() - t0:.0f}s", flush=True)
    for name, fz in frozen["tests"].items():
        if fz["H"] is None:
            continue
        m = markets[fz["market"]]
        sl, times, _ = S.setup(m, period)
        o, _ = test_block(m, sl, times, fz, VAR_REPS, rng, full=False, ret_key="cc")
        var.setdefault("trade_at_signal_close", {})[name] = o
        if m["kind"] == "crypto":
            cr = 0.05 / (365.25 if m["tf"] == "1d" else 6 * 365.25)
            o, _ = test_block(m, sl, times, fz, VAR_REPS, rng, full=False, cash_rate=cr)
            var.setdefault("crypto_cash_5pct", {})[name] = o
    for mk, tname in (("crypto4h", "T4"), ("stocks", "T5")):
        H = frozen["tests"][tname]["H"] or 5
        m = markets[mk]
        sl, times, _ = S.setup(m, period)
        for rule, pats in (("buy", K.BULL), ("sell", K.BEAR)):
            o, _ = test_block(m, sl, times, {"rule": rule, "patterns": pats, "H": H}, VAR_REPS, rng, full=False)
            var.setdefault("buy_sell_other_markets", {})[f"{mk}_{rule}_H{H}"] = o
    res["context"] = context({"crypto1d": markets["crypto1d"], "stocks": markets["stocks"]}, period)
    res["universe_by_year"] = {y: [c["cmc"] for c in cs] for y, cs in D.universe()["years"].items()}
    res["seconds"] = time.time() - t0
    out = os.path.join(C.HERE, "results.json") if period == "score" else C.raw("dryrun", "results_fit.json")
    json.dump(S.jsonable(res), open(out, "w"), indent=1)
    print("wrote", "results.json" if period == "score" else "the dry run", f"{time.time() - t0:.0f}s")


if __name__ == "__main__":
    main("fit" if "--dry-fit" in sys.argv else "score")
