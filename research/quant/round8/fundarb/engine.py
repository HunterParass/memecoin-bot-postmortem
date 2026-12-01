"""The pair engine (PLAN section 4), vectorised over B schedules (grid points or random timings), plus the rule,
the random-timing schedules and the bootstrap. Units: dollars; rates are fractions of notional per day.

Direction s = +1: short on Hyperliquid (HL), long on Binance (BN); s = -1: the reverse; 0: flat.
"""
import numpy as np
import pandas as pd

TAKER = {"fee_hl": 0.00045, "fee_bn": 0.0005, "slip_mult": 1.0}
MAKER = {"fee_hl": 0.00015, "fee_bn": 0.0002, "slip_mult": 0.0}
BASE = {"L": 2.0, "band": 1.5, "xfer_fixed": 1.0, "xfer_pct": 0.0005, "C": 2000.0, "idle_tbill": False,
        "cost_mult": 1.0, **TAKER}


def slippage(coin):
    return 0.0002 if coin in ("BTC", "ETH") else 0.0005 if coin == "SOL" else 0.0010


class Coin:
    """One coin's arrays over the run's days [d0, d1] (index 0 = d0, the first decision day)."""

    def __init__(self, name, panel, d0, d1, mm_hl, mm_bn, max_lev=np.inf, stop_after=None):
        p = panel.loc[d0:d1]
        self.name, self.days = name, p.index
        have = p["hl_close"].notna() & p["bn_close"].notna()
        self.has_candle = have.values
        idx = panel.index[panel["hl_close"].notna() & panel["bn_close"].notna()
                          & panel["hl_fund"].notna() & panel["bn_fund"].notna()]
        first, last = (idx.min(), idx.max()) if len(idx) else (pd.Timestamp.max, pd.Timestamp.min)
        if stop_after is not None:  # BN's November funding failed its rebuild check: not traded after it
            last = min(last, stop_after)
        self.alive = ((p.index >= first) & (p.index <= last)).astype(bool)
        f = lambda c: p[c].ffill().values.astype(float)  # noqa: E731  (a missing day carries the last close)
        self.hc, self.bc = f("hl_close"), f("bn_close")
        self.hh, self.hl_ = p["hl_high"].values.astype(float), p["hl_low"].values.astype(float)
        self.bh, self.bl = p["bn_high"].values.astype(float), p["bn_low"].values.astype(float)
        mh, ml = p["bn_mark_high"].values.astype(float), p["bn_mark_low"].values.astype(float)
        self.mark = ~np.isnan(mh)
        self.bh_liq = np.where(self.mark, mh, self.bh)
        self.bl_liq = np.where(self.mark, ml, self.bl)
        self.hf = p["hl_fund"].fillna(0.0).values.astype(float)
        self.bf = p["bn_fund"].fillna(0.0).values.astype(float)
        self.mm_hl, self.mm_bn, self.slip, self.max_lev = mm_hl, mm_bn, slippage(name), max_lev


def small(a, K):
    """No transfer for an imbalance under $5 (HL's minimum deposit) or 1% of the slot: the legs just run a
    little off 2x."""
    return np.where(np.abs(a) < np.maximum(5.0, 0.01 * np.abs(K)), 0.0, a)


