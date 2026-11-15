"""pool-lp's PumpSwap pool model: each graduated coin's constant-product pool rebuilt swap by swap from qlab.pools().

The pool at migration (research/margin_study.py, measured on 50 tapes; checked again here on every coin):
84.990361 effective SOL (real + pump.fun's 17.585 virtual BOOST SOL) against the 206.9M tokens kept off the curve.
- The token reserve is exact: each swap's tokens in or out.
- The SOL reserve is k / y; k grows only by the LP's share of each swap's fee: k' = k (1 + lp * dy / y).
- The fee tier follows the market cap (effective SOL / tokens x the mint supply; the agent's tokens are burned, so the
  supply falls at each of its buys): pump.fun's tiers for canonical SOL pools (memebot/risk/costs.py
  PUMPSWAP_FEE_TIERS_SOL, margin_study.TIERS for the LP's part): under 420 SOL lp 0.02% + protocol 0.93% + creator
  0.30% = 1.25%; 420-1470 lp 0.20% + 0.05% + 0.95% = 1.20%; 1470-2460 1.15%; ...
- pump.fun's buyback agent: the coin's wallet with 8+ buys and no sales whose buys add to ~17.585 SOL (its buys burn
  the mint supply, which is how a live bot sees each one as it lands; the label here stands in for that signal).
- Breaks: where three swaps in a row aren't explained (a swap missing from the data, or swaps before the data
  starts), the state is re-anchored on the first of them (same k, the token reserve that explains that swap).

The check: each swap's reported SOL against the rebuilt pool's (pump.fun reports a buy's SOL with or without the fee;
a sale's SOL less the fee, or gross). `err` is the closer of the two readings.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import qlab  # noqa: E402

CACHE = HERE / "cache"
X0, Y0 = 84.990361, 206.9e6
SUPPLY0 = 1e9
AGENT_SOL = 17.5845
# (market cap from, lp, total) in fractions: pump.fun's tiers (memebot/risk/costs.py; margin_study.TIERS for the LP)
TIER_FROM = np.array([0.0, 420.0, 1470.0, 2460.0, 3440.0, 4420.0, 9820.0])
TIER_LP = np.array([2, 20, 20, 20, 20, 20, 20]) / 1e4
TIER_FEE = np.array([125, 120, 115, 110, 105, 100, 95]) / 1e4
TH = 0.004          # a swap the pool explains: within 0.4% of one of its two fee readings
PERSIST = 3         # three unexplained swaps in a row: a break


def tier_of(mcap):
    i = np.clip(np.searchsorted(TIER_FROM, mcap, side="right") - 1, 0, len(TIER_FROM) - 1)
    return TIER_LP[i], TIER_FEE[i]


def label_agent(sw: pd.DataFrame) -> np.ndarray:
    """The buyback agent's swaps: the wallet with 8+ buys, no sales and ~17.585 SOL in all (the closest)."""
    w = sw.groupby("wallet").agg(nb=("is_buy", "sum"), n=("is_buy", "size"), sol=("sol", "sum"))
    c = w[(w.nb >= 8) & (w.nb == w.n) & ((w.sol - AGENT_SOL).abs() < 1.5)]
    if c.empty:
        return np.zeros(len(sw), bool)
    best = (c.sol - AGENT_SOL).abs().idxmin()
    return (sw["wallet"] == best).to_numpy()


