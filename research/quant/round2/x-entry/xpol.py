"""x-entry: entry policies on the scan table, scored paired with today's buy (the look's own fill, k = 0) on the same
coins, and the walk-forward over the 8 ISO weeks Aug 17 - Oct 5 (each week's choice from the weeks before it only).

A policy buys at the first scan k (0 = the look) where its condition holds, up to a deadline k_h. If none does:
'buy' buys at the deadline's scan if the coin is still on its curve, 'skip' doesn't buy. A coin whose curve
completes before the policy buys is missed (0). Missed and skipped buys count 0 in the paired gain, so a skip's
"gain" is set against a same-share random skip as well (`excess`).
"""

from __future__ import annotations

import random
import statistics
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
FOLDS = ["2026-08-17", "2026-08-24", "2026-08-31", "2026-09-07", "2026-09-14", "2026-09-21", "2026-09-28",
         "2026-10-05"]
EXTRA_BUY = 0.15   # one more buy's network fee, % of the stake (costs.json extra_sell_pct)


def week_of(day: str) -> str:
    d = pd.Timestamp(day)
    return (d - pd.Timedelta(days=d.weekday())).strftime("%Y-%m-%d")


UNIS = ("elig", "look", "look:elig", "look:other")


def load(uni: str = "elig"):
    """uni: 'elig' (the certification's eligible buys: chosen by the shadow book AFTER the look, see x-audit's
    finding), 'look' (every daytime look-bought coin passing the scanner's checks: the honest universe for a
    timing change), 'look:elig' / 'look:other' (its two parts)."""
    if uni == "elig":
        ct = pd.read_parquet(CACHE / "coin_table.parquet")
        st = pd.read_parquet(CACHE / "scans.parquet")
    else:
        ct = pd.read_parquet(CACHE / "coin_table_lu.parquet")
        st = pd.read_parquet(CACHE / "scans_lu.parquet")
        if uni != "look":
            keep = set(ct.loc[ct["elig"] == (uni == "look:elig"), "ci"])
            ct = ct[ct["ci"].isin(keep)]
            st = st[st["ci"].isin(keep)]
    ct["week"] = ct["day"].map(week_of)
    k0 = st[st["k"] == 0].set_index("ci")
    ct = ct.set_index("ci")
    ct["ref"] = k0["ret"]
    ct["ref_ok"] = k0["priced"] & ~k0["missed"]
    ct["ref_ok"] = ct["ref_ok"].fillna(False).astype(bool)
    last = st.groupby("ci")["k"].max()
    ct["k_last"] = last
    # why the rows stop: the curve completed (the coin is gone) or the rule's 2 h wait / the table's 10 min ran out
    ct["p_last"] = st.groupby("ci")["p"].max()
    ct["ended_done"] = ct["g"].notna() & (ct["g"] + 1.0 <= ct["p_last"] + 5.0)
    ct = ct[ct["ref_ok"] & ct["ref"].notna()].copy()
    st = st[st["ci"].isin(ct.index)].copy()
    st["x0"] = st["ci"].map(st[st["k"] == 0].set_index("ci")["x"])
    return ct, st.reset_index(drop=True)


def run_policy(ct, st, cond: np.ndarray, k_h: int, fallback: str):
    """Per coin: (ret or 0, bought?, k bought, priced?). cond: a boolean per scan row."""
    ok = cond & (st["k"].to_numpy() <= k_h)
    sub = st.loc[ok, ["ci", "k", "ret", "missed", "priced"]]
    first = sub.groupby("ci").head(1).set_index("ci")
    out = pd.DataFrame(index=ct.index)
    out["k"] = first["k"]
    out["ret"] = first["ret"]
    out["missed"] = first["missed"]
    out["priced"] = first["priced"]
    todo = out["k"].isna()
    if fallback == "buy" and todo.any():
        kk = np.minimum(k_h, ct["k_last"])
        # the deadline's scan if the coin is still on its curve then (rows that end early because the coin
        # completed mean no deadline scan: missed)
        dead = st.set_index(["ci", "k"])
        idx = [(ci, int(kk[ci])) for ci in out.index[todo] if not (ct.at[ci, "ended_done"] and ct.at[ci, "k_last"] < k_h)]
        if idx:
            got = dead.loc[idx, ["ret", "missed", "priced"]]
            for (ci, k), r in zip(idx, got.itertuples(index=False)):
                out.at[ci, "k"], out.at[ci, "ret"], out.at[ci, "missed"], out.at[ci, "priced"] = k, r.ret, r.missed, r.priced
    out["bought"] = out["k"].notna() & ~out["missed"].fillna(False).astype(bool) & out["ret"].notna()
    out["unpriced"] = out["k"].notna() & ~out["priced"].fillna(True).astype(bool)
    out["pol"] = np.where(out["bought"], out["ret"], 0.0)
    return out


