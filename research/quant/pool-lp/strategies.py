"""pool-lp's strategy families on mm.Coin pools. Each returns trade rows: mint, day, entry_ts, exit_ts (absolute),
ret (net %, one stake), size (stakes: 1), plus a few diagnostics."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

import mm
import qlab


def _rollmax(t: np.ndarray, p: np.ndarray, w: float) -> np.ndarray:
    """The highest price over (t - w, t], swap by swap."""
    idx = pd.to_datetime(t, unit="s")
    return pd.Series(p, index=idx).rolling(f"{int(w * 1000)}ms").max().to_numpy()


def dip_buy(coins, day, d=0.10, w=10.0, m_exit=1, size=0.07, t_max=300.0, agent_recent=20.0, timeout=40.0,
            target=None, overlay=True, max_trades=99):
    """Buy the dips other sellers make while the agent is buying, sell into its next buys.

    Trigger: a swap that leaves the price d or more under its high of the last w seconds, at most t_max after the
    graduation, with the agent's last buy at most agent_recent seconds before (it is still buying). Entry: that swap's
    time + 2 s. Exit: decided at the m_exit-th agent buy after the entry fill (or `target` reached, checked swap by
    swap, or `timeout` after the entry), filled 2 s later."""
    rows = []
    for c in coins:
        if len(c.t) < 10 or not len(c.agent_t):
            continue
        rm = _rollmax(c.t, c.p, w)
        trig = np.flatnonzero((c.p <= (1 - d) * rm) & (c.t >= mm.T_FIRST - mm.LAT) & (c.t <= t_max))
        if not len(trig):
            continue
        free_at, n = -1.0, 0
        for i in trig:
            ti = c.t[i]
            if ti < free_at:
                continue
            k = np.searchsorted(c.agent_t, ti, side="right")
            if k == 0 or ti - c.agent_t[k - 1] > agent_recent:
                continue
            t_in = ti + mm.LAT

            def out_fn(i0, xm, ym, tok, c=c, t_in=t_in):
                ka = np.searchsorted(c.agent_t, t_in, side="right")
                t_dec = t_in + timeout
                if ka + m_exit - 1 < len(c.agent_t):
                    t_dec = min(t_dec, c.agent_t[ka + m_exit - 1])
                if target is not None:
                    j1 = np.searchsorted(c.t, t_dec, side="right")
                    hit = np.flatnonzero(c.p[i0 + 1:j1] >= c.p[max(i0, 0)] * (1 + target))
                    if len(hit):
                        t_dec = c.t[i0 + 1 + hit[0]]
                return t_dec + mm.LAT

            r = mm.round_trip(c, t_in, out_fn, size, overlay)
            if r is None:
                continue
            e, x, t_out = r
            j60 = np.searchsorted(c.t, ti - 60, side="right")
            j10 = np.searchsorted(c.t, ti - 10, side="right")
            rows.append({"mint": c.mint, "day": day, "entry_ts": c.g + t_in, "exit_ts": c.g + t_out,
                         "ret": mm.net_ret(e, x, size), "size": 1.0, "t_in": t_in, "dip": c.p[i] / rm[i] - 1,
                         "p_rel": c.p[i] / (mm.pm.X0 / mm.pm.Y0), "n_agent": int(k),
                         "trig_sol": float(c.net[i]) * (1 if not c.is_buy[i] else -1),
                         "hi60": float(c.p[j60:i + 1].max() / c.p[i]),
                         "sold10": float(c.net[j10:i + 1][~c.is_buy[j10:i + 1]].sum()),
                         "bought10": float(c.net[j10:i + 1][c.is_buy[j10:i + 1]].sum()),
                         "x_now": float(c.x[i]), "hold": t_out - t_in})
            free_at = t_out
            n += 1
            if n >= max_trades:
                break
    return rows


def agent_ride(coins, day, x_max=50.0, n_left=8, m_exit=99, quiet=25.0, size=0.07, t_max=420.0, overlay=True,
               target=None, stop=None):
    """Ride the agent in a thin pool. The agent buys ~0.59 SOL every ~11.8 s whatever the price, so in a pool with
    little SOL left (the coin has crashed) each of its buys lifts the price ~2 x 0.59 / x. Trigger: the first agent
    buy (seen as it lands: its burn) that leaves the pool's effective SOL at or under x_max with at least n_left of the
    agent's ~30 buys still to come (counted from its buys so far), t <= t_max. Entry: 2 s later. Exit: decided at the
    m_exit-th agent buy after the entry, or once the agent has been quiet for `quiet` s (it has finished), or at
    `target` / `stop` (checked swap by swap on the price), filled 2 s later. One trade a coin."""
    rows = []
    for c in coins:
        if len(c.agent_t) < 8:
            continue
        ai = np.flatnonzero(c.agent)
        for k, i in enumerate(ai):
            ti = c.t[i]
            if ti > t_max:
                break
            if ti < mm.T_FIRST - mm.LAT or c.x[i] > x_max or 30 - (k + 1) < n_left:
                continue
            t_in = ti + mm.LAT

            def out_fn(i0, xm, ym, tok, c=c, t_in=t_in):
                ka = np.searchsorted(c.agent_t, t_in, side="right")
                # the agent's buys after the entry, until a gap longer than `quiet`
                prev, t_dec = t_in, None
                for n, ta in enumerate(c.agent_t[ka:], 1):
                    if ta - prev > quiet:
                        t_dec = prev + quiet
                        break
                    prev = ta
                    if n >= m_exit:
                        t_dec = ta
                        break
                if t_dec is None:
                    t_dec = prev + quiet
                if target is not None or stop is not None:
                    j1 = np.searchsorted(c.t, t_dec, side="right")
                    seg = c.p[i0 + 1:j1] / c.p[max(i0, 0)]
                    hit = np.zeros(len(seg), bool)
                    if target is not None:
                        hit |= seg >= 1 + target
                    if stop is not None:
                        hit |= seg <= 1 - stop
                    h = np.flatnonzero(hit)
                    if len(h):
                        t_dec = c.t[i0 + 1 + h[0]]
                return t_dec + mm.LAT

            r = mm.round_trip(c, t_in, out_fn, size, overlay)
            if r is None:
                break
            e, x, t_out = r
            rows.append({"mint": c.mint, "day": day, "entry_ts": c.g + t_in, "exit_ts": c.g + t_out,
                         "ret": mm.net_ret(e, x, size), "size": 1.0, "t_in": t_in, "x_in": float(c.x[i]),
                         "n_agent": k + 1, "hold": t_out - t_in})
            break
    return rows


def agent_scalp(coins, day, x_max=23.0, early=2.0, size=0.07, overlay=True, min_seen=3, wait=6.0,
                max_per_coin=40, min_left=0.0):
    """Buy just before the agent's next buy, sell into it (the drained-pool scalp).

    The agent buys ~0.62 SOL every ~11.8 s like clockwork, whatever the price. Its next buy is due at its last buy +
    the median of its last gaps (after min_seen buys). In a drained pool (effective SOL <= x_max at the decision: the
    coin has crashed and the agent keeps buying) each of its buys lifts the price ~2 x 0.62 / x, more than a round
    trip's costs. Decision at due - early - 2 s (the buy fills `early` s before it's due), unless the agent has already
    bought by the decision. Exit: decided when its next buy after our fill lands (seen by its burn), filled 2 s
    later; if none comes within early + `wait` s of our fill (it's late, or done), decided then. One position a coin
    at a time. `min_left`: the agent's budget is fixed (17.585 SOL a pool, the BOOST's virtual SOL), so what it has
    left is known as it buys: trade only while at least this much is left. No knowledge of any later swap: the
    agent's buys are counted as they land."""
    rows = []
    for c in coins:
        at = c.agent_t
        if len(at) < min_seen:
            continue
        n, free_at = 0, -1e9
        spent = np.cumsum(c.sol[c.agent])
        for k in range(min_seen - 1, len(at)):
            left = pm_agent_sol() - spent[k]
            if left < min_left:
                continue
            gap = float(np.median(np.diff(at[max(0, k - 8):k + 1])))
            if not 8.0 <= gap <= 16.0:
                continue
            due = at[k] + gap
            t_dec = due - early - mm.LAT
            t_in = t_dec + mm.LAT
            if t_dec < max(mm.T_FIRST - mm.LAT, free_at) or t_in > mm.T_LAST - 20:
                continue
            if k + 1 < len(at) and at[k + 1] <= t_dec:      # it has bought again already: seen, skip
                continue
            s = c.state(t_dec, fill=False)
            if s is None or s[1] > x_max:
                continue
            ka = int(np.searchsorted(at, t_in, side="right"))
            t_sd = t_in + early + wait
            if ka < len(at) and at[ka] <= t_sd:
                t_sd = at[ka]
            r = mm.round_trip(c, t_in, lambda *a, t=t_sd + mm.LAT: t, size, overlay)
            if r is None:
                continue
            e, x, t_out = r
            rows.append({"mint": c.mint, "day": day, "entry_ts": c.g + t_in, "exit_ts": c.g + t_out,
                         "ret": mm.net_ret(e, x, size), "size": 1.0, "t_in": t_in, "x_dec": s[1], "k": k + 1,
                         "caught": bool(ka < len(at) and at[ka] <= t_in + early + wait), "left": left})
            free_at = t_out
            n += 1
            if n >= max_per_coin:
                break
    return rows


