"""Power of the MOMLS bar, from the weekly rule's spread on data before Aug 1, 2024 only (the lead's scored months,
Aug 2024 - Nov 2026, stay out). Writes power.json.

The registered rule is run once on Jun 1, 2020 - Jul 29, 2024 (217 weeks; read.py's own code and data path) with
10,000 random same-turnover paths. Test windows of 1-5 years are drawn as circular 4-week blocks of those weeks,
jointly for the rule, the T-bills and 2,000 of the random paths (so a window's market moves hit all of them), with
the rule's weekly returns shifted to a chosen edge; each window is read with the registered bar (fewer bootstrap
draws), the yearly futility stop and the early-claim rule. Edges (the rule's yearly Sharpe ratio of weekly net log
returns over T-bills): the lead's own (round9/mlquant's 30-day momentum long/short at normal costs on its scored
months: +42.3% a year with a Sharpe of 0.54 when cash earns 0, T-bills +4.1%: an excess Sharpe of about 0.48), half
of it, the pre-2024 weekly rule's own, and zero (the false-pass rate).

  python -I power.py --raw <the folder validate.py downloaded into>
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import read as R  # noqa: E402

HIST = (dt.date(2020, 6, 1), dt.date(2024, 7, 29))
LEAD = {"cagr": 0.423, "sharpe_daily_cash0": 0.54, "tbill": 0.041}  # round9/mlquant TABLES.md, scored, T2 momentum


def lead_excess_sharpe():
    """The lead's yearly Sharpe of log returns over T-bills, from its CAGR and Sharpe (cash earning 0)."""
    mu = np.log1p(LEAD["cagr"])
    sd = mu / LEAD["sharpe_daily_cash0"]
    return float((mu - np.log1p(LEAD["tbill"])) / sd)


def one_window(x, tb, rnd, rng, n_boot):
    """The bar on one simulated window: (final pass, early pass at a yearly read, futility stop at a yearly read)."""
    n = len(x)
    early = stop = False
    for y in range(1, n // 52):              # yearly interim reads before the final one
        k = 52 * y
        if x[:k].sum() <= tb[:k].sum():
            stop = True
            break
        m, p, _ = R.block_boot(x[:k] - tb[:k], b=n_boot, seed=int(rng.integers(1 << 30)))
        s = rnd[:, :k].sum(1)
        pr = (1 + np.sum(s >= x[:k].sum())) / (len(s) + 1)
        if m > 0 and p < R.ALPHA_EARLY and pr < R.ALPHA_EARLY:
            early = True
            break
    m, p, _ = R.block_boot(x - tb, b=n_boot, seed=int(rng.integers(1 << 30)))
    s = rnd.sum(1)
    pr = (1 + np.sum(s >= x.sum())) / (len(s) + 1)
    final = bool(m > 0 and p < R.ALPHA and x.sum() > np.median(s) and pr < R.ALPHA)
    return final, early, stop


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--sims", type=int, default=400)
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args()
    n_weeks = (HIST[1] - HIST[0]).days // 7
    b = R.build(Path(a.raw), HIST[0], n_weeks)
    res = R.evaluate(b, keep_paths=True)
    g = np.array(res["_weekly"]["rule"])
    tbw = np.array(res["_weekly"]["tbill"])
    rw = res["_random_weekly"]
    rng = np.random.default_rng(20261208)
    rnd_all = rw[rng.choice(rw.shape[0], 2000, replace=False)]
    ex = g - tbw
    sd_w = float(ex.std(ddof=1))
    hist_sh = float(ex.mean() / sd_w * np.sqrt(52))
    lead = lead_excess_sharpe()
    edges = {"lead": lead, "half_lead": lead / 2, "pre2024_weekly_rule": hist_sh, "zero": 0.0}
    out = {"history": [str(HIST[0]), str(HIST[1])], "weeks": len(g),
           "pre2024_weekly_rule": {k: res[k] for k in ("mean_weekly_minus_tbill", "P_vs_tbill", "uncentred_vs_tbill",
                                                       "P_vs_random", "random_share_at_least_as_good")},
           "pre2024_excess_mean_per_year": float(ex.mean() * 52), "pre2024_excess_sd_per_year": sd_w * np.sqrt(52),
           "pre2024_excess_sharpe": hist_sh, "lead_excess_sharpe": lead, "sims": a.sims, "boot": a.boot,
           "random_paths_used": rnd_all.shape[0], "power": {}}
    for name, sh in edges.items():
        shift = sh * sd_w / np.sqrt(52) - ex.mean()    # moves the rule's mean excess to the chosen Sharpe
        for years in (1, 2, 3, 4, 5):
            L = 52 * years
            fin = full = early = stop = 0
            for _ in range(a.sims):
                st = rng.integers(0, len(g), size=-(-L // R.BLOCK))
                idx = ((st[:, None] + np.arange(R.BLOCK)) % len(g)).ravel()[:L]
                f, e, s = one_window(g[idx] + shift, tbw[idx], rnd_all[:, idx], rng, a.boot)
                fin += f
                early += e
                stop += s
                full += e or (f and not s)
            key = f"{name} (Sharpe {sh:+.2f}), {years} y"
            out["power"][key] = {"final_bar_alone": fin / a.sims, "with_stops_and_early_claims": full / a.sims,
                                 "early_pass": early / a.sims, "futility_stop": stop / a.sims}
            print(key, out["power"][key], flush=True)
    z = NormalDist().inv_cdf(0.95) + NormalDist().inv_cdf(0.80)
    out["years_for_80pct_iid_at_lead"] = float((z / lead) ** 2) if lead > 0 else None
    p3 = out["power"][f"lead (Sharpe {lead:+.2f}), 3 y"]["with_stops_and_early_claims"]
    p = {y: out["power"][f"lead (Sharpe {lead:+.2f}), {y} y"]["with_stops_and_early_claims"] for y in (1, 2, 3)}
    good = [y for y in (1, 2, 3) if p[y] >= 0.8]
    out["final_read_years"] = good[0] if good else (3 if p3 >= 0.5 else 2)
    out["decision"] = ("shortest length up to 3 years with 80% power at the lead's edge" if good else
                       "power at the lead's edge is under 50% even at 3 years: registered at 2 years (the brief)"
                       if p3 < 0.5 else "no length up to 3 years reaches 80%: registered at 3 years")
    (HERE / "power.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "power"}, indent=1))


if __name__ == "__main__":
    main()
