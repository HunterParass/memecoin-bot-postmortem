"""Score the 5 frozen variants once on Dec 2, 2024 - Nov 29, 2026 (104 weeks), plus the reported-only extras.
Writes results.json and TABLES.md.

Usage: nice -n 10 .venv/bin/python -I research/quant/round8/lendrotate/score.py
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    GROUPS,
    HERE,
    LABEL,
    RAW,
    SCORE_END,
    SCORE_START,
    SEED,
    bench_jito,
    bench_tbill,
    block_bootstrap_p,
    load_jito,
    load_market,
    load_pool,
    load_prices,
    load_tbills,
    mondays,
    save_json,
    simulate,
    stay_start,
    yearly,
)

CAP_USD, CAP_SOL = 2000.0, 10.0
LEVEL = 0.05 / 5
N_RANDOM = 1000


def summ(run, cap: float) -> dict:
    yrs = run.days / 365
    held = pd.Series(run.held).value_counts()
    return {"yield_pct_yr": round(yearly(run, cap), 3), "end_value": round(run.value_end, 4),
            "gain": round(run.value_end - cap, 4), "switches": len(run.switches),
            "switches_per_yr": round(len(run.switches) / yrs, 1), "costs_total": round(run.costs, 4),
            "costs_per_yr": round(run.costs / yrs, 4),
            "weeks_in": {LABEL.get(k, k): int(v) for k, v in held.items()}}


def spike_stats(run) -> dict:
    sw = [s for s in run.switches if np.isfinite(s["next_to"]) and np.isfinite(s["next_from"])]
    if not sw:
        return {"switches": 0}
    drop = np.array([s["trail_to"] - s["next_to"] for s in sw])
    gap = np.array([s["trail_to"] - s["trail_from"] for s in sw])
    wrong = np.array([s["next_from"] > s["next_to"] for s in sw])
    gain = np.array([(s["next_to"] - s["next_from"]) / 100 * 7 / 365 * s["value"] - s["cost"] for s in sw])
    fin = np.isfinite(gap)   # a switch forced because the held lender had no recent data has no gap
    return {"switches": len(sw), "forced_no_data": int((~fin).sum()),
            "mean_gap_at_decision_pts": round(float(gap[fin].mean()), 3),
            "mean_drop_next_week_pts": round(float(drop.mean()), 3),
            "median_drop_next_week_pts": round(float(np.median(drop)), 3),
            "share_spike_faded_half": round(float(np.mean(drop[fin] > gap[fin] / 2)), 3),
            "share_wrong_next_week": round(float(wrong.mean()), 3),
            "mean_next_week_gain_after_cost": round(float(gain.mean()), 4),
            "total_next_week_gain_after_cost": round(float(gain.sum()), 4)}


def calendar_years(run, cap: float) -> dict:
    v = run.daily_value
    out, prev = {}, cap
    for y in sorted(set(v.index.year)):
        s = v[v.index.year == y]
        end = s.iloc[-1] if y < v.index.year.max() else run.value_end
        days = (s.index[-1] - s.index[0]).days + 1
        out[str(y)] = {"return_pct": round(100 * (end / prev - 1), 3), "days": days,
                       "pct_yr": round(100 * ((end / prev) ** (365 / days) - 1), 3)}
        prev = end
    return out


def verdict(run, benches: dict, cap: float) -> dict:
    out = {"yield_pct_yr": round(yearly(run, cap), 3)}
    ok = True
    for name, b in benches.items():
        p = block_bootstrap_p(run.weekly_log - b.weekly_log)
        above = yearly(run, cap) > yearly(b, cap)
        out[name] = {"bench_yield_pct_yr": round(yearly(b, cap), 3), "above": bool(above), "p": round(p, 4),
                     "mean_weekly_diff_bp": round(1e4 * float(np.mean(run.weekly_log - b.weekly_log)), 3)}
        ok = ok and above and p < LEVEL
    out["passes"] = bool(ok)
    return out


def random_pct(m, weeks, cap, run, n: int = N_RANDOM) -> dict:
    rng = np.random.default_rng(SEED)
    ends = np.array([simulate(m, weeks, cap, "random", rng=rng).value_end for _ in range(n)])
    return {"percentile": round(float(np.mean(ends < run.value_end)) * 100, 1),
            "random_median_yield_pct_yr": round(100 * ((np.median(ends) / cap) ** (365 / (7 * len(weeks))) - 1), 3)}


def gas_by_year(eth) -> dict:
    gw = eth.gas_week
    out = {}
    for y in range(2023, 2027):
        mons = [d for d in gw.index if d.year == y and d <= SCORE_END]
        usd = np.array([eth.cost("switch", d) for d in mons])
        gwei = gw.reindex(mons).to_numpy()
        out[str(y)] = {"weeks": len(mons), "mean_gwei": round(float(np.mean(gwei)), 2),
                       "switch_usd_mean": round(float(usd.mean()), 2),
                       "switch_usd_median": round(float(np.median(usd)), 2),
                       "switch_usd_max": round(float(usd.max()), 2),
                       "switch_pct_of_2000_mean": round(float(usd.mean()) / 2000 * 100, 3)}
    return out


def cross_checks(usdc_sol, sol_sol, eth, jr) -> dict:
    out = {}
    w = pd.date_range(SCORE_START, SCORE_END)
    for sym, m, p in (("USDC", usdc_sol, "sol_usdc_kamino"), ("SOL", sol_sol, "sol_sol_kamino")):
        rows = {}
        for f in sorted(glob.glob(str(RAW / "kamino" / f"{sym}_*.json"))):
            for h in json.loads(Path(f).read_text())["history"]:
                mt = h["metrics"]
                rows[pd.Timestamp(h["timestamp"][:10])] = (float(mt["supplyInterestAPY"]), float(mt["exchangeRate"]))
        k = pd.DataFrame(rows, index=["apy", "xr"]).T.sort_index()
        k = k[~k.index.duplicated(keep="last")].reindex(w)
        xr = k["xr"].dropna()
        g = xr.iloc[0] / xr.iloc[-1] if xr.iloc[-1] < xr.iloc[0] else xr.iloc[-1] / xr.iloc[0]
        days = (xr.index[-1] - xr.index[0]).days
        llama = m.pools[p]["base_raw"].reindex(w)
        out[f"kamino_{sym}"] = {
            "llama_mean_apyBase": round(float(llama.mean()), 3),
            "kamino_api_mean_supplyAPY_pct": round(100 * float(k["apy"].mean()), 3),
            "kamino_realized_from_exchangeRate_pct_yr": round(100 * (g ** (365 / days) - 1), 3),
            "llama_compounded_pct_yr": round(100 * (float(np.prod((1 + llama.dropna() / 100) ** (1 / 365)))
                                                    ** (365 / llama.notna().sum()) - 1), 3),
            "daily_corr": round(float(np.corrcoef(llama.dropna(), 100 * k["apy"].reindex(llama.dropna().index)
                                                  .ffill().bfill())[0, 1]), 3),
            "median_abs_diff_pts": round(float((llama - 100 * k["apy"]).abs().median()), 3)}
    df = eth.pools["eth_usdc_morpho_steak2"]
    pp = df["pps"].dropna()
    if len(pp) > 30:
        days = (pp.index[-1] - pp.index[0]).days
        base = df["base_raw"].reindex(pd.date_range(pp.index[0], pp.index[-1]))
        drops = pp.pct_change()
        out["morpho_steak2_pps"] = {"from": str(pp.index[0].date()), "to": str(pp.index[-1].date()),
                                    "realized_pct_yr": round(100 * ((pp.iloc[-1] / pp.iloc[0]) ** (365 / days) - 1), 3),
                                    "mean_apyBase": round(float(base.mean()), 3),
                                    "days_with_drop_over_0.5pct": int((drops < -0.005).sum())}
    jp = load_pool("jitosol")   # DefiLlama's JitoSOL pool, for the cross-check
    a, b = jp["base_raw"].first_valid_index(), pd.Timestamp("2026-11-29")
    jj = jr.interpolate(limit=3)
    days = (b - a).days
    out["jitosol"] = {"from": str(a.date()), "llama_mean_apyBase": round(float(jp["base_raw"].loc[a:b].mean()), 3),
                      "pool_api_realized_pct_yr": round(100 * ((jj.loc[b] / jj.loc[a]) ** (365 / days) - 1), 3)}
    return out


def table(rows: list[list], head: list[str]) -> str:
    s = "| " + " | ".join(head) + " |\n|" + "---|" * len(head) + "\n"
    for r in rows:
        s += "| " + " | ".join(str(x) for x in r) + " |\n"
    return s


def main() -> None:
    frozen = json.loads((HERE / "frozen.json").read_text())
    tb, jr = load_tbills(), load_jito()
    weeks = mondays(SCORE_START, SCORE_END)
    assert len(weeks) == 104
    mk = {g: load_market(g) for g in GROUPS}
    mk_rw = {g: load_market(g, rewards=True) for g in GROUPS}
    X = frozen["V3_X_points"]
    split = frozen["V5_split"]
    spec = {  # name: (group, mode, x, capital)
        "V1": ("usdc_sol", "rotate", 0.0, CAP_USD), "V2": ("usdc_eth", "rotate", 0.0, CAP_USD),
        "V3": ("usdc_eth", "rotate", X, CAP_USD), "V4": ("sol_sol", "rotate", 0.0, CAP_SOL),
        "V5": ("usdc_eth", "split", 0.0, CAP_USD)}
    res: dict = {"frozen": frozen, "variants": {}, "benchmarks": {}}
    benches = {}
    for g in GROUPS:
        cap = CAP_SOL if g == "sol_sol" else CAP_USD
        benches[g] = {"stay": simulate(mk[g], weeks, cap, "stay")}
        if g == "sol_sol":
            benches[g]["jitosol"] = bench_jito(jr, weeks, cap)
        else:
            benches[g]["tbills"] = bench_tbill(tb, weeks, cap)
        res["benchmarks"][g] = {k: summ(v, cap) for k, v in benches[g].items()}
    runs = {}
    for v, (g, mode, x, cap) in spec.items():
        run = simulate(mk[g], weeks, cap, mode, x=x, split=split if mode == "split" else None)
        runs[v] = run
        r = {"group": g, "rule": mode, "X": x, **summ(run, cap), "verdict": verdict(run, benches[g], cap)}
        if mode == "rotate":
            r["random_null"] = random_pct(mk[g], weeks, cap, run)
            r["spikes"] = spike_stats(run)
        # reported-only: rewards at a 50% haircut
        rw = simulate(mk_rw[g], weeks, cap, mode, x=x, split=split if mode == "split" else None)
        rs = simulate(mk_rw[g], weeks, cap, "stay")
        r["rewards_sensitivity"] = {"yield_pct_yr": round(yearly(rw, cap), 3),
                                    "stay_yield_pct_yr": round(yearly(rs, cap), 3), "switches": len(rw.switches)}
        if g == "usdc_eth":
            r["other_sizes"] = {}
            for c in (700.0, 10000.0):
                a = simulate(mk[g], weeks, c, mode, x=x, split=split if mode == "split" else None)
                s = simulate(mk[g], weeks, c, "stay")
                r["other_sizes"][str(int(c))] = {"yield_pct_yr": round(yearly(a, c), 3),
                                                 "stay_yield_pct_yr": round(yearly(s, c), 3),
                                                 "tbills_pct_yr": round(yearly(bench_tbill(tb, weeks, c), c), 3)}
        res["variants"][v] = r
    # calendar years from one continuous run per group (years before Dec 2024 are in-sample)
    cal = {}
    for v, (g, mode, x, cap) in spec.items():
        st = stay_start(mk[g], SCORE_END)
        w = mondays(st, SCORE_END)
        sp = split if mode == "split" else None
        if mode == "split":
            continue
        cal[v] = calendar_years(simulate(mk[g], w, cap, mode, x=x, split=sp), cap)
        if f"stay_{g}" not in cal:
            cal[f"stay_{g}"] = calendar_years(simulate(mk[g], w, cap, "stay"), cap)
            b = bench_jito(jr, w, cap) if g == "sol_sol" else bench_tbill(tb, w, cap)
            cal[f"{'jitosol' if g == 'sol_sol' else 'tbills'}_{g}"] = calendar_years(b, cap)
    res["calendar_years"] = cal
    res["gas_by_year"] = gas_by_year(mk["usdc_eth"])
    res["cross_checks"] = cross_checks(mk["usdc_sol"], mk["sol_sol"], mk["usdc_eth"], jr)
    # prices for the comparison table
    px = {n: load_prices(n) for n in ("SOL", "BTC", "ETH")}
    a, b = SCORE_START - pd.Timedelta(days=1), SCORE_END
    res["prices"] = {n: {"start": round(float(s.loc[a]), 2), "end": round(float(s.loc[b]), 2),
                         "change_pct": round(100 * (float(s.loc[b] / s.loc[a]) - 1), 1),
                         "pct_yr": round(100 * ((float(s.loc[b] / s.loc[a])) ** (365 / 728) - 1), 1)}
                     for n, s in px.items()}
    save_json("results.json", res)
    write_tables(res)
    for v, r in res["variants"].items():
        print(v, r["group"], r["yield_pct_yr"], r["switches_per_yr"], r["verdict"], r.get("random_null"))


def write_tables(res: dict) -> None:
    L = ["# Tables (generated by score.py; scored period Dec 2, 2024 - Nov 29, 2026, 104 weeks)\n"]
    rows = []
    unit = {"usdc_sol": "$", "usdc_eth": "$", "sol_sol": "SOL"}
    for v, r in res["variants"].items():
        vd = r["verdict"]
        bn = [k for k in vd if isinstance(vd[k], dict)]
        rows.append([v, r["group"], f"{r['yield_pct_yr']:.2f}%", f"{r['end_value']:.2f} {unit[r['group']]}",
                     r["switches_per_yr"], f"{r['costs_per_yr']:.3f} {unit[r['group']]}"]
                    + [f"{vd[k]['bench_yield_pct_yr']:.2f}% (P={vd[k]['p']:.3f})" for k in bn]
                    + [("PASS" if vd["passes"] else "no")])
    L.append("## The five frozen variants\n")
    L.append(table(rows, ["#", "group", "net yield a year", "end value", "switches a year", "costs a year",
                          "stay-put (P)", "T-bills or JitoSOL (P)", "bar (P < 0.01 both, above both)"]))
    L.append("\n## Benchmarks\n")
    rows = [[g, k, f"{v['yield_pct_yr']:.2f}%", v["end_value"], v["costs_total"]]
            for g, d in res["benchmarks"].items() for k, v in d.items()]
    L.append(table(rows, ["group", "benchmark", "net yield a year", "end value", "costs"]))
    L.append("\n## Weeks in each lender (scored)\n")
    rows = [[v, ", ".join(f"{k} {n}" for k, n in r["weeks_in"].items())] for v, r in res["variants"].items()]
    L.append(table(rows, ["#", "weeks"]))
    L.append("\n## Chasing spikes (each switch: the chosen lender's trailing rate vs its next week)\n")
    rows = []
    for v, r in res["variants"].items():
        s = r.get("spikes")
        if s and s.get("switches"):
            rows.append([v, s["switches"], s["mean_gap_at_decision_pts"], s["mean_drop_next_week_pts"],
                         f"{100 * s['share_spike_faded_half']:.0f}%", f"{100 * s['share_wrong_next_week']:.0f}%",
                         s["total_next_week_gain_after_cost"]])
    L.append(table(rows, ["#", "switches", "gap at decision (pts)", "drop next week (pts)",
                          "gap more than half gone", "old lender paid more next week", "net gain of all switches"]))
    L.append("\n## Random weekly picks (1,000 runs)\n")
    rows = [[v, r["random_null"]["percentile"], r["random_null"]["random_median_yield_pct_yr"]]
            for v, r in res["variants"].items() if "random_null" in r]
    L.append(table(rows, ["#", "variant's percentile", "median random yield % a year"]))
    L.append("\n## Rewards sensitivity (apyBase + 0.5 x apyReward; no verdict)\n")
    rows = [[v, r["rewards_sensitivity"]["yield_pct_yr"], r["rewards_sensitivity"]["stay_yield_pct_yr"],
             r["rewards_sensitivity"]["switches"]] for v, r in res["variants"].items()]
    L.append(table(rows, ["#", "yield % a year", "stay-put % a year", "switches"]))
    L.append("\n## Ethereum at other sizes (gas is a fixed dollar cost; no verdict)\n")
    rows = [[v, c, d["yield_pct_yr"], d["stay_yield_pct_yr"], d["tbills_pct_yr"]]
            for v, r in res["variants"].items() for c, d in r.get("other_sizes", {}).items()]
    L.append(table(rows, ["#", "money $", "yield %", "stay in Aave %", "T-bills %"]))
    L.append("\n## Calendar years (one continuous run; years before Dec 2024 are in-sample)\n")
    yrs = sorted({y for d in res["calendar_years"].values() for y in d})
    rows = [[k] + [f"{d[y]['return_pct']:.2f}% ({d[y]['days']}d)" if y in d else "-" for y in yrs]
            for k, d in res["calendar_years"].items()]
    L.append(table(rows, ["run"] + yrs))
    L.append("\n## Ethereum gas: one switch (450,000 gas), by year\n")
    rows = [[y, d["mean_gwei"], d["switch_usd_mean"], d["switch_usd_median"], d["switch_usd_max"],
             f"{d['switch_pct_of_2000_mean']:.2f}%"] for y, d in res["gas_by_year"].items()]
    L.append(table(rows, ["year", "mean gwei (base+tip)", "mean $", "median $", "worst week $", "mean % of $2,000"]))
    L.append("\n## Cross-checks\n")
    L.append("```\n" + json.dumps(res["cross_checks"], indent=1) + "\n```\n")
    L.append("\n## Prices (Dec 1, 2024 -> Nov 29, 2026)\n")
    rows = [[n, d["start"], d["end"], f"{d['change_pct']}%", f"{d['pct_yr']}%"] for n, d in res["prices"].items()]
    L.append(table(rows, ["coin", "start $", "end $", "change", "a year"]))
    (HERE / "TABLES.md").write_text("\n".join(L))


if __name__ == "__main__":
    main()