def run(coins, tgt, prm, tbill=None, track=False, slot_track=False):
    """coins: list of Coin over the same days; tgt: list (per coin) of int arrays (B, T) = the direction wanted after
    the close of day t. Returns a dict of account equity (B, T) and totals; with track=True (B small) also events."""
    n, T = len(coins), len(coins[0].days)
    B = tgt[0].shape[0]
    L, band, C = prm["L"], prm["band"], prm["C"]
    cm = prm["cost_mult"]
    fee_h, fee_b, sm = prm["fee_hl"] * cm, prm["fee_bn"] * cm, prm["slip_mult"] * cm
    xf, xp = prm["xfer_fixed"] * cm, prm["xfer_pct"] * cm
    Eh = np.full((n, B), C / n / 2)
    Eb = np.full((n, B), C / n / 2)
    Eh -= (xf + xp * C / 2) / n  # moving half the money to HL at the start
    s = np.zeros((n, B), dtype=np.int8)
    q = np.zeros((n, B))
    eq = np.empty((B, T))
    slot_eq = np.empty((n, B, T)) if slot_track else None
    tot = {k: np.zeros(B) for k in ("funding", "trading_cost", "xfer_cost", "n_xfer", "opens", "liq", "rebal",
                                     "days_on")}
    tot["xfer_cost"] += xf + xp * C / 2
    tot["n_xfer"] += 1
    minbuf = np.full(B, np.inf)
    events = []
    for t in range(T):
        if t > 0:
            if tbill is not None and prm["idle_tbill"]:
                Eh *= 1 + tbill[t]
                Eb *= 1 + tbill[t]
            for i, c in enumerate(coins):
                si, qi = s[i], q[i]
                on = si != 0
                if not on.any():
                    continue
                tot["days_on"] += on
                ph0, ph1, pb0, pb1 = c.hc[t - 1], c.hc[t], c.bc[t - 1], c.bc[t]
                fh = si * qi * ph1 * c.hf[t]  # HL leg's funding (the short receives when the rate is positive)
                fb = -si * qi * pb1 * c.bf[t]
                tot["funding"] += fh + fb
                liq_h = np.zeros(B, bool)
                liq_b = np.zeros(B, bool)
                if c.has_candle[t]:
                    # HL leg: short when s=+1 (checked at the high), long when s=-1 (at the low)
                    sh = si == 1
                    ext_h = np.where(sh, c.hh[t], c.hl_[t])
                    worst = Eh[i] - qi * np.where(sh, ext_h - ph0, ph0 - ext_h) + np.minimum(fh, 0)
                    liq_h = on & (worst <= c.mm_hl * qi * ext_h)
                    with np.errstate(divide="ignore", invalid="ignore"):
                        xs = (Eh[i] + qi * ph0 + np.minimum(fh, 0)) / (qi * (1 + c.mm_hl))
                        xl = (qi * ph0 - Eh[i] - np.minimum(fh, 0)) / (qi * (1 - c.mm_hl))
                        buf_h = np.where(sh, xs / ext_h - 1, 1 - xl / ext_h)
                    # BN leg: long when s=+1 (low), short when s=-1 (high); mark price where downloaded
                    lb = si == 1
                    ext_b = np.where(lb, c.bl_liq[t], c.bh_liq[t])
                    worst = Eb[i] - qi * np.where(lb, pb0 - ext_b, ext_b - pb0) + np.minimum(fb, 0)
                    liq_b = on & (worst <= c.mm_bn * qi * ext_b)
                    with np.errstate(divide="ignore", invalid="ignore"):
                        xs = (Eb[i] + qi * pb0 + np.minimum(fb, 0)) / (qi * (1 + c.mm_bn))
                        xl = (qi * pb0 - Eb[i] - np.minimum(fb, 0)) / (qi * (1 - c.mm_bn))
                        buf_b = np.where(lb, 1 - xl / ext_b, xs / ext_b - 1)
                    buf = np.where(on, np.minimum(buf_h, buf_b), np.inf)
                    if track:
                        for b in np.nonzero(on & (buf < minbuf))[0]:
                            events.append(("closest", c.name, str(c.days[t].date()), int(b), float(buf[b]),
                                           "HL" if buf_h[b] <= buf_b[b] else "BN"))
                    minbuf = np.minimum(minbuf, buf)
                Eh[i] += -si * qi * (ph1 - ph0) + fh
                Eb[i] += si * qi * (pb1 - pb0) + fb
                liq = liq_h | liq_b
                if liq.any():
                    if track:
                        for b in np.nonzero(liq)[0]:
                            events.append(("liquidation", c.name, str(c.days[t].date()), int(b),
                                           "HL" if liq_h[b] else "BN", bool(c.mark[t]), int(si[b]),
                                           float(Eh[i][b]), float(Eb[i][b])))
                    tot["liq"] += liq
                    ch = np.where(liq_b & ~liq_h, qi * ph1 * (fee_h + c.slip * sm), 0.0)
                    cb = np.where(liq_h & ~liq_b, qi * pb1 * (fee_b + c.slip * sm), 0.0)
                    tot["trading_cost"] += ch + cb
                    Eh[i] = np.where(liq_h, 0.0, Eh[i] - ch)
                    Eb[i] = np.where(liq_b, 0.0, Eb[i] - cb)
                    s[i] = np.where(liq, 0, si)
                    q[i] = np.where(liq, 0.0, qi)
        # decisions at the close of day t
        A = np.zeros((n, B))
        for i, c in enumerate(coins):
            ph, pb = c.hc[t], c.bc[t]
            Li = min(L, c.max_lev)  # never above HL's maximum for the coin
            cost_h, cost_b = fee_h + c.slip * sm, fee_b + c.slip * sm
            last = t == T - 1 or not c.alive[t] or (t + 1 < T and not c.alive[t + 1])
            want = np.zeros(B, np.int8) if last else tgt[i][:, t].astype(np.int8)
            si, qi = s[i], q[i]
            close = (si != 0) & (want != si)
            if close.any():
                ch, cb = np.where(close, qi * ph * cost_h, 0.0), np.where(close, qi * pb * cost_b, 0.0)
                Eh[i] -= ch
                Eb[i] -= cb
                tot["trading_cost"] += ch + cb
                si = np.where(close, 0, si).astype(np.int8)
                qi = np.where(close, 0.0, qi)
            opn = (si == 0) & (want != 0)
            K = Eh[i] + Eb[i]
            mid = (ph + pb) / 2
            if opn.any():
                qn = np.where(opn, Li * (K / 2) / mid, qi)
                A[i] += np.where(opn, small(Eh[i] - K / 2, K), 0.0)
                ch, cb = np.where(opn, qn * ph * cost_h, 0.0), np.where(opn, qn * pb * cost_b, 0.0)
                Eh[i] -= ch
                Eb[i] -= cb
                tot["trading_cost"] += ch + cb
                tot["opens"] += opn
                si = np.where(opn, want, si).astype(np.int8)
                qi = qn
            held = (si != 0) & ~opn
            if held.any():
                with np.errstate(divide="ignore", invalid="ignore"):
                    lev = np.maximum(qi * ph / Eh[i], qi * pb / Eb[i])
                trig = held & ((lev > band * Li) | (Eh[i] <= 0) | (Eb[i] <= 0))
                if trig.any():
                    qn = np.where(trig, Li * (K / 2) / mid, qi)
                    dq = np.abs(qn - qi)
                    A[i] += np.where(trig, small(Eh[i] - K / 2, K), 0.0)
                    ch, cb = np.where(trig, dq * ph * cost_h, 0.0), np.where(trig, dq * pb * cost_b, 0.0)
                    Eh[i] -= ch
                    Eb[i] -= cb
                    tot["trading_cost"] += ch + cb
                    tot["rebal"] += trig
                    qi = qn
            s[i], q[i] = si, qi
        # transfers, netted across the slots (at most one a day)
        if np.any(A != 0):
            Eh -= A
            Eb += A
            net, gross = A.sum(0), np.abs(A).sum(0)
            # idle slots' money sits on the venues too: an idle slot swaps its money on the short venue for the
            # active slots' surplus on the other one (a free re-split inside each venue) before anything is sent
            idle = s == 0
            cap = np.where(net > 0, (Eb * idle).sum(0), (Eh * idle).sum(0))
            absorb = np.minimum(np.abs(net), np.maximum(cap, 0.0))
            with np.errstate(divide="ignore", invalid="ignore"):
                w = np.where(net > 0, Eb * idle, Eh * idle) / np.where(cap > 0, cap, 1.0)
            x = w * (absorb * np.sign(net))
            Eh += x
            Eb -= x
            net = net - absorb * np.sign(net)
            # a residual under $5 after netting stays as a small re-split of margin inside each venue (no fee)
            cost = np.where(np.abs(net) >= 5.0, xf + xp * np.abs(net), 0.0)
            with np.errstate(divide="ignore", invalid="ignore"):
                share = np.where(gross > 0, np.abs(A) / gross, 0.0)
            Eb -= np.where(A > 0, share * cost, 0.0)
            Eh -= np.where(A <= 0, share * cost, 0.0)
            tot["xfer_cost"] += cost
            tot["n_xfer"] += cost > 0
        if t == T - 1:  # all HL money back to Binance
            cost = xf + xp * np.maximum(Eh.sum(0), 0)
            Eh -= cost / n
            tot["xfer_cost"] += cost
            tot["n_xfer"] += 1
        eq[:, t] = Eh.sum(0) + Eb.sum(0)
        if slot_track:
            slot_eq[:, :, t] = Eh + Eb
    out = {"equity": eq, "minbuf": minbuf, **tot}
    if track:
        out["events"] = events
    if slot_track:
        out["slot_equity"] = slot_eq
    return out


