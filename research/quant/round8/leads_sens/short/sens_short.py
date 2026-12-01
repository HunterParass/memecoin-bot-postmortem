"""POST-HOC sensitivities of round8/shortnew's test 1 (short a new listing's perp at the day-2 close, 1x, 7 days).
None of this changes shortnew's frozen verdict; it informs the owner's paper-test decision. Writes short_sens.json.

  1. ACT and PNUT (Nov 11, 2024 listings, left out by shortnew as pump.fun-born) priced with shortnew's own engine
     and entry logic, added to the 168 scored trades.
  2. P across seeds, 2-month blocks, entry one day later, a 10% maintenance margin, double costs; with and without
     ACT and PNUT; and the paper-test size for 80% power.

Reuses shortnew's code unchanged (copies here: common.py, engine.py, prepare.py, study.py). Reads shortnew's
listings_entry.csv and trades_score.csv (read-only) and the downloads of sens_fetch.py (R8SN_SCRATCH).

Usage: R8SN_SCRATCH=<scratch>/short python -I -B sens_short.py
"""
import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))
import engine  # noqa: E402
from common import FUNDING_LAST_DAY, SCRATCH  # noqa: E402
from engine import Perp  # noqa: E402
from prepare import load_perp, read_zip_csv  # noqa: E402
from study import SEED, month_boot_p, tbill_daily, trade_table  # noqa: E402

HERE = Path(__file__).resolve().parent
SHORTNEW = HERE.parents[1] / "shortnew"
NEW = [("ACTUSDT", "ACT", "2024-11-11"), ("PNUTUSDT", "PNUT", "2024-11-11")]  # shortnew's listings.csv rows
OTHER_SEEDS = list(range(1, 11))
MANY_SEEDS = list(range(1, 201))  # 200 x 10,000 draws: the bootstrap P without its Monte Carlo noise


# ---------------------------------------------------------------- inputs
def scored_rows():
    """shortnew's 168 scored, tradable listings with their perps, as study.load_all builds them (no null coins)."""
    out = []
    for r in csv.DictReader(open(SHORTNEW / "listings_entry.csv", encoding="utf-8")):
        if not (r["status"].startswith("ok") and r["period"] == "score"):
            continue
        k, fu = load_perp(SCRATCH / "um_listing", r["perp"])
        first = date.fromisoformat(r["perp_first_day"])
        r = dict(r, P=Perp(k[k.index >= first], fu, first), e=date.fromisoformat(r["entry_day"]),
                 D=date.fromisoformat(r["day"]), null_coins=[])
        out.append(r)
    return out


