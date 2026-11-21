"""r2-audit's own scorer for FILTER_ROUND2.md's bar, written from the protocol's words alone (not from any agent's
code), so a candidate's claimed numbers can be checked against an independent implementation.

The bar, as written:
- folds: the ISO weeks Aug 17 - Oct 5 (8 weeks); each chosen on earlier weeks only, scored, stitched;
- paired with today's rule on the same buys (the certification's eligible buys), a skipped buy counting 0, on both
  `ret` and `ret_look`;
- the stitched gain >= +2 points a buy, its 90% interval (whole days resampled) above zero;
- positive in at least 6 of the 8 folds; at least 50% of the buys kept.

`keep` is a dict {(mint, day): bool} over the base buys of the scored weeks (a missing key is a skip).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QLAB_HOLDOUT_FROM", "2099-12-31")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

import qlab  # noqa: E402

FOLDS = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
         "2026-10-05"]


def base(cache: bool = True):
    """The eligible buys of all 48 days: mint, day, week, ret, ret_look, decision_ts and the coins() row."""
    import pandas as pd

    p = HERE / "cache" / "base.parquet"
    if cache and p.exists():
        return pd.read_parquet(p)
    assert qlab.HOLDOUT_FROM > "2026-10-08", "set QLAB_HOLDOUT_FROM=2099-12-31"
    df = qlab.coins("discovery")
    b = df[df["eligible"]].copy()
    b["week"] = [qlab.week_of(d) for d in b["day"]]
    p.parent.mkdir(exist_ok=True)
    b.to_parquet(p, index=False)
    return b


def boot_mean(by_day: dict, boot: int = 2000, seed: int = 7):
    """The 90% interval of the mean a buy, resampling whole days with replacement (numpy; the same estimator as
    qlab.evaluate, other random draws)."""
    import numpy as np

    keys = sorted(by_day)
    s = np.array([sum(by_day[k]) for k in keys], float)
    n = np.array([len(by_day[k]) for k in keys], float)
    pick = np.random.default_rng(seed).integers(0, len(keys), size=(boot, len(keys)))
    means = np.sort(s[pick].sum(1) / n[pick].sum(1))
    return float(means[int(0.05 * boot)]), float(means[int(0.95 * boot)]), float((means <= 0).mean())


def bar(keep: dict, b=None, col: str = "ret", weeks=FOLDS) -> dict:
    """The paired gain of a filter over the base buys of `weeks`: per buy, ret if kept else 0, less ret."""
    b = base() if b is None else b
    b = b[b["week"].isin(weeks) & b[col].notna()]      # ret_look is missing on 40 buys: off both sides
    by_day: dict = {}
    by_week: dict = {}
    kept = 0
    for m, d, w, r in zip(b["mint"], b["day"], b["week"], b[col]):
        k = bool(keep.get((m, d), False))
        kept += k
        g = 0.0 if k else -float(r)
        by_day.setdefault(d, []).append(g)
        by_week.setdefault(w, []).append(g)
    flat = [x for v in by_day.values() for x in v]
    lo, hi, p0 = boot_mean(by_day)
    wk = {w: sum(v) / len(v) for w, v in sorted(by_week.items())}
    gain = sum(flat) / len(flat)
    return {"col": col, "n": len(flat), "kept": kept / len(flat), "gain": gain, "lo90": lo, "hi90": hi, "p_le0": p0,
            "folds_pos": sum(v > 0 for v in wk.values()), "folds": len(wk), "week_gain": wk,
            "clears": gain >= 2 and lo > 0 and sum(v > 0 for v in wk.values()) >= 6 and kept / len(flat) >= 0.5}


def line(r: dict) -> str:
    return (f"{r['col']}: n {r['n']}, kept {r['kept']:.1%}, gain {r['gain']:+.2f} (90% {r['lo90']:+.2f} to "
            f"{r['hi90']:+.2f}, P<=0 {r['p_le0']:.3f}), folds + {r['folds_pos']}/{r['folds']} "
            f"[{' '.join(f'{v:+.1f}' for v in r['week_gain'].values())}] -> {'CLEARS' if r['clears'] else 'no'}")


if __name__ == "__main__":
    b = base(cache=False)
    print(len(b), "eligible buys;", b["day"].nunique(), "days;", "dup (mint,day):",
          int(b.duplicated(["mint", "day"]).sum()), "dup mint:", int(b.duplicated("mint").sum()))
    print("ret_look missing:", int(b["ret_look"].isna().sum()))
    for w, g in b.groupby("week"):
        print(w, len(g), g["day"].nunique(), "days", f"ret {g['ret'].mean():+.2f} look {g['ret_look'].mean():+.2f}")
    print(f"all: ret {b['ret'].mean():+.2f}  ret_look {b['ret_look'].mean():+.2f}")
