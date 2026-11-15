"""filter-crowd: how crowded the buyback trade has been lately, from the pools' wallets (Ideas #367/#374's question).

For every graduated trigger coin: the wallets other than the agent (its biggest buyer in g..g+330 s) that sold into
the buyback window, their count and the SOL they took out, known at g + 330 s. For a buy decided at t: the median
over the coins whose window closed in the 6 h before t. Hypothesis fixed before looking: the more farmers selling
into the agent lately, the less the agent leaves for us (skip the most crowded fifth).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import features as F  # noqa: E402
import qlab  # noqa: E402

WINDOW_S = 6 * 3600.0


def coin_farm(lab, coins_day: pd.DataFrame, c=None) -> pd.DataFrame:
    """One row a graduated coin of the day: known (g + window), farmers, farm_sol, agent_sol."""
    gd = coins_day[coins_day["g"].notna()][["mint", "g"]]
    if not len(gd):
        return pd.DataFrame(columns=["mint", "known", "farmers", "farm_sol", "agent_sol"])
    p = lab.pools(gd["mint"].tolist(), c=c).merge(gd, on="mint")
    p = p[(p["ts"] >= p["g"]) & (p["ts"] <= p["g"] + F.FARM_WINDOW_S)]
    b = p[p["is_buy"]].groupby(["mint", "wallet"])["sol"].sum().reset_index()
    ag = b.sort_values("sol").groupby("mint").tail(1).rename(columns={"wallet": "agent", "sol": "agent_sol"})
    p = p.merge(ag, on="mint", how="left")
    s = p[(~p["is_buy"]) & (p["wallet"] != p["agent"])]
    out = s.groupby("mint").agg(farmers=("wallet", "nunique"), farm_sol=("sol", "sum")).reset_index()
    out = gd.merge(out, on="mint", how="left").merge(ag[["mint", "agent_sol"]], on="mint", how="left")
    out[["farmers", "farm_sol"]] = out[["farmers", "farm_sol"]].fillna(0)
    out["known"] = out["g"] + F.FARM_WINDOW_S
    return out.drop(columns=["g"])


def lately(farm: pd.DataFrame, dec: np.ndarray) -> pd.DataFrame:
    """For each decision time: the median farmers and farm SOL over coins whose window closed in the 6 h before."""
    farm = farm.sort_values("known")
    k = farm["known"].to_numpy(float)
    out = []
    for t in dec:
        lo, hi = np.searchsorted(k, t - WINDOW_S, "left"), np.searchsorted(k, t - F.LAG_S, "left")
        g = farm.iloc[lo:hi]
        out.append({"mf_farmers": g["farmers"].median() if len(g) else np.nan,
                    "mf_farm_sol": g["farm_sol"].median() if len(g) else np.nan,
                    "mf_n": len(g)})
    return pd.DataFrame(out)


if __name__ == "__main__":
    import study as S

    coins = qlab.coins("discovery")
    c = qlab.con()
    farm = pd.concat([coin_farm(qlab, coins[coins["day"] == d], c) for d in qlab.days("discovery")])
    farm.to_parquet(F.CACHE / "farm_coins.parquet", index=False)
    print(f"{len(farm)} graduations; farmers a coin: median {farm['farmers'].median():.0f}, "
          f"farm SOL a coin median {farm['farm_sol'].median():.1f}, agent SOL median {farm['agent_sol'].median():.1f}")
    df = S.build(with_wallets=False)
    df = pd.concat([df, lately(farm, df["dec_ts"].to_numpy(float))], axis=1)
    for col in ("mf_farmers", "mf_farm_sol"):
        print(col, "rho by week", [round(g[col].corr(g["ret"], method="spearman"), 2) for _, g in df.groupby("week")],
              "AUC not graduating", round(S.auc(~df["grad"].to_numpy(bool), df[col].to_numpy(float)), 3))
        keep, tested = S.hyp(df, col, "high")
        print("  " + S.line(f"hyp-farm-crowd-lately ({col} high 20%)", df, keep, tested, 1).replace("\n", "\n  "))
