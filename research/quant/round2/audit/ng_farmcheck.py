"""r2-nevergrad's farmer facts and f_farm_held re-checked, and candidate B (A or the farmer rule) re-run with my code.
A. Farm facts of 4 random graduated coins rebuilt from qlab.pools: wallets that sold in g..g+330 s, the coin's biggest
   pool buyer in that window left out; public at g + 330 s.
B. f_farm_held for 20 random eligible buys from their facts with my own lookup (facts older than D - 1, within 7
   days, never the coin itself; the share of the held tokens at D - 1).
C. B: my re-run of A (cache/keep_w_x__looks_fast_q30_iqr_f8_x87_s.parquet) OR f_farm_held above the 80th percentile of
   the fold's training weeks' eligible buys; and the farmer rule alone."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402
import nulls  # noqa: E402

qlab = bar.qlab
NG = Path("/home/user/ClaudeBot/.claude/worktrees/agent-ad820b8dbe7cc7ab9/research/quant/round2/nevergrad/cache")


def main(seed=4):
    rng = np.random.default_rng(seed)
    fa = pd.read_parquet(NG / "farm.parquet")
    co = qlab.coins("discovery")
    if "A" in sys.argv:
        gr = co[co["g"].notna()].sort_values("t60").drop_duplicates("mint")
        pick = gr.iloc[rng.choice(len(gr), 4, replace=False)]
        p = qlab.pools(list(pick["mint"]))
        for r in pick.itertuples():
            s = p[(p["mint"] == r.mint) & (p["ts"] >= r.g) & (p["ts"] <= r.g + 330)]
            agg = s.groupby("wallet").agg(buy=("sol", lambda v: v[s.loc[v.index, "is_buy"]].sum()),
                                          sell=("sol", lambda v: v[~s.loc[v.index, "is_buy"]].sum()))
            agent = agg["buy"].idxmax() if len(agg) else None
            mine = set(agg.index[(agg["sell"] > 0) & (agg.index != agent)])
            th = fa[fa["mint"] == r.mint]
            my_wh = set(pd.util.hash_array(np.asarray(list(mine), dtype=object)).view(np.int64)) if mine else set()
            print(f"  {r.mint[:8]}: sellers (agent out) mine {len(mine)} theirs {len(th)}, same set "
                  f"{my_wh == set(th['wh'])}; known = g + 330: {np.allclose(th['known'], r.g + 330) if len(th) else '-'}")
    # B
    ff = pd.read_parquet(NG / "farm_feats.parquet")
    b = bar.base()
    e = b.merge(ff[["mint", "day", "f_farm_held"]], on=["mint", "day"], how="left")
    wh, known = fa["wh"].to_numpy(np.int64), fa["known"].to_numpy(float)
    order = np.argsort(wh, kind="stable")
    wh, known, fmint = wh[order], known[order], fa["mint"].to_numpy()[order]
    c = qlab.con()
    bad = 0
    for r in e.iloc[rng.choice(len(e), 20, replace=False)].itertuples():
        cut = float(r.decision_ts) - 1
        w = qlab.wallets(r.day, [r.mint], c=c)
        w = w[w["ts"] <= cut]
        if not len(w):
            continue
        net = (w.assign(n=np.where(w["is_buy"], 1.0, -1.0) * w["tok"]).groupby("wallet")["n"].sum()).clip(lower=0)
        h = pd.util.hash_array(np.asarray(net.index, dtype=object)).view(np.int64)
        farm = np.zeros(len(h), bool)
        for i, x in enumerate(h):
            lo, hi = np.searchsorted(wh, x, "left"), np.searchsorted(wh, x, "right")
            k = known[lo:hi]
            m = fmint[lo:hi]
            farm[i] = bool(((k < cut) & (k >= cut - 7 * 86400) & (m != r.mint)).any())
        mine = float(net.to_numpy()[farm].sum() / net.sum()) if net.sum() > 0 else np.nan
        ok = np.isclose(mine, r.f_farm_held) or (mine != mine and r.f_farm_held != r.f_farm_held)
        bad += not ok
        print(f"  {r.mint[:8]} {r.day}: f_farm_held mine {mine:.4f} theirs {r.f_farm_held:.4f} {'ok' if ok else 'DIFF'}")
    print(f"  {bad} of 20 differ")
    # C
    k = pd.read_parquet(HERE / "cache" / "keep_w_x__looks_fast_q30_iqr_f8_x87_s.parquet")
    e = e.merge(k, on=["mint", "day"], how="left")
    wk = e["week"].to_numpy()
    ex = e["exit_ts"].fillna(np.inf).to_numpy(float)
    v = e["f_farm_held"].to_numpy(float)
    farm_skip = np.zeros(len(e), bool)
    for w in bar.FOLDS:
        tr = (wk < w) & (ex < pd.Timestamp(w, tz="UTC").timestamp())
        thr = np.nanquantile(v[tr], 0.8)
        te = wk == w
        farm_skip[te] = np.where(np.isfinite(v[te]), v[te] > thr, False)
    a_keep = e["keep"].fillna(True).to_numpy(bool)
    for name, kk in (("farmer rule alone", ~farm_skip), ("B = A (mine) or farmer", a_keep & ~farm_skip)):
        keep = {(m, d): bool(x) for m, d, x in zip(e["mint"], e["day"], kk)}
        for col in ("ret", "ret_look"):
            print(name, nulls.lline(nulls.lift(keep, b, col, perms=300)))


if __name__ == "__main__":
    main()
