"""The luck check for the walk-forward screen: the same search (every feature, every candidate, chosen on earlier
weeks) on outcomes shuffled among the same day's buys. How big a walk-forward gain does the best of ~76 features
show when no feature means anything?

  python null.py singles N        the single-feature screen, N shuffles
  python null.py rule NAME N      one fixed rule from finalists.FROZEN refit nowhere: its gain on shuffles
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import study as S  # noqa: E402


def shuffled(df, rng):
    d = df.copy()
    perm = np.arange(len(d))
    for _, ii in d.groupby("day").indices.items():
        perm[ii] = rng.permutation(ii)
    for c in ("ret", "y_clip", "grad", "jackpot"):
        d[c] = df[c].to_numpy()[perm]
    return d


def singles(n: int):
    df = S.load()
    t = time.time()
    real = S.wf_singles(df)
    print(f"one pass {time.time() - t:.0f} s; real best gain {real['gain'].max():+.2f} ({real.iloc[real['gain'].idxmax()]['feature']}), "
          f"top-5 mean {real['gain'].nlargest(5).mean():+.2f}", flush=True)
    rng = np.random.default_rng(11)
    best, top5 = [], []
    for i in range(n):
        r = S.wf_singles(shuffled(df, rng))
        best.append(r["gain"].max())
        top5.append(r["gain"].nlargest(5).mean())
        print(i, round(best[-1], 2), round(top5[-1], 2), r.iloc[r["gain"].idxmax()]["feature"], flush=True)
    best, top5 = np.array(best), np.array(top5)
    print(f"null best gain: mean {best.mean():+.2f}, p90 {np.quantile(best, .9):+.2f}, p95 {np.quantile(best, .95):+.2f}")
    print(f"share of shuffles whose best >= the real best: {(best >= real['gain'].max()).mean():.3f}; "
          f"top-5 mean >= real: {(top5 >= real['gain'].nlargest(5).mean()).mean():.3f}")


def split(n: int, k: int = 10):
    """The split screen (chosen on Aug 10-23, checked on Aug 24 - Sep 13): the check weeks' mean gain of the top-k
    features by their screen-weeks gain, real against shuffles."""
    df = S.load()
    real = S.split_screen(df)
    stat = real.head(k)["test_gain"].mean()
    top1 = real.iloc[0]["test_gain"]
    print(f"real: top-{k} by screen gain average check gain {stat:+.2f}; top-1 {top1:+.2f} ({real.iloc[0]['feature']})")
    rng = np.random.default_rng(23)
    null, null1 = [], []
    for i in range(n):
        r = S.split_screen(shuffled(df, rng))
        null.append(r.head(k)["test_gain"].mean())
        null1.append(r.iloc[0]["test_gain"])
        print(i, round(null[-1], 2), round(null1[-1], 2), flush=True)
    null, null1 = np.array(null), np.array(null1)
    print(f"null top-{k} check gain: mean {null.mean():+.2f}, p95 {np.quantile(null, .95):+.2f}; share >= real "
          f"{(null >= stat).mean():.3f}; top-1 share >= real {(null1 >= top1).mean():.3f}")


SHORTLIST = [("nsell_60", "<"), ("n_60", "<"), ("since_sell_s", ">"), ("net_30", "<"), ("accel_60", "<"),
             ("sellsol_10", "<"), ("maxdd_after85", ">"), ("look_wait_s", ">"), ("n_300", ">"), ("climb_75_85_s", "<")]


def pairs(n: int):
    """The pair search's walk-forward on shuffles (the same shortlist: its own choice, made on the real outcomes,
    isn't redone here, so this understates the luck)."""
    df = S.load()
    real = S.wf_pairs(df, SHORTLIST)
    print(f"real best pair gain {real['gain'].max():+.2f} ({real.iloc[0]['pair']}), top-5 {real['gain'].nlargest(5).mean():+.2f}",
          flush=True)
    rng = np.random.default_rng(31)
    best, top5 = [], []
    for i in range(n):
        r = S.wf_pairs(shuffled(df, rng), SHORTLIST)
        best.append(r["gain"].max())
        top5.append(r["gain"].nlargest(5).mean())
        print(i, round(best[-1], 2), round(top5[-1], 2), r.iloc[0]["pair"], flush=True)
    best, top5 = np.array(best), np.array(top5)
    print(f"null best pair gain: mean {best.mean():+.2f}, p95 {np.quantile(best, .95):+.2f}; share >= real "
          f"{(best >= real['gain'].max()).mean():.3f}; top-5 share >= real {(top5 >= real['gain'].nlargest(5).mean()).mean():.3f}")


if __name__ == "__main__":
    if sys.argv[1] == "pairs":
        pairs(int(sys.argv[2]))
    if sys.argv[1] == "singles":
        singles(int(sys.argv[2]))
    elif sys.argv[1] == "split":
        split(int(sys.argv[2]))