def label_agent_wid(sw: pd.DataFrame) -> np.ndarray:
    """The buyback agent's swaps, wallet ids only (extract.raw_day's wid): every wallet of the coin that buys like
    it, with no sales: 5+ buys of 0.3-1.0 SOL on average ~9-15 s apart (median gap), the first by g+400 s. A union:
    the agent sometimes changes wallets halfway through its ~30 buys (one wallet's 12 buys to g+129 s, another's 16
    from g+152 s), and an agent that stops early is kept too (its buys are what a live bot sees burn). A label
    that only took the wallet whose buys add to its 17.585 SOL would drop exactly those coins."""
    out = np.zeros(len(sw), bool)
    for w, s in sw.groupby("wid", sort=False):
        if len(s) < 5 or not s["is_buy"].all():
            continue
        avg = s["sol"].mean()
        gap = np.median(np.diff(s["t"].to_numpy()))
        if 0.3 <= avg <= 1.0 and 9.0 <= gap <= 15.0 and s["t"].iloc[0] <= 400.0:
            out[s.index.to_numpy()] = True
    return out


def _segment(tok, buy, burn, sol, y_s, k_s, s_s):
    """The vectorized rebuild from a known state (y_s, k_s, supply s_s) before the first swap given."""
    n = len(tok)
    dy = np.where(buy, -tok, tok)
    y1 = y_s + np.cumsum(dy)
    y0 = np.concatenate([[y_s], y1[:-1]])
    ok = y1 > 1e6
    y0, y1 = np.maximum(y0, 1e6), np.maximum(y1, 1e6)
    supply0 = s_s - np.concatenate([[0.0], np.cumsum(burn)[:-1]])
    lp = np.full(n, TIER_LP[0])
    for _ in range(3):
        k1 = k_s * np.cumprod(1 + lp * tok / y0)
        k0 = np.concatenate([[k_s], k1[:-1]])
        lp_new, fee = tier_of(k0 / y0 ** 2 * supply0)
        if np.array_equal(lp_new, lp):
            break
        lp = lp_new
    x0 = k0 / y0
    net_buy = x0 * tok / np.maximum(y0 - tok, 1.0)
    gross_sell = x0 * tok / (y0 + tok)
    e_buy = np.minimum(np.abs(sol / net_buy - 1), np.abs(sol / (net_buy * (1 + fee)) - 1))
    e_sell = np.minimum(np.abs(sol / (gross_sell * (1 - fee)) - 1), np.abs(sol / gross_sell - 1))
    err = np.where(buy, e_buy, e_sell)
    err[~ok] = 9.9
    return [y0, k0, y1, k1, fee, lp, supply0, err]


def _y_from(sol, tok, is_buy, k, fee):
    """The token reserve before a swap that explains it on the curve x y = k: one per fee reading."""
    if is_buy:
        return [(tok + np.sqrt(tok * tok + 4 * k * tok / q)) / 2 for q in (sol, sol / (1 + fee))]
    return [(-tok + np.sqrt(tok * tok + 4 * k * tok / q)) / 2 for q in (sol / (1 - fee), sol)]


