"""The scored period, run once with the frozen picks (PLAN sections 5-8). Writes results.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import engine as E
from common import COINS, HERE

K = 22
LEVEL = 0.05 / K


def by_year(series):
    out = {}
    for y, g in series.groupby(series.index.year):
        out[str(y)] = {"days": int(len(g)), "return": float(np.prod(1 + g.values) - 1)}
    return out


def brief(ev, rules=("LO", "LS")):
    keep = ("cagr", "end_2000", "sharpe", "max_dd", "trades_per_year", "time_in", "time_short")
    out = {r: {k: ev[r][k] for k in keep if k in ev[r]} for r in rules}
    out["hold"] = {k: ev["hold"][k] for k in ("cagr", "end_2000", "sharpe", "max_dd")}
    out["start"] = ev["start"]
    return out


def main():
    frozen = json.loads((HERE / "frozen.json").read_text())
    checks = json.loads((HERE / "checks.json").read_text())
    end = pd.Timestamp(checks["score_end"])
    panels = {c: E.load_panel(c) for c in COINS}
    etfs = {c: E.load_etf(c) for c in ("BTC", "ETH")}
    out = {"score_start": str(E.SCORE_START.date()), "score_end": str(end.date()), "k": K, "level": LEVEL,
           "frozen": frozen, "pairs": {}, "other_variants": {}}
    for fam, c in E.PAIRS:
        v = frozen[fam]
        p, etf = panels[c], etfs.get(c)
        ev = E.evaluate(fam, v, p, etf, E.SCORE_START, end)
        s = pd.Timestamp(ev["start"])
        hold = ev["series"]["hold"]
        row = {"variant": E.vname(v), "start": ev["start"], "end": ev["end"], "crowded_share": ev["crowded_share"],
               "hold": ev["hold"], "hold_perp": ev["hold_perp"], "hold_by_year": by_year(hold)}
        for rule in ("LO", "LS"):
            net, pos = ev["series"][rule]
            p_ret, p_sh, d_ret, d_sh = E.block_boot_p(net, hold)
            p_rand = E.random_timing_p(p, pos, rule, s, end)
            st = ev[rule]
            passed = bool(st["cagr"] > ev["hold"]["cagr"] and st["sharpe"] > ev["hold"]["sharpe"]
                          and p_ret < LEVEL and p_sh < LEVEL and p_rand < LEVEL)
            row[rule] = dict(st, p_ret=p_ret, p_sharpe=p_sh, p_rand=p_rand, weekly_logret_diff=d_ret,
                             sharpe_diff_weekly=d_sh, verdict="pass" if passed else "no evidence",
                             by_year=by_year(net))
        sens = {}
        for name, kw in (("day_late", {"lag": 1}), ("cash_5pct", {"cash": 0.05}), ("costs_x2", {"cost_mult": 2.0}),
                         ("top_20pct", {"q": 0.80})):
            e2 = E.evaluate(fam, v, p, etf, E.SCORE_START, end, **kw)
            sens[name] = brief(e2)
        row["sensitivities"] = sens
        x, pct, crowded = E.signal(fam, v, p, etf)
        row["deciles_scored"] = E.decile_table(p, pct, crowded, E.SCORE_START - pd.Timedelta(days=1),
                                               end - pd.Timedelta(days=7))
        out["pairs"][f"{fam}_{c}"] = row
        print(fam, c, {r: (round(row[r]["cagr"], 3), round(row[r]["sharpe"], 2), row[r]["verdict"])
                       for r in ("LO", "LS")}, "hold", round(row["hold"]["cagr"], 3), flush=True)
    # every other computed variant, numbers only (no verdict)
    for fam in ("FUND", "OI", "BASIS"):
        for v in E.GRID[fam]:
            if v == frozen[fam]:
                continue
            for c in COINS:
                ev = E.evaluate(fam, v, panels[c], None, E.SCORE_START, end)
                out["other_variants"][f"{fam}_{c}_{E.vname(v)}"] = brief(ev)
    (HERE / "results.json").write_text(json.dumps(out, indent=1) + "\n")
    print("wrote results.json")


if __name__ == "__main__":
    main()
