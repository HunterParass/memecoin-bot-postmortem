"""r2-nevergrad's cross-coin features re-checked (r2-audit's own code, read only on their cache):
A. the registry's rows for 3 random trigger coins rebuilt from qlab.wallets / coins (R, grad, buy_sol, pnl);
B. x_known_b, x_dead_b, x_heavy_b for 25 random eligible buys rebuilt from the registry with my own lookup: the coin's
   buyers in qlab.wallets up to D - 1, their rows on OTHER coins with D - 1 - 7 d <= R < D - 1;
C. the strictness of R: how many registry rows a decision counts whose coin was still on its curve or in its 4-h wait."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402

qlab = bar.qlab
NG = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache")


def main(seed=5):
    rng = np.random.default_rng(seed)
    reg = pd.read_parquet(NG / "registry.parquet")
    mints = pd.read_parquet(NG / "registry_mints.parquet")["mint"].to_numpy()
    co = qlab.coins("discovery").sort_values("t60").drop_duplicates("mint", keep="first")
    c = qlab.con()
    # A
    print("A. registry rows rebuilt")
    for mc in rng.choice(reg["mc"].unique(), 3, replace=False):
        m = mints[mc]
        row = co[co["mint"] == m].iloc[0]
        w = qlab.wallets(row["day"], [m], c=c)
        grad = row["g"] == row["g"]
        R = row["g"] if grad else row["t60"] + 4 * 3600
        agg = w.groupby("wallet").apply(lambda g: pd.Series({
            "buy_sol": g.loc[g.is_buy, "sol"].sum(), "sell_sol": g.loc[~g.is_buy, "sol"].sum(),
            "buy_tok": g.loc[g.is_buy, "tok"].sum(), "sell_tok": g.loc[~g.is_buy, "tok"].sum()}))
        left = (agg.buy_tok - agg.sell_tok).clip(lower=0)
        pnl = (agg.sell_sol + (left * qlab.G if grad else 0)) / agg.buy_sol
        rr = reg[reg["mc"] == mc]
        print(f"  {m[:8]} day {row['day']}: my R {R:.0f} theirs {rr['R'].iloc[0]:.0f}; grad {int(grad)} theirs "
              f"{int(rr['grad'].iloc[0])}; wallets {len(agg)} theirs {len(rr)}; buy_sol {agg.buy_sol.sum():.2f} theirs "
              f"{rr['buy_sol'].sum():.2f}; median pnl {np.nanmedian(pnl[agg.buy_sol > 0]):.3f} theirs "
              f"{np.nanmedian(rr['pnl']):.3f}")
    # B
    print("B. x_* rebuilt for random eligible buys")
    fa = pd.read_parquet(NG / "feats_all.parquet")
    e = fa[fa["eligible"]].reset_index(drop=True)
    pick = e.iloc[rng.choice(len(e), 25, replace=False)]
    wh_to_rows = reg.groupby("wh").indices
    bad = 0
    for r in pick.itertuples():
        cut = float(r.D) - 1.0
        w = qlab.wallets(r.day, [r.mint], c=c)
        w = w[w["ts"] <= cut]
        if not len(w):
            continue
        buyers = w.loc[w["is_buy"], "wallet"].unique()
        own = np.nonzero(mints == r.mint)[0]
        own = own[0] if len(own) else -1
        whs = pd.util.hash_array(np.asarray(buyers, dtype=object)).view(np.int64)
        n = np.zeros(len(buyers))
        ng = np.zeros(len(buyers))
        for i, h in enumerate(whs):
            ix = wh_to_rows.get(h)
            if ix is None:
                continue
            sub = reg.iloc[ix]
            sub = sub[(sub["R"] < cut) & (sub["R"] >= cut - 7 * 86400) & (sub["mc"] != own)]
            n[i], ng[i] = len(sub), sub["grad"].sum()
        known = (n >= 1).mean()
        heavy = (n >= 10).mean()
        k3 = n >= 3
        dead = float((1 - ng[k3] / n[k3]).mean()) if k3.any() else np.nan
        ok = (np.isclose(known, r.x_known_b) and np.isclose(heavy, r.x_heavy_b)
              and (np.isclose(dead, r.x_dead_b) or (dead != dead and r.x_dead_b != r.x_dead_b)))
        bad += not ok
        print(f"  {r.mint[:8]} {r.day}: known {known:.3f}/{r.x_known_b:.3f} heavy {heavy:.3f}/{r.x_heavy_b:.3f} "
              f"dead {dead:.3f}/{r.x_dead_b:.3f} {'ok' if ok else 'DIFF'}")
    print(f"  {bad} of 25 differ")
    # C
    print("C. R's timing: graduates' R = g; non-graduates' R = t60 + 4 h")
    g = co[co["g"].notna()]
    print(f"  graduates whose g is past t60 + 4 h: {(g['g'] > g['t60'] + 4 * 3600).sum()} of {len(g)}")
    ng_ = co[co["g"].isna()]
    print(f"  non-graduates (R = t60 + 4 h): {len(ng_)}; their t85 within the data: {ng_['t85'].notna().mean():.1%}")


if __name__ == "__main__":
    main()
