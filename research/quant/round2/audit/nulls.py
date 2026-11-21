"""The checks the bar leaves out (AUDIT.md finding 1): a filter's gain over a random skip of the same share, and a
within-day keep-shuffle p for a fixed keep set. The full selection-procedure nulls live in each candidate's script."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bar  # noqa: E402


def excess(keep: dict, b=None, col: str = "ret", weeks=bar.FOLDS, perms: int = 2000, seed: int = 3) -> dict:
    """Per buy: (kept ? ret : 0) - q_day * ret, q_day the day's kept share (what a random skip of the same share
    earns on that day comes off); its 90% interval resampling days; and a permutation p: the keep flags shuffled
    within each day, the share of shuffles whose paired gain reaches the filter's."""
    b = bar.base() if b is None else b
    b = b[b["week"].isin(weeks) & b[col].notna()]
    k = np.array([bool(keep.get((m, d), False)) for m, d in zip(b["mint"], b["day"])], float)
    r = b[col].to_numpy(float)
    groups: dict = {}
    for i, d in enumerate(b["day"].to_numpy()):
        groups.setdefault(d, []).append(i)
    groups = {d: np.array(ix) for d, ix in groups.items()}
    ex = np.zeros(len(r))
    by_day = {}
    for d, ix in groups.items():
        ex[ix] = k[ix] * r[ix] - k[ix].mean() * r[ix]
        by_day[d] = list(ex[ix])
    lo, hi, p0 = bar.boot_mean(by_day)
    gain = float((k * r - r).mean())
    rng = np.random.default_rng(seed)
    kk = k.copy()
    null = np.empty(perms)
    for j in range(perms):
        for ix in groups.values():
            kk[ix] = rng.permutation(k[ix])
        null[j] = (kk * r - r).mean()
    return {"col": col, "gain": gain, "excess": float(ex.mean()), "ex_lo90": lo, "ex_hi90": hi, "ex_p_le0": p0,
            "perm_p": float((null >= gain - 1e-12).mean()), "null_mean": float(null.mean()), "kept": float(k.mean())}


def lift(keep: dict, b=None, col: str = "ret", weeks=bar.FOLDS, perms: int = 1000, seed: int = 5,
         boot: int = 2000) -> dict:
    """The AMENDED bar (FILTER_ROUND2.md, 16:40): lift = the kept buys' mean minus all buys' mean, stitched over the
    folds; per fold; its 90% interval resampling whole days (the ratio of the resampled sums); a within-day keep
    shuffle p for this fixed keep set (the selection is NOT re-run here: a lower bound on the real null's p)."""
    b = bar.base() if b is None else b
    b = b[b["week"].isin(weeks) & b[col].notna()]
    k = np.array([bool(keep.get((m, d), False)) for m, d in zip(b["mint"], b["day"])], float)
    r = b[col].to_numpy(float)
    days = b["day"].to_numpy()
    keys = sorted(set(days))
    di = {d: i for i, d in enumerate(keys)}
    idx = np.array([di[d] for d in days])
    s_kr = np.bincount(idx, k * r, len(keys))
    s_k = np.bincount(idx, k, len(keys))
    s_r = np.bincount(idx, r, len(keys))
    s_n = np.bincount(idx, None, len(keys)).astype(float)
    pick = np.random.default_rng(7).integers(0, len(keys), size=(boot, len(keys)))
    lb = np.sort(s_kr[pick].sum(1) / np.maximum(s_k[pick].sum(1), 1) - s_r[pick].sum(1) / s_n[pick].sum(1))
    lv = float((k * r).sum() / max(k.sum(), 1) - r.mean())
    wk = {}
    for w in sorted(set(b["week"])):
        m = (b["week"] == w).to_numpy()
        wk[w] = float((k[m] * r[m]).sum() / max(k[m].sum(), 1) - r[m].mean()) if k[m].sum() else float("nan")
    groups = [np.nonzero(idx == i)[0] for i in range(len(keys))]
    rng = np.random.default_rng(seed)
    kk = k.copy()
    hit = 0
    for _ in range(perms):
        for ix in groups:
            kk[ix] = rng.permutation(k[ix])
        hit += (kk * r).sum() / max(kk.sum(), 1) - r.mean() >= lv - 1e-12
    pos = sum(v > 0 for v in wk.values())
    return {"col": col, "n": len(r), "kept": float(k.mean()), "kept_mean": float((k * r).sum() / max(k.sum(), 1)),
            "all_mean": float(r.mean()), "lift": lv, "lo90": float(lb[int(.05 * boot)]),
            "hi90": float(lb[int(.95 * boot)]), "folds_pos": pos, "folds": len(wk), "week_lift": wk,
            "perm_p": hit / perms,
            "clears_ex_null": lv >= 2 and lb[int(.05 * boot)] > 0 and pos >= 6 and k.mean() >= 0.5}


def lline(r: dict) -> str:
    return (f"{r['col']}: n {r['n']}, kept {r['kept']:.1%} (mean {r['kept_mean']:+.2f} vs all {r['all_mean']:+.2f}),"
            f" LIFT {r['lift']:+.2f} (90% {r['lo90']:+.2f} to {r['hi90']:+.2f}), folds + {r['folds_pos']}/"
            f"{r['folds']} [{' '.join(f'{v:+.1f}' for v in r['week_lift'].values())}], fixed-keep shuffle p "
            f"{r['perm_p']:.3f} -> {'clears (before the selection null)' if r['clears_ex_null'] else 'no'}")


def xline(r: dict) -> str:
    return (f"{r['col']}: gain {r['gain']:+.2f}, a same-share random skip {r['null_mean']:+.2f}, excess "
            f"{r['excess']:+.2f} (90% {r['ex_lo90']:+.2f} to {r['ex_hi90']:+.2f}), keep-shuffle p {r['perm_p']:.3f}")


def round1(perms: int = 1000):
    """Round 1's frozen survivors (thresholds from round 1) on the 8 folds: what a round-2 candidate starts from."""
    import pandas as pd

    b = bar.base()
    f = pd.read_parquet(HERE / "cache" / "feats.parquet")
    x = b.merge(f, on=["mint", "day"])
    rules = {"quiet_frenzy": ~((x.buy60 > 0.70) | (x.n60 < 30)), "quiet5": ~(x.nsell5 < 0.5),
             "quiet10": ~(x.nsell10 < 0.5)}
    for name, m in rules.items():
        keep = {(a, d): bool(v) for a, d, v in zip(x.mint, x.day, m.fillna(True))}
        for col in ("ret", "ret_look"):
            print(name, bar.line(bar.bar(keep, b, col)))
            print(name, xline(excess(keep, b, col, perms=perms)))
            print(name, lline(lift(keep, b, col, perms=perms)), flush=True)


if __name__ == "__main__":
    round1()