def new_rows():
    """ACT and PNUT through shortnew's entry logic (prepare.cmd_listings): the perp's first day = the start of its
    last run of daily candles (gaps over 7 days split runs) by D+30; entry at the close of max(D+1, P+1); the perp
    close at entry within 10% of the spot close (multiplier 1)."""
    out, info = [], {}
    for sym, base, day in NEW:
        d = date.fromisoformat(day)
        k, fu = load_perp(SCRATCH / "um_actpnut", sym)
        days = list(k.index)
        start = days[0]
        for a, b in zip(days[:-1], days[1:]):
            if (b - a).days > 7 and b <= d + timedelta(days=30):
                start = b
        when = "before" if start < d else "same day" if start == d else (
            "within 30 days" if start <= d + timedelta(days=30) else "later")
        e = max(d + timedelta(days=1), start + timedelta(days=1))
        sp = read_zip_csv(SCRATCH / "spot_actpnut" / f"{sym}-1d-{day[:7]}.zip",
                          ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume"])
        sp["open_time"] = sp["open_time"].astype("int64")
        sp.loc[sp["open_time"] > 1e14, "open_time"] //= 1000
        spot = {date(1970, 1, 1) + timedelta(milliseconds=int(t)): float(c)
                for t, c in zip(sp["open_time"], sp["close"])}
        ratio = float(k.loc[e, "close"]) / spot[e]
        status = "ok" if abs(ratio - 1) <= 0.10 else f"price check failed ({ratio:.3f})"
        info[sym] = {"listing_day": day, "perp_first_day": str(start), "when": when, "entry_day": str(e),
                     "perp_over_spot_at_entry": round(ratio, 4), "status": status,
                     "spot_first_day": str(min(spot)), "perp_candles": [str(days[0]), str(days[-1])]}
        if status == "ok":
            out.append({"symbol": sym, "base": base, "day": day, "period": "score", "perp": sym, "mult": "1",
                        "perp_first_day": str(start), "when": when, "entry_day": str(e), "status": status,
                        "P": Perp(k[k.index >= start], fu, start), "e": e, "D": d, "null_coins": []})
    return out, info


# ---------------------------------------------------------------- statistics
def two_month(months):
    """2-month blocks as in round8/review_leads/check_shortnew.py: consecutive listing months (with trades) paired."""
    labs = sorted(set(months))
    two = {m: labs[(i // 2) * 2] for i, m in enumerate(labs)}
    return [two[m] for m in months]


def pstats(x, months):
    """The study's P (seed 20261130) plus other seeds, 2-month blocks and the 200-seed average."""
    many = [month_boot_p(x, months, seed=s) for s in MANY_SEEDS]
    return {"P_study_seed": month_boot_p(x, months),
            "P_seeds_1_10": [round(month_boot_p(x, months, seed=s), 4) for s in OTHER_SEEDS],
            "P_200_seed_mean": float(np.mean(many)),
            "share_of_200_seeds_at_or_above_0.01": float(np.mean(np.array(many) >= 0.01)),
            "P_2month_blocks_study_seed": month_boot_p(x, two_month(months)),
            "P_2month_blocks_200_seed_mean": float(np.mean([month_boot_p(x, two_month(months), seed=s)
                                                            for s in MANY_SEEDS]))}


def summary(recs):
    r = np.array([t["ret"] for t in recs])
    tb = np.array([t["tbill"] for t in recs])
    months = [t["month"] for t in recs]
    return {"trades": len(r), "mean": float(r.mean()), "median": float(np.median(r)),
            "mean_minus_tbill": float((r - tb).mean()), "sd": float(r.std(ddof=1)),
            "wiped_out": int(sum(t["liquidated"] for t in recs)), "win_rate": float((r > 0).mean()),
            **pstats(r - tb, months)}


# ---------------------------------------------------------------- power
def power(x, months, n_trades, sims=2000, draws=2000, alpha=0.05, seed=7):
    """Share of simulated paper tests of about n_trades shorts that reach P < alpha with the study's month-block
    bootstrap. Each simulated test draws whole listing months (with their trades) from the observed months until it
    has n_trades, so the edge, the spread and the clumping within months are the observed ones."""
    x = np.asarray(x, float)
    labs = sorted(set(months))
    g = np.array([labs.index(m) for m in months])
    S = np.bincount(g, weights=x, minlength=len(labs))
    N = np.bincount(g, minlength=len(labs)).astype(float)
    rng = np.random.default_rng(seed)
    wins = 0
    per = N.mean()
    for _ in range(sims):
        k = int(np.ceil(n_trades / per * 1.5)) + 5
        pick = rng.integers(0, len(labs), size=k)
        c = np.cumsum(N[pick])
        m = int(np.searchsorted(c, n_trades)) + 1
        s, n = S[pick[:m]], N[pick[:m]]
        obs = s.sum() / n.sum()
        dr = rng.integers(0, m, size=(draws, m))
        bm = s[dr].sum(1) / n[dr].sum(1)
        p = np.mean(bm - obs >= obs)
        wins += p < alpha
    return wins / sims


def analytic_n(x, months, alpha=0.05, beta=0.20):
    """Normal approximation with the month-clumping design effect: n = ((z_a + z_b) sd / mean)^2 x deff."""
    from statistics import NormalDist
    x = np.asarray(x, float)
    z = NormalDist().inv_cdf(1 - alpha) + NormalDist().inv_cdf(1 - beta)
    labs = sorted(set(months))
    g = np.array([labs.index(m) for m in months])
    S = np.bincount(g, weights=x - x.mean())
    var_cluster = float(np.sum(S ** 2)) / len(x)  # variance of the mean x n, with whole months as units
    deff = var_cluster / x.var(ddof=1)
    return {"sd": float(x.std(ddof=1)), "design_effect": deff,
            "n_iid": float((z * x.std(ddof=1) / x.mean()) ** 2), "n_with_clumping": float((z / x.mean()) ** 2 *
                                                                                          var_cluster)}


# ---------------------------------------------------------------- main
def main():
    tb = tbill_daily()
    rows = scored_rows()
    extra, info = new_rows()
    out = {"note": "POST-HOC sensitivities of round8/shortnew test 1; not part of its bar (see RESULTS.md)",
           "act_pnut": info}

    # reproduce shortnew's 168 trades from the fresh downloads
    base, _ = trade_table(rows, {}, tb, "score", 7, with_null=False)
    ref = {(r["symbol"], r["day"]): r for r in csv.DictReader(open(SHORTNEW / "trades_score.csv", encoding="utf-8"))
           if r["option"] == "h7_x1_nostop"}
    diffs = [abs(t["ret"] - float(ref[(t["symbol"], t["day"])]["ret"])) for t in base]
    out["reproduction"] = {"trades": len(base), "in_shortnew": len(ref), "max_abs_diff_ret": max(diffs),
                           "n_diff_over_1e-5": int(sum(d > 1e-5 for d in diffs))}
    print("reproduction", out["reproduction"], flush=True)

    # the ACT and PNUT trades themselves
    new, _ = trade_table(extra, {}, tb, "score", 7, with_null=False)
    out["act_pnut_trades"] = [{k: (str(v) if k == "exit_day" else v) for k, v in t.items()
                               if k in ("symbol", "entry_day", "exit_day", "reason", "ret", "funding", "max_x",
                                        "liquidated", "tbill")} for t in new]
    print("ACT/PNUT", out["act_pnut_trades"], flush=True)

    # the variants (check 2), each without and with ACT and PNUT
    late = [dict(x, e=x["e"] + timedelta(days=1)) for x in rows]
    late = [x for x in late if x["e"] + timedelta(days=7) <= FUNDING_LAST_DAY]
    late_new = [dict(x, e=x["e"] + timedelta(days=1)) for x in extra]
    variants = {}

    def run(name, rr, nn, mmr=0.05, cost=1.0):
        engine.MMR = mmr
        a, _ = trade_table(rr, {}, tb, "score", 7, cost_mult=cost, with_null=False)
        b, _ = trade_table(nn, {}, tb, "score", 7, cost_mult=cost, with_null=False)
        engine.MMR = 0.05
        variants[name] = {"without_act_pnut": summary(a), "with_act_pnut": summary(a + b),
                          "act_pnut": [round(t["ret"], 4) for t in b]}
        v = variants[name]
        print(name, {k: (round(v[k]["mean"], 4), v[k]["wiped_out"], round(v[k]["P_study_seed"], 4))
                     for k in ("without_act_pnut", "with_act_pnut")}, flush=True)
        return a, b

    a0, b0 = run("base", rows, extra)
    run("entry_one_day_later", late, late_new)
    run("maintenance_margin_10pct", rows, extra, mmr=0.10)
    run("double_costs", rows, extra, cost=2.0)
    a4, b4 = run("later_entry_and_10pct_margin", late, late_new, mmr=0.10)
    out["variants"] = variants

    # P vs random old coins (shortnew's second bar line) with ACT and PNUT: their null shorts were not priced (only
    # these two coins were opened), so their null value is set three ways; the answer barely moves.
    r0 = np.array([t["ret"] for t in a0])
    nm0 = np.array([float(ref[(t["symbol"], t["day"])]["null_mean"]) for t in a0])
    mon0 = [t["month"] for t in a0]
    nov = [n for n, m in zip(nm0, mon0) if m == "2024-11"]
    vs_null = {"base_168": {"mean_minus_null": float((r0 - nm0).mean()), "P": month_boot_p(r0 - nm0, mon0)}}
    for lab, v in (("null_0", 0.0), ("null_overall_mean", float(nm0.mean())),
                   ("null_nov2024_mean", float(np.mean(nov)))):
        r1 = np.append(r0, [t["ret"] for t in b0])
        n1 = np.append(nm0, [v] * len(b0))
        m1 = mon0 + [t["month"] for t in b0]
        vs_null[lab] = {"null_value": v, "mean_minus_null": float((r1 - n1).mean()), "P": month_boot_p(r1 - n1, m1)}
    out["vs_random_old_coins"] = vs_null
    print("vs null", vs_null, flush=True)

    # paper-test size: 80% power at P < 0.05 (shortnew's sketched paper bar), observed edge and spread
    pw = {}
    for lab, recs in (("base_168", a0), ("with_act_pnut_170", a0 + b0),
                      ("later_entry_10pct_margin_with_act_pnut", a4 + b4)):
        x = np.array([t["ret"] - t["tbill"] for t in recs])
        m = [t["month"] for t in recs]
        grid = {n: power(x, m, n) for n in (60, 100, 140, 180, 220, 260, 300, 400, 600)}
        pw[lab] = {"edge_per_trade": float(x.mean()), "power_by_trades": grid, **analytic_n(x, m)}
        print("power", lab, pw[lab], flush=True)
    out["power_p05"] = pw
    out["trades_a_month_scored"] = len(a0) / 35
    (HERE / "short_sens.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
    _ = SEED
