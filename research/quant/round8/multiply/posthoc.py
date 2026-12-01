"""After the verdict (descriptive only; decides nothing): the spread over time, borrow spikes, other LSTs, markets
and leverages, the cost and debt-index sensitivities, the closest calls, and the stress cases (PLAN.md section 8).

  python -I research/quant/round8/multiply/posthoc.py --raw <scratch>/r8multiply --frozen frozen.json --out posthoc.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))      # -I drops the script's folder; add it back
import sim  # noqa: E402

START, END = "2024-12-01", "2026-11-30"
PERIODS = {"fit Jan-Nov 2024": ("2024-01-01", "2024-11-30"), "year 1 Dec 2024-Nov 2025": ("2024-12-01", "2025-11-30"),
           "year 2 Dec 2025-Nov 2026": ("2025-12-01", "2026-11-30")}


def ann(a: float, b: float, days: int) -> float:
    return (b / a) ** (365 / days) - 1


def spread_tables(d: pd.DataFrame) -> dict:
    V, idx = d["V_JitoSOL"], d["main_SOL_idx"].shift(1)
    out = {"monthly": [], "periods": {}}
    x = pd.DataFrame({"V": V, "I": idx, "util": d["main_SOL_util"], "apy": d["main_SOL_apy"],
                      "Vm": d["V_mSOL"], "Vj": d["V_jupSOL"]})["2023-12-01":"2026-11-30"]
    month_starts = pd.date_range("2023-12-01", "2026-11-01", freq="MS")
    for m in month_starts:
        e = min(m + pd.offsets.MonthBegin(1), pd.Timestamp("2026-11-30"))
        days = (e - m).days
        row = {"month": str(m.date())[:7], "staking_JitoSOL": ann(x["V"][m], x["V"][e], days),
               "borrow_SOL": ann(x["I"][m], x["I"][e], days), "util_mean": float(x["util"][m:e].mean()),
               "stated_apy_max_day": float(x["apy"][m:e].max())}
        row["spread"] = row["staking_JitoSOL"] - row["borrow_SOL"]
        for n, c in (("staking_mSOL", "Vm"), ("staking_jupSOL", "Vj")):
            row[n] = ann(x[c][m], x[c][e], days) if np.isfinite(x[c][m]) else None
        out["monthly"].append(row)
    mondays = x.index[x.index.weekday == 0]
    wk = pd.DataFrame({"stake": [ann(x["V"][a], x["V"][b], 7) for a, b in zip(mondays, mondays[1:])],
                       "borrow": [ann(x["I"][a], x["I"][b], 7) for a, b in zip(mondays, mondays[1:])]},
                      index=mondays[:-1])
    wk["spread"] = wk["stake"] - wk["borrow"]
    roll = (x["V"] / x["V"].shift(7)) ** (365 / 7) - (x["I"] / x["I"].shift(7)) ** (365 / 7)
    mo = pd.DataFrame(out["monthly"]).set_index("month")
    for lab, (a, b) in PERIODS.items():
        w = wk[a:b]
        days = (pd.Timestamp(b) - pd.Timestamp(a)).days
        mm = mo[(mo.index >= a[:7]) & (mo.index <= b[:7])]
        out["periods"][lab] = {
            "staking_JitoSOL": ann(x["V"][a], x["V"][b], days), "borrow_SOL": ann(x["I"][a], x["I"][b], days),
            "weeks": int(len(w)), "share_weeks_negative": float((w["spread"] < 0).mean()),
            "share_days_7day_spread_negative": float((roll[a:b] < 0).mean()),
            "months_negative": int((mm["spread"] < 0).sum()), "months": int(len(mm)),
            "worst_week": {"monday": str(w["spread"].idxmin().date()), "borrow": float(w.loc[w["spread"].idxmin(),
                                                                                              "borrow"]),
                           "spread": float(w["spread"].min())},
            "max_stated_apy_day": float(x["apy"][a:b].max()), "util_mean": float(x["util"][a:b].mean())}
        out["periods"][lab]["spread"] = (out["periods"][lab]["staking_JitoSOL"] - out["periods"][lab]["borrow_SOL"])
    top = wk.sort_values("borrow", ascending=False).head(6)
    out["top_borrow_weeks"] = [{"monday": str(i.date()), "borrow": float(r["borrow"]), "staking": float(r["stake"]),
                                "util_mean": float(x["util"][i:i + pd.Timedelta(days=6)].mean())}
                               for i, r in top.iterrows()]
    return out


def descriptive_runs(daily: Path, costs: sim.Costs) -> dict:
    out = {}

    def one(label, lst, sol_res, lst_res, L, start, end, lt=sim.LT, switch=False, c=costs):
        s = sim.load(daily, lst, sol_res, lst_res, start, end)
        r = sim.run(s, L, c, start_lst_cost=switch, lt=lt)
        plain = sim.START_SOL * s.J[-1] / s.J[0]
        own = sim.START_SOL * (1 - (c.lst_switch if switch else 0)) * s.V[-1] / s.V[0]
        out[label] = {"start": start, "end": end, "final": r.final, "plain_JitoSOL": plain, "plain_same_LST": own,
                      "extra_vs_JitoSOL": r.final - plain, "extra_vs_same_LST": r.final - own,
                      "max_ltv": r.max_ltv, "liquidations": len(r.liquidations)}

    for L in (2.0, 3.0, 5.0):
        one(f"main mSOL {L:g}x", "mSOL", "main_SOL", "main_mSOL", L, START, END, switch=True)
        one(f"main jupSOL {L:g}x", "jupSOL", "main_SOL", "main_jupSOL", L, START, END, switch=True)
        one(f"main JitoSOL {L:g}x", "JitoSOL", "main_SOL", "main_JitoSOL", L, START, END)
        one(f"Jito market JitoSOL {L:g}x", "JitoSOL", "jito_SOL", "jito_JitoSOL", L, START, END, lt=0.95)
        one(f"Marinade market mSOL {L:g}x (May 2025 on)", "mSOL", "mnde_SOL", "mnde_mSOL", L, "2025-05-01", END,
            lt=0.95, switch=True)
        one(f"main JitoSOL {L:g}x, Jan 2024 - Nov 2026", "JitoSOL", "main_SOL", "main_JitoSOL", L, "2024-01-01", END)
        for y, (a, b) in list(PERIODS.items())[1:]:
            one(f"main JitoSOL {L:g}x, {y}", "JitoSOL", "main_SOL", "main_JitoSOL", L, a, b)
    return out


def sensitivities(daily: Path, fz: dict) -> dict:
    out = {}
    base = sim.Costs(**fz["costs"])
    for lab, costs, col in [("swap legs +20 bps", base.plus(0.002), "idx"), ("stated borrow APY", base, "idxapy"),
                            ("no swap or network costs", sim.Costs(0, 0, 0, 0, 0), "idx")]:
        sJ = sim.load(daily, "JitoSOL", "main_SOL", "main_JitoSOL", START, END, index_col=col, lead=28)
        sU = sim.load(daily, "jupSOL", "main_SOL", "main_jupSOL", START, END, index_col=col, lead=28)
        plain = sim.START_SOL * sJ.J[-1] / sJ.J[28]
        sched = sim.rule_schedule(sJ, 28, fz["variant3_W_days"], fz["variant3_X_per_year"])
        res = {"1 JitoSOL 2x": sim.run(sJ, 2.0, costs, lead=28), "2 JitoSOL 3x": sim.run(sJ, 3.0, costs, lead=28),
               "3 switch rule 3x": sim.run(sJ, 3.0, costs, lead=28, schedule=sched),
               "4 jupSOL 3x": sim.run(sU, 3.0, costs, lead=28, start_lst_cost=True),
               "5 JitoSOL 5x": sim.run(sJ, 5.0, costs, lead=28)}
        out[lab] = {k: r.final - plain for k, r in res.items()}
    return out


def stress(raw: Path, d: pd.DataFrame) -> dict:
    out = {"market_price_oracle_depeg_that_liquidates": {}, "sustained_borrow_spike": {}}
    for L in (2.0, 3.0, 5.0):
        ltv0 = (L - 1) / L
        out["market_price_oracle_depeg_that_liquidates"][f"{L:g}x"] = 1 - ltv0 / sim.LT
    stake = 0.05
    for L in (2.0, 3.0, 5.0):
        ltv0 = (L - 1) / L
        for b in (0.30, 0.50, 1.0, 3.0):
            yrs = np.log(sim.LT / ltv0) / (np.log1p(b) - np.log1p(stake))
            week_loss = sim.START_SOL * (L - 1) * (b - stake) * 7 / 365
            out["sustained_borrow_spike"][f"{L:g}x at {b:.0%}"] = {"days_to_liquidation": float(yrs * 365),
                                                                   "sol_lost_per_week_on_10": float(week_loss)}
    # Dec 2023 (the mSOL dip on DEXes): Kamino's hourly mSOL and JitoSOL prices, as a ratio to each other
    h = {}
    for n in ("main_mSOL", "main_JitoSOL", "main_SOL"):
        js = json.loads((raw / "kamino_hourly" / f"{n}.json").read_text())["history"]
        h[n] = pd.Series({pd.Timestamp(x["timestamp"]): float(x["metrics"]["assetOraclePriceUSD"]) for x in js})
    ratio = (h["main_mSOL"] / h["main_JitoSOL"]).dropna()
    r_sol = (h["main_mSOL"] / h["main_SOL"]).dropna()
    out["dec2023_hourly"] = {
        "hours": int(len(ratio)),
        "mSOL_over_JitoSOL_min_vs_median_bps": float((ratio.min() / ratio.median() - 1) * 1e4),
        "mSOL_over_JitoSOL_max_vs_median_bps": float((ratio.max() / ratio.median() - 1) * 1e4),
        "mSOL_over_SOL_min_vs_median_bps": float((r_sol.min() / r_sol.median() - 1) * 1e4),
        "mSOL_over_SOL_max_vs_median_bps": float((r_sol.max() / r_sol.median() - 1) * 1e4),
        "hour_of_min_mSOL_over_SOL": str(r_sol.idxmin())}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--frozen", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    raw = Path(a.raw)
    daily = raw / "built" / "daily.csv"
    fz = json.loads(Path(a.frozen).read_text())
    d = pd.read_csv(daily, parse_dates=["date"]).set_index("date")
    out = {"spread": spread_tables(d), "runs": descriptive_runs(daily, sim.Costs(**fz["costs"])),
           "sensitivity_extra_vs_plain_JitoSOL": sensitivities(daily, fz), "stress": stress(raw, d)}
    Path(a.out).write_text(json.dumps(out, indent=1, default=float))
    for k, v in out["spread"]["periods"].items():
        print(k, {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items()})
    print("top borrow weeks", out["spread"]["top_borrow_weeks"])
    for k, v in out["runs"].items():
        print(f"{k:45s} final {v['final']:.3f} vs JitoSOL {v['extra_vs_JitoSOL']:+.3f} vs same LST "
              f"{v['extra_vs_same_LST']:+.3f} maxLTV {v['max_ltv']:.3f} liq {v['liquidations']}")
    print(json.dumps(out["sensitivity_extra_vs_plain_JitoSOL"], indent=1))
    print(json.dumps(out["stress"], indent=1))


if __name__ == "__main__":
    main()