def paired(ct, pol: pd.Series, ref: pd.Series | None = None, boot: int = 2000, seed: int = 11, mask=None):
    """The mean of pol - ref a coin with a day-resampled 90% interval, by fold, without the top 1%."""
    ref = ct["ref"] if ref is None else ref
    df = pd.DataFrame({"day": ct["day"], "week": ct["week"], "d": pol - ref, "pol": pol, "ref": ref})
    if mask is not None:
        df = df[mask]
    df = df.dropna()
    by = {d: g["d"].to_numpy() for d, g in df.groupby("day")}
    keys = sorted(by)
    rng = random.Random(seed)
    means = []
    for _ in range(boot):
        pick = [by[keys[rng.randrange(len(keys))]] for _ in keys]
        f = np.concatenate(pick)
        means.append(f.mean())
    means.sort()
    hi_pol, hi_ref = df["pol"].quantile(0.99), df["ref"].quantile(0.99)
    trim = df[(df["pol"] < hi_pol) & (df["ref"] < hi_ref)]
    wk = df.groupby("week")["d"].mean()
    return {"n": len(df), "gain": df["d"].mean(), "lo": means[int(0.05 * boot)], "hi": means[int(0.95 * boot)],
            "wo_top1": trim["d"].mean(), "folds_up": int((wk > 0).sum()), "folds": len(wk),
            "by_week": {k: round(v, 2) for k, v in wk.items()}, "pol_mean": df["pol"].mean(),
            "ref_mean": df["ref"].mean()}


def excess(ct, res: pd.DataFrame) -> float:
    """The gain less what a same-share random skip would gain on the same days (skipping a random buy 'gains' its
    loss: the day's mean ref times the day's skipped share)."""
    df = pd.DataFrame({"day": ct["day"], "ref": ct["ref"], "pol": res["pol"], "b": res["bought"]})
    tot = 0.0
    for d, g in df.groupby("day"):
        skip = 1 - g["b"].mean()
        tot += (g["pol"] - g["ref"]).sum() - len(g) * skip * (-g["ref"].mean())
    return tot / len(df)


def shuffle_p(ct, res: pd.DataFrame, n: int = 2000, seed: int = 5) -> float:
    """P of a same-share random skip within each day (the bought coins' own entries kept) reaching the gain: the
    coins not bought are re-drawn at random within the day; only meaningful for policies that skip."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"day": ct["day"], "ref": ct["ref"], "pol": res["pol"], "b": res["bought"]})
    obs = (df["pol"] - df["ref"]).mean()
    groups = [(g["ref"].to_numpy(), int((~g["b"]).sum())) for _, g in df.groupby("day")]
    tot_n = len(df)
    hits = 0
    for _ in range(n):
        s = 0.0
        for ref, m in groups:
            if m:
                s += -ref[rng.choice(len(ref), m, replace=False)].sum()
        if s / tot_n >= obs:
            hits += 1
    return (hits + 1) / (n + 1)


def walk_forward(ct, results: dict[str, pd.DataFrame], score: str = "mean"):
    """results: variant -> run_policy output. Each fold picks the variant with the best mean paired gain on every
    earlier week (from Aug 10), then plays it. Returns (stitched per-coin pol, the picks)."""
    pol = pd.Series(np.nan, index=ct.index)
    bought = pd.Series(False, index=ct.index)
    picks = {}
    ref = ct["ref"]
    for w in FOLDS:
        tr = ct["week"] < w
        te = ct["week"] == w
        best, bs = None, -np.inf
        for name, r in results.items():
            d = (r["pol"] - ref)[tr]
            if score == "mean":
                s = d.mean()
            elif score == "excess":
                s = excess(ct[tr], r[tr])
            else:
                s = 0.5 * (d.mean() + d[(r["pol"][tr] < r["pol"][tr].quantile(0.99))].mean())
            if s > bs:
                best, bs = name, s
        picks[w] = (best, round(bs, 2))
        pol[te] = results[best]["pol"][te]
        bought[te] = results[best]["bought"][te]
    return pol, bought, picks


def oos_mask(ct):
    return ct["week"].isin(FOLDS)


def fmt(name: str, p: dict, extra: str = "") -> str:
    return (f"{name}: {p['n']} buys, paired gain {p['gain']:+.2f} pts/buy (90% {p['lo']:+.2f} to {p['hi']:+.2f}), "
            f"without the top 1% {p['wo_top1']:+.2f}, folds up {p['folds_up']}/{p['folds']}, policy {p['pol_mean']:+.2f}"
            f" vs today {p['ref_mean']:+.2f}{extra}")
