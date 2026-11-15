"""pool-lp's market-making simulator on the rebuilt PumpSwap pools (poolmodel.py).

Rules every strategy here keeps:
- Nothing fills before g + 2 s; a decision at t fills at the pool's state at t + LATENCY_S (2 s) with our own
  impact on that state (constant product, fee aside); everything is closed by g + 898 s (the data ends at g + 900).
- A coin's pool is known only from its first recorded swap when that swap re-anchors the rebuild (swaps before the
  data starts); otherwise from the canonical start.
- Costs (qlab.costs()): each pool trade pays the audited pool-sale cost (1.33%: the 1.25/1.20% fee and its slippage),
  and the network fees in SOL of the bot's 0.07 SOL trade (fixed 0.314% of 0.07 SOL a round trip, 0.15% of 0.07
  SOL for each further transaction), so they shrink with the size.
- Our own trades move the pool: `overlay=True` replays the other swaps on the pool as our trades left it (their
  buys keep their SOL, their sales their tokens) while we hold; `overlay=False` prices each of our trades on the
  recorded pool (our earlier trade's lift forgotten: conservative, it charges our impact twice).
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

import poolmodel as pm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import qlab  # noqa: E402

LAT = qlab.LATENCY_S
T_FIRST = 2.0
T_LAST = 898.0
SLOT_END = False       # a robustness check: a fill lands after every swap of the slot its time falls in
V_SOL = 17.585         # the BOOST's virtual SOL in the effective reserve (not the LPs')


def cost_at(size_sol: float) -> dict:
    """The audited costs for a pool round trip at this size: both sides pay the pool-sale cost; the network fees are
    fixed in SOL (the bot's 0.07 SOL measured them)."""
    c = qlab.costs()
    return {"buy_pct": c["sell_amm_pct"], "sell_amm_pct": c["sell_amm_pct"], "sell_curve_pct": c["sell_curve_pct"],
            "fixed_pct": c["fixed_pct"] * qlab.SIZE_SOL / size_sol,
            "extra_sell_pct": c["extra_sell_pct"] * qlab.SIZE_SOL / size_sol}


@dataclass
class Coin:
    mint: str
    g: float
    t: np.ndarray          # swap times, s after graduation (non-decreasing)
    x: np.ndarray          # effective SOL reserve after each swap
    y: np.ndarray          # token reserve after each swap
    p: np.ndarray          # marginal price after each swap
    is_buy: np.ndarray
    agent: np.ndarray      # the buyback agent's buys
    net: np.ndarray        # the swap's SOL into (buy) or out of (sale) the pool, fee aside
    tok: np.ndarray
    lp: np.ndarray
    known_from: float      # the pool's state is known from this time
    x_pre: float
    y_pre: float
    agent_t: np.ndarray = field(default=None)
    sol: np.ndarray = field(default=None)   # the swap's SOL as reported
    slot_last: np.ndarray = field(default=None)   # the index of the last swap in each swap's slot

    def state(self, T: float, fill: bool = True):
        """(index of the last swap at or before T, x, y), or None if the pool isn't known at T."""
        if T < self.known_from:
            return None
        i = int(np.searchsorted(self.t, T, side="right")) - 1
        if i < 0:
            return -1, self.x_pre, self.y_pre
        if fill and SLOT_END and self.slot_last is not None:
            i = int(self.slot_last[i])
        return i, float(self.x[i]), float(self.y[i])


def _slot_last(slot: np.ndarray) -> np.ndarray:
    n = len(slot)
    out = np.arange(n)
    for i in range(n - 2, -1, -1):
        if slot[i] == slot[i + 1] and slot[i] >= 0:
            out[i] = out[i + 1]
    return out


def coins_of(df: pd.DataFrame, info: pd.DataFrame, min_ok: float = 0.0) -> list[Coin]:
    out = []
    ok = dict(zip(info["mint"], info["ok_share"]))
    gs = dict(zip(info["mint"], info["g"]))
    for mint, s in df.groupby("mint", sort=False, observed=True):
        if ok.get(mint, 0) < min_ok:
            continue
        t = s["t"].to_numpy(float)
        k1, y1 = s["k1"].to_numpy(float), s["y1"].to_numpy(float)
        k0, y0 = s["k0"].to_numpy(float), s["y0"].to_numpy(float)
        x1 = k1 / y1
        x0 = k0 / y0
        buy = s["is_buy"].to_numpy(bool)
        tok = s["tok"].to_numpy(float)
        net = np.where(buy, x0 * tok / np.maximum(y0 - tok, 1.0), x0 * tok / (y0 + tok))
        anch = s["anchor"].to_numpy(bool)
        known = t[0] if anch[0] else -1e9
        ag = s["agent"].to_numpy(bool) & buy
        out.append(Coin(mint, gs[mint], t, x1, y1, x1 / y1, buy, ag, net, tok, s["lp"].to_numpy(float), known,
                        float(x0[0]) if not anch[0] else math.nan, float(y0[0]) if not anch[0] else math.nan,
                        t[ag], s["sol"].to_numpy(float), _slot_last(s["slot"].to_numpy())))
    return out


# ------------------------------------------------------------------ pool math (fee aside; the costs are charged apart)

def buy_tokens(x: float, y: float, sol: float) -> float:
    return y * sol / (x + sol)


def sell_sol(x: float, y: float, tok: float) -> float:
    return x * tok / (y + tok)


def replay(c: Coin, i0: int, i1: int, xm: float, ym: float) -> tuple[float, float]:
    """The pool as our trades left it, carried through the other swaps i0+1..i1 (their buys keep their SOL, their
    sales their tokens; the LP fee grows k as recorded)."""
    for j in range(i0 + 1, i1 + 1):
        if c.is_buy[j]:
            q = c.net[j]
            ym -= ym * q / (xm + q)
            xm += q * (1 + c.lp[j])
        else:
            d = c.tok[j]
            q = xm * d / (ym + d)
            xm -= q * (1 - c.lp[j])
            ym += d
    return xm, ym


def round_trip(c: Coin, t_in: float, t_out_fn, size: float, overlay: bool = True):
    """Buy `size` SOL at t_in (fill time), sell everything at the fill time t_out_fn(entry state) gives. Returns
    (entry_px, exit_px, t_out) fee aside, or None."""
    s0 = c.state(t_in)
    if s0 is None:
        return None
    i0, x0, y0 = s0
    tok = buy_tokens(x0, y0, size)
    t_out = t_out_fn(i0, x0 + size, y0 - tok, tok)
    if t_out is None:
        return None
    t_out = min(t_out, T_LAST)
    s1 = c.state(t_out)
    i1, x1, y1 = s1
    if overlay:
        x1, y1 = replay(c, i0, i1, x0 + size, y0 - tok)
    return size / tok, sell_sol(x1, y1, tok) / tok, t_out


def net_ret(entry_px, exit_px, size, extra=0):
    return qlab.net(entry_px, exit_px, "amm", extra, cost_at(size))


def most_open(rows) -> int:
    ev = []
    for r in rows:
        ev += [(r["entry_ts"], 1), (r["exit_ts"], -1)]
    n = top = 0
    for _, step in sorted(ev, key=lambda e: (e[0], e[1])):
        n += step
        top = max(top, n)
    return top


def load(day: str, min_ok: float = 0.0) -> list[Coin]:
    df, info = pm.load_day(day)
    return coins_of(df, info, min_ok)