def pm_agent_sol():
    return mm.pm.AGENT_SOL


def sell_plan(c, tokens: float, fills: list[tuple[float, float]], overlay: bool = True) -> float | None:
    """Sell `tokens` in slices: fills = [(fill time, share of the tokens)], in time order. Each slice is priced on the
    pool as our earlier slices left it (overlay) or on the recorded pool. Returns the gross SOL out (fee aside)."""
    out, xm, ym, last = 0.0, None, None, None
    for t_f, share in fills:
        s = c.state(min(t_f, mm.T_LAST))
        if s is None:
            return None
        i, x, y = s
        if overlay and xm is not None:
            xm, ym = mm.replay(c, last, i, xm, ym)
        else:
            xm, ym = x, y
        d = tokens * share
        q = mm.sell_sol(xm, ym, d)
        out += q
        xm, ym, last = xm - q, ym + d, i
    return out


HYB_AT, HYB_X = 30.0, 1.1     # memebot/strategy/boost.py HYBRID_AT_S, HYBRID_HOLD_X (x the graduation price G)


def boost_exit(coins, day, el, mode="hyb", size=0.07, overlay=True, n=5, start=0.0, levels=(1.3,), t_end=300.0,
               hyb=True):
    """The bot's BOOST buys (el: coins() rows, eligible) sold in the pool by a market-making plan instead of the
    hybrid's one sale. The entry is the rule's own curve buy (its price, the curve's impact scaled to the size:
    ~size/60 SOL). Trades that never reach the pool keep the rule's own result (`ret`): no decision of ours touches
    them.

    modes (every decision at t fills at t + 2 s):
    - 'hyb': today's hybrid, priced on the rebuilt pool: judged at g+30 s on the pool's price from the swaps up to
      then; under 1.1x the GRADUATION price G (memebot/strategy/boost.py HYBRID_AT_S, HYBRID_HOLD_X) -> sold at
      g+32; else sold at g+t_end+2 (Nov 15 audit: an earlier version judged 1.1x the entry at g+28, which flattered
      it by about a point; its runs are counted in `tried`).
    - 'now': everything at g+2.
    - 'agent': a ladder into the agent's buys: 1/n of the tokens 2 s after each of its first n buys from g+start.
    - 'limit': resting sells, one slice a level (x the entry): a level fills 2 s after the first swap that lifts the
      marginal price through it (from g+0); what's left is sold at g+t_end+2, or by today's hybrid check first if
      `hyb` (under 1.1x G at g+30: everything left goes at g+32). The levels are on the entry (resting sells at a
      profit), the hybrid's bar on G."""
    cs = {c.mint: c for c in coins}
    c0 = mm.cost_at(size)
    c0["buy_pct"] = qlab_costs()["buy_pct"]
    rows = []
    for _, r in el.iterrows():
        c = cs.get(r["mint"])
        base = {"mint": r["mint"], "day": day, "entry_ts": float(r["entry_ts"]), "size": 1.0}
        if c is None or not (r["g"] == r["g"]) or c.state(mm.T_FIRST) is None:
            rows.append({**base, "exit_ts": r["exit_ts"], "ret": float(r["ret"]), "pool": False})
            continue
        e_px = float(r["entry_px"]) * (1 + (size - 0.07) / 60.0)
        tok = size / e_px
        g = c.g
        pa = lambda T: (lambda s: s[1] / s[2])(c.state(T))  # noqa: E731
        fills = []
        if mode == "hyb":
            fills = [(HYB_AT + mm.LAT, 1.0)] if pa(HYB_AT) < HYB_X * qlab.G else [(t_end + mm.LAT, 1.0)]
        elif mode == "now":
            fills = [(2.0, 1.0)]
        elif mode == "agent":
            ag = c.agent_t[c.agent_t >= start - mm.LAT][:n]
            fills = [(t + mm.LAT, 1.0 / n) for t in ag]
            if len(ag) < n:
                fills.append(((ag[-1] if len(ag) else start) + mm.LAT + 12.0, (n - len(ag)) / n))
        elif mode == "limit":
            share = 1.0 / len(levels)
            done_at = None
            if hyb and pa(HYB_AT) < HYB_X * qlab.G:
                done_at = HYB_AT
            end = done_at if done_at is not None else t_end
            j_end = np.searchsorted(c.t, end, side="right")
            left = 1.0
            for lv in levels:
                hit = np.flatnonzero(c.p[:j_end] >= lv * e_px)
                hit = hit[c.t[hit] >= 0.0] if len(hit) else hit
                if len(hit):
                    fills.append((c.t[hit[0]] + mm.LAT, share))
                    left -= share
            if left > 1e-9:
                fills.append((end + mm.LAT, left))
            fills.sort()
        gross = sell_plan(c, tok, fills, overlay)
        if gross is None:
            rows.append({**base, "exit_ts": r["exit_ts"], "ret": float(r["ret"]), "pool": False})
            continue
        x_px = gross / tok
        rows.append({**base, "exit_ts": g + max(f[0] for f in fills),
                     "ret": qlab.net(e_px, x_px, "amm", len(fills) - 1, c0), "pool": True,
                     "slices": len(fills)})
    return rows


