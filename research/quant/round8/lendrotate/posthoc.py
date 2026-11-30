"""Post-hoc checks, written AFTER the scored results were seen (no verdicts; labelled post-hoc in RESULTS.md).

1. Kamino's own rates: DefiLlama's Kamino USDC rate ran ~0.2-0.3 points a year below Kamino's own API in the scored
   years. Rerun V1 and V4 (and their stay-puts) with Kamino's own daily `supplyInterestAPY` in place of DefiLlama's.
2. 2026 alone on Ethereum (gas fell to ~1 gwei): fresh money on Jan 5, 2026, to Nov 29, 2026.
Writes posthoc.json.

Usage: nice -n 10 .venv/bin/python -I research/quant/round8/lendrotate/posthoc.py
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    DAYS,
    RAW,
    SCORE_END,
    SCORE_START,
    bench_jito,
    bench_tbill,
    block_bootstrap_p,
    load_jito,
    load_market,
    load_tbills,
    mondays,
    save_json,
    simulate,
    yearly,
)


def kamino_api(sym: str) -> pd.Series:
    rows = {}
    for f in sorted(glob.glob(str(RAW / "kamino" / f"{sym}_*.json"))):
        for h in json.loads(Path(f).read_text())["history"]:
            rows[pd.Timestamp(h["timestamp"][:10])] = 100 * float(h["metrics"]["supplyInterestAPY"])
    return pd.Series(rows).sort_index().groupby(level=0).last().reindex(DAYS)


def compare(run, benches: dict, cap: float) -> dict:
    out = {"yield_pct_yr": round(yearly(run, cap), 3), "switches": len(run.switches)}
    for k, b in benches.items():
        p = block_bootstrap_p(run.weekly_log - b.weekly_log)
        out[k] = {"yield_pct_yr": round(yearly(b, cap), 3), "p": round(p, 4)}
    return out


def main() -> None:
    tb, jr = load_tbills(), load_jito()
    weeks = mondays(SCORE_START, SCORE_END)
    res = {}
    for g, pool, sym, cap in (("usdc_sol", "sol_usdc_kamino", "USDC", 2000.0),
                              ("sol_sol", "sol_sol_kamino", "SOL", 10.0)):
        m = load_market(g)
        k = kamino_api(sym)
        df = m.pools[pool]
        df["base_raw"] = k
        df["base_f3"] = k.ffill(limit=3)
        df["base_earn"] = k.ffill().where(k.index >= k.first_valid_index())
        m._cache.clear()
        stay = simulate(m, weeks, cap, "stay")
        other = bench_jito(jr, weeks, cap) if g == "sol_sol" else bench_tbill(tb, weeks, cap)
        res[f"kamino_own_rates_{g}"] = compare(simulate(m, weeks, cap, "rotate"),
                                                {"stay": stay, "jitosol" if g == "sol_sol" else "tbills": other}, cap)
    eth = load_market("usdc_eth")
    w26 = mondays(pd.Timestamp("2026-01-05"), SCORE_END)
    for cap in (2000.0, 10000.0):
        stay = simulate(eth, w26, cap, "stay")
        tbr = bench_tbill(tb, w26, cap)
        r = {"weeks": len(w26)}
        for name, x in (("V2", 0.0), ("V3", 1.0)):
            r[name] = compare(simulate(eth, w26, cap, "rotate", x=x), {"stay": stay, "tbills": tbr}, cap)
        res[f"eth_2026_only_{int(cap)}"] = r
    save_json("posthoc.json", res)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