def rebuild(sw: pd.DataFrame, max_anchors: int = 400) -> tuple[pd.DataFrame, int]:
    """One coin's swaps (sorted: t, slot, ix, is_buy, sol, tok, agent, wid) -> the pool before and after each one,
    and how many times it re-anchored."""
    n = len(sw)
    tok = sw["tok"].to_numpy(float)
    buy = sw["is_buy"].to_numpy(bool)
    sol = sw["sol"].to_numpy(float)
    agent = sw["agent"].to_numpy(bool)
    burn = np.where(agent & buy, tok, 0.0)
    cols = [np.empty(n) for _ in range(8)]
    anchor = np.zeros(n, bool)
    i, y_s, k_s, s_s, anchors = 0, Y0, X0 * Y0, SUPPLY0, 0
    while i < n:
        seg = _segment(tok[i:], buy[i:], burn[i:], sol[i:], y_s, k_s, s_s)
        bad = seg[7] > TH
        js = np.array([], int)
        if len(bad) >= PERSIST:
            js = np.flatnonzero(np.convolve(bad.astype(int), np.ones(PERSIST, int), "valid") == PERSIST)
        if anchors:                                  # the anchor swap itself is explained; look past it
            js = js[js > 0]
        if not len(js) or anchors >= max_anchors:
            for c, v in zip(cols, seg):
                c[i:] = v
            break
        j = int(js[0])
        for c, v in zip(cols, seg):
            c[i:i + j] = v[:j]
        jj = i + j
        k_a, s_a, fee_a = seg[1][j], seg[6][j], seg[4][j]
        best = None
        for yc in _y_from(sol[jj], tok[jj], buy[jj], k_a, fee_a):
            m = min(n, jj + 8)
            sc = float(np.median(_segment(tok[jj:m], buy[jj:m], burn[jj:m], sol[jj:m], yc, k_a, s_a)[7]))
            if best is None or sc < best[0]:
                best = (sc, yc)
        i, y_s, k_s, s_s = jj, best[1], k_a, s_a
        anchor[jj] = True
        anchors += 1
    y0, k0, y1, k1, fee, lp, supply0, err = cols
    # in slot order the block-time stamps can step back a fraction of a second: kept non-decreasing
    out = pd.DataFrame({"t": np.maximum.accumulate(sw["t"].to_numpy(float)), "slot": sw["slot"].to_numpy(np.int64),
                        "ix": sw["ix"].to_numpy(np.int32), "is_buy": buy, "sol": sol, "tok": tok,
                        "agent": agent, "wid": sw["wid"].to_numpy(np.int32), "y0": y0, "k0": k0, "y1": y1,
                        "k1": k1, "fee": fee, "lp": lp, "supply0": supply0, "err": err.astype(np.float32),
                        "anchor": anchor})
    return out, anchors


def rebuild_day(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A day's raw swaps (extract.raw_day) -> (the rebuilt swaps, one row a coin: g, swaps, anchors, err median)."""
    parts, info = [], []
    for mint, sw in raw.groupby("mint", sort=False, observed=True):
        sw = sw.reset_index(drop=True)
        if not sw["agent"].any():          # no wallet with the agent's whole budget: one that changed wallets or
            sw["agent"] = label_agent_wid(sw)  # stopped early (or a copycat): every agent-like wallet
        r, a = rebuild(sw)
        r.insert(0, "mint", mint)
        parts.append(r)
        info.append({"mint": mint, "g": float(sw["g"].iloc[0]), "n": len(sw), "anchors": a,
                     "err_med": float(np.median(r["err"])), "ok_share": float((r["err"] <= TH).mean()),
                     "agent_n": int(r["agent"].sum())})
    df = pd.concat(parts, ignore_index=True)
    df["mint"] = df["mint"].astype("category")
    return df, pd.DataFrame(info)


def load_day(day: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The day's rebuilt pools, cached (cache/pool_<day>.parquet, cache/info_<day>.parquet)."""
    pp, ip = CACHE / f"pool_{day}.parquet", CACHE / f"info_{day}.parquet"
    if pp.exists() and ip.exists():
        return pd.read_parquet(pp), pd.read_parquet(ip)
    import extract

    df, info = rebuild_day(extract.cached_raw(day))
    df.to_parquet(pp.with_suffix(".tmp"), index=False)
    pp.with_suffix(".tmp").rename(pp)
    info.to_parquet(ip.with_suffix(".tmp"), index=False)
    ip.with_suffix(".tmp").rename(ip)
    return df, info


def price_after(df: pd.DataFrame) -> np.ndarray:
    """The marginal price (SOL a token, fee aside) after each swap."""
    return df["k1"].to_numpy() / df["y1"].to_numpy() ** 2


if __name__ == "__main__":
    for d in sys.argv[1:] or qlab.days("discovery"):
        t = time.time()
        df, info = load_day(d)
        print(d, len(df), len(info), f"err median {df['err'].median():.6f}, explained {(df['err'] <= TH).mean():.4f},"
              f" anchors/coin median {info['anchors'].median():.0f} p90 {info['anchors'].quantile(.9):.0f},"
              f" {time.time() - t:.0f}s", flush=True)
