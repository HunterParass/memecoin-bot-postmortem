"""x-entry: sizing today's buys by a per-buy forecast, scored in stakes and in log-wealth over the stitched 8 weeks.

A size s is in stakes of 0.07 SOL (s = 1 is today). The bot's limit caps s at 1; a bigger size is shown with its own
impact charged: about 0.2 points of round trip per 0.1 SOL over 0.07 SOL (late-curve's size stress; the curve's
impact is about size/60 SOL in % a side). Every number is paired with s = 1 on the same buys.

The wallet: 10 SOL at the start (the paper wallet), today's stake 0.07 SOL = 0.7% of it. Stakes are taken as a
fraction of the wallet at the buy (compounding), positions overlap as they did (the eligible set ignores the 2 slots,
as the baseline does), and each sale lands at its exit time.
"""

from __future__ import annotations

import math
import random

import numpy as np
import pandas as pd

BASE_F = 0.007        # 0.07 SOL of a 10 SOL wallet
W0 = 10.0
IMPACT_PER_STAKE = 0.2 * 0.07 / 0.1   # points of round trip per extra stake of 0.07 SOL


def impact(s: np.ndarray) -> np.ndarray:
    return IMPACT_PER_STAKE * np.maximum(0.0, s - 1.0)


def stakes(r: np.ndarray, s: np.ndarray) -> np.ndarray:
    """P&L per buy in stakes (s * (r - impact) / 100)."""
    return s * (r - impact(s)) / 100.0


def wallet(entry_ts, exit_ts, r, s, base_f: float = BASE_F, w0: float = W0):
    """Compounding wallet: each buy stakes s * base_f of the wallet's value at its entry; the P&L lands at its exit.
    Returns (log growth over the run, max drawdown % of the wallet, the low, the end)."""
    ev = []
    for i in range(len(r)):
        if s[i] <= 0:
            continue
        ev.append((entry_ts[i], 0, i))
        ev.append((exit_ts[i], 1, i))
    ev.sort()
    cash = w0
    held = {}
    peak = w0
    mdd = 0.0
    for t, kind, i in ev:
        if kind == 0:
            eq = cash + sum(held.values())
            amt = s[i] * base_f * eq
            cash -= amt
            held[i] = amt
        else:
            amt = held.pop(i)
            cash += amt * (1 + (r[i] - impact(np.array([s[i]]))[0]) / 100.0)
            eq = cash + sum(held.values())
            peak = max(peak, eq)
            mdd = max(mdd, 1 - eq / peak)
    end = cash + sum(held.values())
    return {"log_growth": math.log(end / w0), "mdd_pct": 100 * mdd, "end": end}


def stake_drawdown(day, entry_ts, pnl):
    """The largest fall of the cumulative stakes P&L (in stakes), buys in entry order."""
    o = np.argsort(entry_ts)
    cum = np.cumsum(pnl[o])
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    return float((peak - cum).max())


def summary(df: pd.DataFrame, s: np.ndarray, boot: int = 2000, seed: int = 3) -> dict:
    """df: day, week, ret, entry_ts, exit_ts (one buy a row); s: the sizes."""
    r = df["ret"].to_numpy(float)
    pnl = stakes(r, s)
    base = stakes(r, np.ones_like(s))
    d = pnl - base
    days = df["day"].to_numpy()
    by = {}
    for i, k in enumerate(days):
        by.setdefault(k, []).append(i)
    keys = sorted(by)
    rng = random.Random(seed)
    means = []
    for _ in range(boot):
        idx = np.concatenate([by[keys[rng.randrange(len(keys))]] for _ in keys])
        means.append(100 * d[idx].mean())
    means.sort()
    wk = pd.Series(d, index=df.index).groupby(df["week"]).mean() * 100
    top = r >= np.quantile(r, 0.99)
    w = wallet(df["entry_ts"].to_numpy(float), df["exit_ts"].to_numpy(float), r, s)
    w1 = wallet(df["entry_ts"].to_numpy(float), df["exit_ts"].to_numpy(float), r, np.ones_like(s))
    return {"n": len(r), "mean_size": float(s.mean()), "gain": 100 * d.mean(), "lo": means[int(0.05 * boot)],
            "hi": means[int(0.95 * boot)], "wo_top1": 100 * d[~top].mean(), "folds_up": int((wk > 0).sum()),
            "folds": len(wk), "by_week": {k: round(v, 2) for k, v in wk.items()},
            "per_stake": 100 * pnl.sum() / max(1e-9, (s * 1.0).sum()), "base_per_stake": 100 * base.sum() / len(s),
            "stakes": pnl.sum(), "base_stakes": base.sum(),
            "dd_stakes": stake_drawdown(days, df["entry_ts"].to_numpy(float), pnl),
            "base_dd_stakes": stake_drawdown(days, df["entry_ts"].to_numpy(float), base),
            "log_growth": w["log_growth"], "mdd_pct": w["mdd_pct"], "base_log_growth": w1["log_growth"],
            "base_mdd_pct": w1["mdd_pct"]}


def shuffle_p(df: pd.DataFrame, s: np.ndarray, n: int = 2000, seed: int = 9) -> float:
    """P that the same sizes shuffled at random within each day gain as much (a random sizing with the same sizes:
    smaller stakes 'gain' on a losing rule by themselves)."""
    rng = np.random.default_rng(seed)
    r = df["ret"].to_numpy(float)
    obs = (stakes(r, s) - stakes(r, np.ones_like(s))).mean()
    groups = [np.flatnonzero(df["day"].to_numpy() == d) for d in sorted(df["day"].unique())]
    hits = 0
    for _ in range(n):
        s2 = s.copy()
        for g in groups:
            s2[g] = s[g][rng.permutation(len(g))]
        if (stakes(r, s2) - stakes(r, np.ones_like(s))).mean() >= obs:
            hits += 1
    return (hits + 1) / (n + 1)


def fmt(name: str, m: dict, p: float | None = None) -> str:
    return (f"{name}: {m['n']} buys, mean size {m['mean_size']:.2f}, gain {m['gain']:+.2f} pts/buy (90% "
            f"{m['lo']:+.2f} to {m['hi']:+.2f}), without the top 1% {m['wo_top1']:+.2f}, folds up {m['folds_up']}/"
            f"{m['folds']}, per stake {m['per_stake']:+.2f}% vs {m['base_per_stake']:+.2f}%, stakes {m['stakes']:+.1f} vs "
            f"{m['base_stakes']:+.1f}, drawdown {m['dd_stakes']:.1f} vs {m['base_dd_stakes']:.1f} stakes, log-growth "
            f"{m['log_growth']:+.4f} vs {m['base_log_growth']:+.4f}, wallet drawdown {m['mdd_pct']:.1f}% vs "
            f"{m['base_mdd_pct']:.1f}%" + (f", random-size p {p:.4f}" if p is not None else ""))
