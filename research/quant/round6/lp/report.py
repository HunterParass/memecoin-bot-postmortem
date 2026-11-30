"""Print the tables for RESULTS.md from results.json (and train_results.json, measure.json, Meteora's raw history).

  python -I report.py [--results results.json] [--raw RAW]
"""

from __future__ import annotations

import argparse
import glob
import json
import math
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
NAME = {
    "A1": "Orca SOL-USDC, full range", "A2": "Orca SOL-USDC, +-25%", "A3": "Orca SOL-USDC, +-10%",
    "A4": "Orca SOL-USDC, +-5%", "A5": "Raydium CLMM SOL-USDC, full range", "A6": "Raydium CLMM SOL-USDC, +-25%",
    "A7": "Raydium CLMM SOL-USDC, +-10%", "A8": "Raydium CLMM SOL-USDC, +-5%",
    "A9": "Raydium standard AMM SOL-USDC (full range)",
    "B1": "Orca JitoSOL-SOL, full range", "B2": "Orca JitoSOL-SOL, +-2%", "B3": "Orca JitoSOL-SOL, +-0.5%",
    "B4": "Raydium JitoSOL-SOL, full range", "B5": "Raydium JitoSOL-SOL, +-2%", "B6": "Raydium JitoSOL-SOL, +-0.5%",
}


def pct(x, d=1):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:+.{d}f}%"


def pval(p):
    return "<0.0001" if p < 1e-4 else f"{p:.4f}"