_COSTS = None


def qlab_costs():
    global _COSTS
    if _COSTS is None:
        _COSTS = qlab.costs()
    return _COSTS


def lp(coins, day, t0=2.0, t1=300.0, size=0.07, real_share=True):
    """Provide liquidity from t0 to t1. Capital `size` SOL: buy the token side in the pool, deposit both sides in
    proportion to the pool's reserves (real ones: the BOOST's virtual SOL isn't the LPs'), earn the LP's part of
    every swap's fee pro rata, withdraw at t1 and sell the tokens. Four transactions. No overlay (our deposit's
    share is tiny at these sizes; its effect on the price is left out)."""
    c0 = mm.cost_at(size)
    fee = c0["sell_amm_pct"] / 100
    net_fee = (c0["fixed_pct"] + 2 * c0["extra_sell_pct"]) / 100 * size
    rows = []
    for c in coins:
        s0 = c.state(t0)
        if s0 is None:
            continue
        i0, x0, y0 = s0
        xr0 = x0 - mm.V_SOL if real_share else x0
        if xr0 <= 1:
            continue
        # capital C = q_sol + cost of the tokens q_sol * y0 / xr0; tokens bought at the marginal price with the fee
        ratio = y0 / xr0                      # tokens per SOL deposited
        tok_cost = ratio * (x0 / y0) / (1 - fee)
        q_sol = size / (1 + tok_cost)
        q_tok = q_sol * ratio
        phi = q_sol / xr0                     # our share of the real reserves (and of the LP fees)
        s1 = c.state(min(t1, mm.T_LAST))
        i1, x1, y1 = s1
        # the reserves grow by the LP fees; our share phi of the real reserves carries them
        xr1 = x1 - mm.V_SOL if real_share else x1
        out_sol = phi * xr1
        out_tok = phi * y1
        sold = mm.sell_sol(x1, y1, out_tok) * (1 - fee)
        total = out_sol + sold - net_fee
        rows.append({"mint": c.mint, "day": day, "entry_ts": c.g + t0, "exit_ts": c.g + t1,
                     "ret": (total / size - 1) * 100, "size": 1.0, "px_ratio": (x1 / y1) / (x0 / y0)})
    return rows


def hold(coins, day, t0=2.0, t1=300.0, size=0.07, overlay=False):
    """Plain buy at t0 and sale at t1 in the pool (a reference for the others: not this lane's rule)."""
    rows = []
    for c in coins:
        r = mm.round_trip(c, t0, lambda *a: t1, size, overlay)
        if r is None:
            continue
        e, x, t_out = r
        rows.append({"mint": c.mint, "day": day, "entry_ts": c.g + t0, "exit_ts": c.g + t_out,
                     "ret": mm.net_ret(e, x, size), "size": 1.0})
    return rows
