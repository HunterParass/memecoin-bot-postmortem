"""Descriptive numbers added after the scored run (no test, no verdict): today's signal values, when the floor DCA
bought, start and end prices, and how MVRV's 2021 peak lined up with the price tops. Writes extra.json.
Usage: python -I extra.py"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I leaves the script's folder off the path
import common as C  # noqa: E402


def r(x):
    return None if pd.isna(x) else round(float(x), 4)


def main():
    sg = C.signals()
    cal = sg.index
    out = {}
    last = sg.iloc[-1]
    keys = ["price", "mvrv", "rp", "z", "nupl", "puell"]
    out["latest"] = {"date": str(cal[-1].date()), **{k: r(last[k]) for k in keys}}
    out["score_start"] = {"date": "2020-11-30", **{k: r(sg.loc["2020-11-30", k]) for k in keys}}
    sol = C.load_cm("sol")["PriceUSD"]
    out["sol_price"] = {"2020-11-30": r(sol.loc["2020-11-30"]), "2026-11-29": r(sol.loc["2026-11-29"]),
                        "min_after_2021": r(sol.loc["2021-12-01":].min()),
                        "min_after_2021_date": str(sol.loc["2021-12-01":].idxmin().date())}
    # floor DCA buy weeks in the scored period
    sc = (cal > C.SCORE_START) & (cal <= C.SCORE_END)
    mp = sg["mvrv"].shift(C.LAG_TRADE)[sc]
    b = C.buy_mask(int(sc.sum()))
    days = cal[sc][b]
    for X in [1.0, 1.1, 1.2]:
        hit = days[(mp.values[b] < X)]
        out[f"floor_buy_weeks_X_{X}"] = {"count": len(hit), "first": str(hit[0].date()) if len(hit) else None,
                                         "last": str(hit[-1].date()) if len(hit) else None,
                                         "by_year": {str(y): int((hit.year == y).sum()) for y in range(2020, 2027)}}
    # MVRV's scored-period days at or above 3.5, and days below 1 / 1.1 / 1.2 by year
    m = sg["mvrv"][sc]
    out["mvrv_scored"] = {
        "days_ge_3.5": int((m >= 3.5).sum()), "first_ge_3.5": str(m[m >= 3.5].index[0].date()),
        "last_ge_3.5": str(m[m >= 3.5].index[-1].date()),
        "below_by_year": {str(y): {f"lt_{x}": int((m[m.index.year == y] < x).sum()) for x in [1.0, 1.1, 1.2]}
                          for y in range(2020, 2027)}}
    # price tops of 2021 and the MVRV on those days
    p = sg["price"]
    a = p.loc["2021-01-01":"2021-07-31"]
    out["tops_2021"] = {"april_top": str(a.idxmax().date()), "april_price": r(a.max()),
                        "april_mvrv": r(sg.loc[a.idxmax(), "mvrv"]),
                        "nov_top": str(p.loc["2021-08-01":"2021-12-31"].idxmax().date())}
    # BTC's price at the start of each scored year, for the narrative
    out["btc_price_year_starts"] = {str(y): r(p.loc[f"{y}-01-01"]) for y in range(2021, 2027)}
    # yearly returns of holding and of the frozen lump rules (calendar years in the scored period)
    rb = sg["price"].pct_change().fillna(0.0)
    rc = C.bill_returns(cal)
    pos = {"v1_mvrv_bands": C.position_from_state(C.state_machine(sg["mvrv"], 1.0, 3.5)),
           "v4_puell_bands": C.position_from_state(C.state_machine(sg["puell"], 0.5, 4.0)),
           "v5_halving": C.position_from_state(C.halving_state(cal, 18), lag=0)}
    T = int(sc.sum())
    full = {"hold_btc": C.lump_returns(np.ones(T), rb[sc].values, rc[sc].values), "tbills": rc[sc].values}
    for k, pp in pos.items():
        full[k] = C.lump_returns(pp[sc].values.astype(float), rb[sc].values, rc[sc].values)
    years = cal[sc].year
    yr = {str(y): {k: r(np.prod(1 + v[years == y]) - 1) for k, v in full.items()} for y in range(2020, 2027)}
    out["calendar_year_returns_scored"] = yr
    # how many years of data a difference this size would need: the rule's gap to holding (log growth a year)
    # against the yearly spread of that gap, for a one-sided 1% test (z = 2.33)
    need = {}
    for k in ["v1_mvrv_bands", "v5_halving"]:
        d = np.log1p(full[k]) - np.log1p(full["hold_btc"])
        gap, te = d.mean() * 365, d.std(ddof=1) * np.sqrt(365)
        need[k] = {"log_gap_a_year": r(gap), "spread_a_year": r(te), "years_needed": r((2.33 * te / gap) ** 2)}
    out["years_of_data_needed"] = need
    with open(os.path.join(C.HERE, "extra.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