def fmt_c(c):
    if c is None:
        return "never"
    if c == float("inf"):
        return "any"
    return f"{c:.1f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(HERE / "results.json"))
    ap.add_argument("--raw", default="")
    a = ap.parse_args()
    r = json.load(open(a.results))
    days = r["days"]
    ann = lambda x: (1 + x) ** (365 / days) - 1  # noqa: E731
    p0, p1 = r["sol_usd_start"], r["sol_usd_end"]
    fr = r["frozen"]
    print(f"S: {r['period'][0]} to {r['period'][1]} ({days} days). SOL ${p0:.2f} -> ${p1:.2f} "
          f"({pct(p1 / p0 - 1)}). k = {fr['k']}, k_all = {r['k_all']}.\n")

    print("### Benchmarks\n")
    print("| Benchmark | In SOL | In US$ | Worst month (SOL) | Dollars on 10 SOL (start value "
          f"${10 * p0:,.0f}) |")
    print("|---|---|---|---|---|")
    for k, lab in (("jitosol", "Hold JitoSOL"), ("hold_sol", "Hold SOL"), ("fifty_fifty", "50/50 SOL/USDC held")):
        b = r["benchmarks"][k]
        print(f"| {lab} | {pct(b['ret_sol'])} | {pct(b['ret_usd'])} | {pct(b['worst_month_sol'])} "
              f"({b['worst_month_name']}) | ${b['end_sol'] * p1 - 10 * p0:+,.0f} |")

    print("\n### Contenders (the bar: beat JitoSOL in SOL at p < 0.01; SOL-USDC ones also the 50/50 hold)\n")
    cen = {v["id"]: v for v in r["variants"] if v["bracket"] == "central"}
    pes = {v["id"]: v for v in r["variants"] if v["bracket"] == "pessimistic"}
    opt = {v["id"]: v for v in r["variants"] if v["bracket"] == "optimistic"}
    rows = []
    for vid in (fr["A_star"], fr["B_star"]):
        v = cen[vid]
        rows.append((f"{vid}* {NAME[vid]} (central)", v, v["family"] == "A"))
    kam = {k["id"]: k for k in r["kamino"].values() if k["id"] in ("C1", "C2", "C3")}
    for cid, lab, is_usdc in (("C1", "Kamino SOL-USDC vault", True), ("C2", "Kamino JitoSOL-SOL vault", False),
                              ("C3", "Kamino mSOL-SOL vault", False)):
        if cid in kam:
            rows.append((f"{cid} {lab}", kam[cid], is_usdc))
    print("| Contender | In SOL (a year) | In US$ | vs JitoSOL (log pts) | p | vs 50/50 | p | Passes? |")
    print("|---|---|---|---|---|---|---|---|")
    for lab, v, is_usdc in rows:
        ok1 = v["minus_jitosol"] > 0 and v["p_vs_jitosol"] < fr["alpha_each"]
        ok2 = (not is_usdc) or (v["minus_5050"] > 0 and v["p_vs_5050"] < fr["alpha_each"])
        verdict = "yes" if ok1 and ok2 else ("price only (SOL fell)" if ok1 and not ok2 else "no")
        print(f"| {lab} | {pct(v['ret_sol'])} ({pct(ann(v['ret_sol']))}) | {pct(v['ret_usd'])} | "
              f"{100 * v['minus_jitosol']:+.1f} | {pval(v['p_vs_jitosol'])} | "
              f"{100 * v['minus_5050']:+.1f} | {pval(v['p_vs_5050'])} | {verdict} |")

    print("\n### Every simulated variant (central; optimistic / pessimistic in brackets)\n")
    print("| ID | Position | In SOL | Optimistic / pessimistic | In US$ | vs JitoSOL (p) | vs 50/50 (p) | Fees+rewards "
          "| Loss to price moves (IL) | Costs | Re-centers a month | Out of range | Worst month vs JitoSOL | "
          "Break-even C (measured C) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for vid in NAME:
        v = cen[vid]
        be = fmt_c(v.get("breakeven_C_vs_jitosol")) if vid != "A9" else "n/a (C = 1)"
        print(f"| {vid}{'*' if v['contender'] else ''} | {NAME[vid]} | {pct(v['ret_sol'])} | "
              f"{pct(opt[vid]['ret_sol'])} / {pct(pes[vid]['ret_sol'])} | {pct(v['ret_usd'])} | "
              f"{100 * v['minus_jitosol']:+.1f} ({pval(v['p_vs_jitosol'])}) | "
              f"{100 * v['minus_5050']:+.1f} ({pval(v['p_vs_5050'])}) | {v['fees_rew_sol']:.2f} SOL | "
              f"{v['il_sol']:.2f} SOL | {v['cost_sol']:.3f} SOL | {v['recenters_per_month']:.1f} | "
              f"{100 * v['out_of_range_share']:.1f}% | {pct(v['worst_month_vs_jitosol'])} ({v['worst_month_name']}) | "
              f"{be} ({v['C']:.1f}) |")

    print("\n### Kamino vaults (realized)\n")
    print("| Vault | Pair | TVL start -> end | In SOL | In US$ | vs JitoSOL (p) | vs 50/50 (p) | Fees collected "
          "(US$, % of start) | Held starting tokens | Vault | Loss (price moves, re-centering, Kamino's cut) | "
          "Worst month vs JitoSOL | Note |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for addr, k in r["kamino"].items():
        dcp = k.get("decomp") or {}
        print(f"| {k['id']} {addr[:6]} | {k['pair']} | ${(k['tvl_start'] or 0) / 1e6:.2f}M -> "
              f"${(k['tvl_end'] or 0) / 1e6:.2f}M | {pct(k['ret_sol'])} | {pct(k['ret_usd'])} | "
              f"{100 * k['minus_jitosol']:+.1f} ({pval(k['p_vs_jitosol'])}) | {100 * k['minus_5050']:+.1f} "
              f"({pval(k['p_vs_5050'])}) | {pct(dcp.get('fees_pct_usd'))} | "
              f"{pct(dcp.get('hold_start_tokens_pct_usd'))} "
              f"| {pct(dcp.get('vault_pct_usd'))} | {pct(dcp.get('loss_pct_usd'))} | "
              f"{pct(k['worst_month_vs_jitosol'])} ({k['worst_month_name']}) | {k['note'] or ''} |")

    print("\n### Dollars and SOL on 10 SOL (central)\n")
    print(f"| Strategy | SOL after a year | Gain in SOL | Gain in US$ (start value ${10 * p0:,.0f}) | "
          f"Gain at today's price (${p1:.0f}) |")
    print("|---|---|---|---|---|")
    items = [("Hold JitoSOL", r["benchmarks"]["jitosol"]["end_sol"]), ("Hold SOL", 10.0),
             ("50/50 held", r["benchmarks"]["fifty_fifty"]["end_sol"])]
    items += [(f"{vid} {NAME[vid]}", cen[vid]["end_sol"]) for vid in (fr["A_star"], fr["B_star"])]
    items += [(f"{k['id']} Kamino {k['pair']}", k["end_sol"]) for k in r["kamino"].values() if k["contender"]]
    for lab, e in items:
        print(f"| {lab} | {e:.3f} | {e - 10:+.3f} | ${e * p1 - 10 * p0:+,.0f} | ${(e - 10) * p1:+,.0f} |")

    print("\n### Month by month in SOL (%)\n")
    keys = ["jitosol", "hold_sol", "fifty_fifty", fr["A_star"], fr["B_star"]] + \
        [k for k in r["monthly"] if k.startswith(("C1", "C2", "C3"))]
    months = list(r["monthly"]["jitosol"].keys())
    print("| Month | " + " | ".join(keys) + " |")
    print("|---|" + "---|" * len(keys))
    for m in months:
        print(f"| {m} | " + " | ".join(f"{100 * r['monthly'][k].get(m, float('nan')):+.2f}" for k in keys) + " |")

    if a.raw:
        print("\n### Meteora DLMM (described only)\n")
        raw = Path(a.raw)
        for name in ("met_sol_usdc_bs4", "met_jitosol_sol"):
            rows = []
            for f in sorted(glob.glob(str(raw / "meteora" / f"volume_{name}_*.json"))):
                rows += json.load(open(f)).get("data", [])
            df = pd.DataFrame(rows)
            if df.empty:
                print(f"- {name}: no history")
                continue
            df["t"] = pd.to_datetime(df["timestamp"], unit="s")
            df = df.drop_duplicates("t").set_index("t").sort_index()
            df = df[df["volume"] > 0]
            q = df.resample("QS").agg({"volume": "sum", "fees": "sum", "protocol_fees": "sum"})
            print(f"- {name}: daily history from {df.index.min().date()} ({len(df)} days with volume)")
            pool = json.load(open(raw / "meteora" / f"pool_{name}.json"))
            tvl = pool.get("tvl")
            f24 = (pool.get("fees") or {}).get("24h")
            print(f"- {name} ({pool.get('address')}): today TVL ${tvl:,.0f}, fees 24h ${f24:,.0f} "
                  f"({100 * 365 * f24 / tvl:.1f}% a year on TVL, before the protocol's cut)")
            for t, row in q.iterrows():
                print(f"  - {t.date()} quarter: volume ${row['volume'] / 1e6:,.1f}M, fees ${row['fees'] / 1e3:,.1f}k")


if __name__ == "__main__":
    main()
