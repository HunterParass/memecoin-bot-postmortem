"""r2-stack: does each variant hold late? Lift on the last 3 folds (Sep 21 - Oct 6) and on Sep 25 - Oct 6 (the
data's overlap with F, where r2-live finds the survivors' lifts gone), with each fold's own walk-forward choice.

    python late.py
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
warnings.filterwarnings("ignore")
import stack as S  # noqa: E402


def boot_lift(r, k, days, n=2000, seed=7):
    ud = sorted(set(days))
    idx = {d: np.nonzero(days == d)[0] for d in ud}
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        p = np.concatenate([idx[ud[j]] for j in rng.integers(0, len(ud), len(ud))])
        kk = k[p]
        out.append(r[p][kk].mean() - r[p].mean() if kk.any() else 0.0)
    return np.quantile(out, 0.05), np.quantile(out, 0.95)


def main():
    e = S.table()
    K = pd.read_parquet(S.CACHE / "wf_keeps.parquet")
    r = e["ret"].to_numpy(float)
    rl = e["ret_look"].to_numpy(float)
    d = e["day"].to_numpy()
    wk = e["week"].to_numpy()
    fw = S.folds(e)
    early = np.isin(wk, fw) & (d < "2026-09-25")
    lateF = d >= "2026-09-25"
    last3 = np.isin(wk, fw[-3:])
    print(f"buys: folds before Sep 25 {early.sum()}, Sep 25 - Oct 6 {lateF.sum()} (mean {r[lateF].mean():+.2f}%), "
          f"last 3 folds {last3.sum()}")
    rows = []
    for n in K.columns:
        if n in ("mint", "day"):
            continue
        k = K[n].to_numpy(bool)
        ok = np.isfinite(rl)
        lo, hi = boot_lift(r[lateF], k[lateF], d[lateF])
        rows.append({"variant": n, "kept late": k[lateF].mean(),
                     "lift <Sep25": S.lift_of(r[early], k[early]),
                     "lift Sep25-Oct6": S.lift_of(r[lateF], k[lateF]), "90% lo": lo, "90% hi": hi,
                     "look Sep25-Oct6": S.lift_of(rl[lateF & ok], k[lateF & ok]),
                     "lift last3": S.lift_of(r[last3], k[last3])})
    df = pd.DataFrame(rows).sort_values("lift Sep25-Oct6", ascending=False)
    pd.set_option("display.width", 200)
    print(df.round(2).to_string(index=False))
    df.round(3).to_csv(S.CACHE / "late.csv", index=False)


if __name__ == "__main__":
    main()
