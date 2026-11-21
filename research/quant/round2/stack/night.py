"""r2-stack: the leading combination on buys nobody chose it on: the rule's night buys (bought by the look, not in the
certification's daytime set), all 48 days. Each fold week's night buys get that fold's own cuts (the walk-forward's
choice for QF|TQ, made on the eligible buys of the earlier weeks), so nothing here is fitted on night buys.

    python night.py
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore")
import freeze  # noqa: E402
import stack as S  # noqa: E402


def main():
    c = S.slab.coins_all()
    nb = c[c["bought"] & ~c["eligible"] & c["ret"].notna()].copy()
    nb["week"] = [S.q.week_of(d) for d in nb["day"]]
    cc = S.q.con()
    feats = []
    for d, g in nb.groupby("day"):
        tr = S.q.curve(d, list(g["mint"]), c=cc)
        by = {m: x for m, x in tr.groupby("mint")}
        for r in g.itertuples():
            t = by.get(r.mint)
            D = float(r.decision_ts)
            if t is None or not np.isfinite(D):
                f = {"n_1m": np.nan, "bshare_1m": np.nan, "nsell_5": np.nan, "n_visible": 0}
            else:
                f = freeze.features(t["ts"].to_numpy(float), t["is_buy"].to_numpy(bool), D)
                if not f["n_visible"]:
                    f = {"n_1m": np.nan, "bshare_1m": np.nan, "nsell_5": np.nan, "n_visible": 0}
            f.update(mint=r.mint, day=d)
            feats.append(f)
    F = pd.DataFrame(feats)
    nb = nb.merge(F, on=["mint", "day"], how="left")
    res = json.loads((S.CACHE / "wf_results.json").read_text())
    ch = res["QF|TQ"]["choice"] if "choice" in res["QF|TQ"] else None
    # QF|TQ (tuned mode) has no stored choice; recompute each fold's tuned cuts as the walk-forward made them
    e = S.table()
    wf = S.WF(e, mode="tuned")
    keep = np.ones(len(nb), bool)
    for w in wf.fw:
        lab_qf = wf.tuned("QF", w)[1]
        lab_tq = wf.tuned("TQ", w)[1]
        a, b = lab_qf.split(" | ")
        ca = float(a.split("<")[1])
        cb = float(b.split(">")[1])
        k = int(lab_tq.split("<")[1])
        m = (nb["week"] == w).to_numpy()
        n1, b1, ns = nb["n_1m"].to_numpy(float), nb["bshare_1m"].to_numpy(float), nb["nsell_5"].to_numpy(float)
        skip = (np.where(np.isfinite(n1), n1 < ca, False) | np.where(np.isfinite(b1), b1 > cb, False)
                | np.where(np.isfinite(ns), ns < k - 0.5, False))
        keep[m] = ~skip[m]
    oos = nb["week"].isin(wf.fw).to_numpy()
    r = nb["ret"].to_numpy(float)
    rl = nb["ret_look"].to_numpy(float)
    sub = nb[oos].assign(keep=keep[oos])
    print(f"night buys in the 8 fold weeks: {oos.sum()}, mean {r[oos].mean():+.2f}%")
    print(f"QF|TQ with each fold's cuts: kept {keep[oos].mean():.0%}, kept mean {r[oos & keep].mean():+.2f}%, "
          f"skipped mean {r[oos & ~keep].mean():+.2f}%, LIFT {S.lift_of(r[oos], keep[oos]):+.2f} "
          f"(ret_look {S.lift_of(rl[oos], keep[oos]):+.2f})")
    days = sub["day"].to_numpy()
    ud = sorted(set(days))
    rng = np.random.default_rng(7)
    rr, kk = sub["ret"].to_numpy(float), sub["keep"].to_numpy(bool)
    idx = {d: np.nonzero(days == d)[0] for d in ud}
    bs = []
    for _ in range(2000):
        p = np.concatenate([idx[ud[j]] for j in rng.integers(0, len(ud), len(ud))])
        bs.append(rr[p][kk[p]].mean() - rr[p].mean())
    print(f"  90% interval (days resampled) {np.quantile(bs, 0.05):+.2f} to {np.quantile(bs, 0.95):+.2f}")
    print("  by fold:", {w: round(S.lift_of(r[(nb['week'] == w).to_numpy()], keep[(nb['week'] == w).to_numpy()]), 1)
                         for w in wf.fw})


if __name__ == "__main__":
    main()