# ---- the rule ----------------------------------------------------------------------------------------------------

def trailing_gap(panel, D):
    """G(t) in % a year from the D days ending at t; NaN unless all D days are complete on both venues."""
    g = panel["hl_fund"] - panel["bn_fund"]
    ok = (panel["hl_n"].fillna(0) >= 22) & (panel["bn_cover_h"].fillna(0) >= 23.5)
    s = g.where(ok).rolling(D, min_periods=D).sum()
    return s * 365 / D * 100


def rule_schedule(G, X, Y):
    """Hysteresis: open when |G| > X (direction = sign), close when s x G < Y; hold while G is unknown."""
    out = np.zeros(len(G), np.int8)
    s = 0
    for t, g in enumerate(G):
        if not np.isnan(g):
            if s != 0 and s * g < Y:
                s = 0
            if s == 0 and abs(g) > X:
                s = 1 if g > 0 else -1
        out[t] = s
    return out


def spells(seq):
    """Split a direction sequence into alternating off/on spells: (starts_on, on_lengths, off_lengths).
    A direct flip counts as two on-spells with a zero-length off-spell between them."""
    runs = []
    for v in seq:
        if runs and runs[-1][0] == v:
            runs[-1][1] += 1
        else:
            runs.append([int(v), 1])
    kinds = []
    for v, k in runs:
        if v != 0 and kinds and kinds[-1][0] == "on":
            kinds.append(("off", 0))
        kinds.append(("on" if v != 0 else "off", k))
    on = [k for kd, k in kinds if kd == "on"]
    off = [k for kd, k in kinds if kd == "off"]
    return (kinds[0][0] == "on") if kinds else False, on, off


