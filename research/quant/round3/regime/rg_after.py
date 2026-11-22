"""The regime study after Oct 17 (HYPOTHESES.md, "After Oct 17"): mechanism data only. No price, return or
graduation result of any coin on or after 2026-10-17 is read or computed here; the inputs are counts already on
record:

- streppy/solana-pump-open's README table (per-day event counts; read Nov 21 by the fresh-data agent and logged in
  research/EXPOSURE_LOG.md): pump.fun curve trades, PumpSwap buys and sales a day. Parsed from the README into
  out/streppy_readme_counts.csv. No data file of the dataset is opened.
- the buyback agent's buys a day divided by 29 (boosted pools a day): research/FARMED_COINS_NOV08.md and
  research/BOOST_FUTURE_NOV08.md (on-chain, mechanism).
- the farmed share and the agent's last buy: those studies and the owner's doctor lines in ideas.md (crowding watch D,
  the buyback monitor).

It sets these beside the pack's own per-day mechanism counts (rg_events.py's cache) on the days both cover, and states
where each candidate's variable would have sat after Oct 17 against its cut from the 58 days.

  .venv/bin/python research/quant/round3/regime/rg_after.py [--readme PATH]
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
CACHE, OUT = HERE / "cache", HERE / "out"
BLIND = "2026-10-17"

# boosted pools a day = the agent's successful buys / 29 (all quotes; ~86% SOL-paired). On-chain counts, mechanism.
AGENT_POOLS = {
    "2026-10-14": 800, "2026-10-15": 722, "2026-10-16": 746,           # FARMED_COINS_NOV08.md
    "2026-10-20": 727, "2026-10-24": 649, "2026-10-25": 591,     # FARMED_COINS; Oct 24 = 18,822 / 29 (BOOST_FUTURE)
    "2026-10-30": 591, "2026-11-03": 772, "2026-11-06": 504, "2026-11-07": 505,
}
SOL_SHARE = 0.86                                                       # FARMED_COINS_NOV08.md: SOL pools of all
# the farmed share of boosted SOL coins (samples; FARMED_COINS: curve signatures under 60 before the agent's buy)
FARMED = [("Oct 14-16", 14, 34), ("Oct 17 - Nov 7 (5 days)", 37, 66), ("Nov 5-8", 14, 22), ("Nov 6 (D)", None, None),
          ("Nov 15 (D)", None, None)]
FARMED_D = {"Nov 6 (D)": 0.54, "Nov 15 (D)": 0.76}                    # the doctor's crowding watch D (ideas.md)
# the agent's last buy after the migration, seconds (medians)
ALAST_AFTER = {"Nov 5-8": 322, "Nov 15": 327, "Nov 21": 325}           # BOOST_FUTURE, PUMP_CHANGES, ideas.md


def readme_counts(path: Path) -> pd.DataFrame:
    rows = []
    for ln in path.read_text().splitlines():
        m = re.match(r"\| `(\d{4}-\d{2}-\d{2})` \|(.*)\|\s*$", ln)
        if not m:
            continue
        f = [x.strip().replace(",", "") for x in m.group(2).split("|")]
        rows.append({"day": m.group(1), "blocks": int(f[0]), "tx_meta": int(f[2]), "sol_transfers": int(f[3]),
                     "ps_buy": int(f[4]), "ps_sell": int(f[5]), "pf_trade": int(f[6])})
    return pd.DataFrame(rows)


def pack_days() -> pd.DataFrame:
    """The pack's own per-day mechanism counts (Aug 10 - Oct 16), by the day the event happened."""
    co = pd.read_parquet(CACHE / "coins.parquet")
    gr = pd.read_parquet(CACHE / "grads.parquet")

    def day(t):
        return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d")

    std = co[co["std"]]
    org = std[~(std["g"].notna() & (std["g"] - std["t60"] <= 1.0))]
    sg = std[std["g"].notna()].drop_duplicates("mint").copy()
    sg["gd"] = sg["g"].map(day)
    t = pd.DataFrame({"trig": org.groupby("day").size(), "grads": sg.groupby("gd").size(),
                      "farm": sg.assign(f=(sg["g"] - sg["created"]) <= 60.0).groupby("gd")["f"].mean()})
    gr["gd"] = gr["g"].map(day)
    t["crowd"] = gr.groupby("gd")["crowd"].median()
    t["alast"] = gr[gr["a_n"] >= 10].groupby("gd")["alast"].median()
    t["pbuy"] = gr.groupby("gd")["pbuy"].median()
    days = json.loads((CACHE / "days.json").read_text())
    t = t[t.index.isin(days)]
    if (t.index >= BLIND).any():
        raise RuntimeError("a day on or after the blind in the pack")
    return t


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--readme", default=str(OUT / "streppy_readme_counts.csv"),
                    help="the README (.md) to parse, or the parsed CSV")
    args = ap.parse_args(argv)
    OUT.mkdir(exist_ok=True)
    p = Path(args.readme)
    rc = readme_counts(p) if p.suffix == ".md" else pd.read_csv(p)
    if p.suffix == ".md":
        rc.to_csv(OUT / "streppy_readme_counts.csv", index=False)
    pk = pack_days()
    out = {"readme_days": len(rc)}
    # 1. the overlap: the README's market-wide counts against the pack's on the same days
    both = pk.join(rc.set_index("day"), how="inner")
    out["overlap_days"] = list(both.index)
    cor = {}
    for a in ("trig", "grads", "farm", "pbuy"):
        for b in ("pf_trade", "ps_buy", "ps_sell"):
            r = spearmanr(both[a], both[b])
            cor[f"{a}~{b}"] = (round(float(r.statistic), 2), round(float(r.pvalue), 3))
    out["overlap_spearman"] = cor
    # 2. the README before and after the blind (counts only)
    rc["period"] = np.where(rc["day"] >= BLIND, "after", np.where(rc["day"] >= "2026-10-07", "fresh", "old"))
    per = rc.groupby("period")[["pf_trade", "ps_buy", "ps_sell", "tx_meta"]].median()
    out["readme_medians"] = {k: {c: int(v) for c, v in r.items()} for k, r in per.iterrows()}
    weekly = rc[rc["day"] >= BLIND].assign(week=lambda x: pd.to_datetime(x["day"]).dt.to_period("W-SUN").astype(str))
    out["readme_after_weekly"] = {w: {c: int(v) for c, v in g[["pf_trade", "ps_buy", "ps_sell"]].median().items()}
                                  for w, g in weekly.groupby("week")}
    # 3. graduations a day: the pack's standard graduations against the agent-based SOL pools where both exist
    cal = {d: (int(pk.loc[d, "grads"]), round(n * SOL_SHARE)) for d, n in AGENT_POOLS.items() if d in pk.index}
    out["grads_calibration"] = cal
    out["agent_sol_pools_after"] = {d: round(n * SOL_SHARE) for d, n in AGENT_POOLS.items() if d >= BLIND}
    out["pack_grads_quantiles"] = {q: float(pk["grads"].quantile(q)) for q in (0.25, 1 / 3, 0.5, 2 / 3)}
    out["pack_trig_quantiles"] = {q: float(pk["trig"].quantile(q)) for q in (0.25, 1 / 3, 0.5, 2 / 3)}
    out["pack_farm_by_period"] = {"Aug 10 - Oct 6": float(pk.loc[pk.index < "2026-10-07", "farm"].mean()),
                                  "Oct 7 - 16": float(pk.loc[pk.index >= "2026-10-07", "farm"].mean())}
    out["pack_alast_by_period"] = {"Aug 10 - Oct 6": float(pk.loc[pk.index < "2026-10-07", "alast"].median()),
                                   "Oct 7 - 16": float(pk.loc[pk.index >= "2026-10-07", "alast"].median())}
    out["farmed_samples"] = [(n, k, m, round(k / m, 2) if m else FARMED_D.get(n)) for n, k, m in FARMED]
    out["alast_after"] = ALAST_AFTER
    (OUT / "after.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