def random_schedules(seq, G, n, rng):
    """n random schedules with the rule's spells shuffled; each on-spell takes the sign of G at its start."""
    T = len(seq)
    starts_on, on, off = spells(seq)
    out = np.zeros((n, T), np.int8)
    if not on:
        return out
    sign = np.sign(pd.Series(G).ffill().fillna(1.0).values)
    sign[sign == 0] = 1
    for b in range(n):
        on_l, off_l = rng.permutation(on), rng.permutation(off)
        t, io, jf, cur_on = 0, 0, 0, starts_on
        while t < T and (io < len(on_l) or jf < len(off_l)):
            if cur_on and io < len(on_l):
                k = on_l[io]
                out[b, t:t + k] = sign[t]
                t += k
                io += 1
            elif not cur_on and jf < len(off_l):
                t += off_l[jf]
                jf += 1
            cur_on = not cur_on
    return out


# ---- statistics --------------------------------------------------------------------------------------------------

def weekly(daily_ret, start=0):
    """Compound daily returns into consecutive 7-day chunks (the last chunk partial)."""
    r = np.asarray(daily_ret)[start:]
    return np.array([np.prod(1 + r[i:i + 7]) - 1 for i in range(0, len(r), 7)])


def sharpe(x):
    sd = np.std(x, ddof=1)
    return float(np.mean(x) / sd * np.sqrt(52)) if sd > 0 else float("nan")


def block_bootstrap(d, n=10_000, block=4, seed=20261201):
    """Circular block bootstrap of the mean of d; returns (centred one-sided P, share of resamples with mean <= 0)."""
    d = np.asarray(d)
    m = len(d)
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(m / block))
    starts = rng.integers(0, m, size=(n, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(n, -1)[:, :m] % m
    means = d[idx].mean(1)
    obs = d.mean()
    p = (1 + np.sum(means - obs >= obs)) / (n + 1)
    return float(p), float(np.mean(means <= 0))
