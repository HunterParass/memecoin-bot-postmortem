"""The short engine (PLAN.md sections 3-4): one isolated-margin short on daily candles, with funding, costs,
a stop and liquidation; and the weekly basket. Pure functions on made-up or real prices (see selftest.py).
"""
import math
from datetime import date, datetime, time, timedelta, timezone

import numpy as np
import pandas as pd

from common import MMR, PERP_FEE, slippage

DAY = timedelta(days=1)


def ts(d: date) -> pd.Timestamp:
    """00:00 UTC of day d, as a pandas timestamp."""
    return pd.Timestamp(datetime.combine(d, time(0), tzinfo=timezone.utc))


class Perp:
    """Daily candles and funding settlements of one perpetual, with fast lookups."""

    def __init__(self, k: pd.DataFrame, fu, first_day: date | None = None):
        self.k = k
        self.days = list(k.index)
        self.pos = {d: i for i, d in enumerate(self.days)}
        self.o = k["open"].to_numpy(float)
        self.h = k["high"].to_numpy(float)
        self.c = k["close"].to_numpy(float)
        self.v = k["quote_volume"].to_numpy(float)
        self.first = first_day or self.days[0]
        self.last = self.days[-1]
        if fu is not None and len(fu):
            self.ft = fu["t"].to_numpy()
            self.fr = fu["rate"].to_numpy(float)
        else:
            self.ft = np.array([], dtype="datetime64[ns]")
            self.fr = np.array([], dtype=float)
        self.ft_ns = np.array([pd.Timestamp(t).value for t in self.ft], dtype=np.int64)

    def close(self, d):
        i = self.pos.get(d)
        return None if i is None else self.c[i]

    def vol_median(self, d, n=30):
        """Median daily quote volume over the up-to-n days ending with day d (days before the perp: none)."""
        i = self.pos.get(d)
        if i is None:
            j = int(np.searchsorted(np.array([x.toordinal() for x in self.days]), d.toordinal(), "right")) - 1
            if j < 0:
                return 0.0
            i = j
        lo = d - timedelta(days=n - 1)
        vals = [self.v[j] for j in range(max(0, i - n), i + 1) if self.days[j] >= lo]
        return float(np.median(vals)) if vals else 0.0

    def age(self, d):
        return (d - self.first).days + 1

    def funding_between(self, a: pd.Timestamp, b: pd.Timestamp):
        """Settlements with a < t <= b: (times in ns, rates)."""
        lo = np.searchsorted(self.ft_ns, a.value, "right")
        hi = np.searchsorted(self.ft_ns, b.value, "right")
        return self.ft_ns[lo:hi], self.fr[lo:hi]


def short_trade(p: Perp, e_day: date, hold: int, lev: float = 1.0, stop: float | None = None,
                cost_mult: float = 1.0, use_funding: bool = True, aged: bool = False):
    """Short at the close of e_day, cover at the close of e_day + hold (or earlier). Returns a dict or None.

    Return on margin = lev * (1 - x_exit + F - c_in - c_out * x_exit); -1 if liquidated. x = price / entry price;
    F = funding received per unit of entry notional. aged=True skips the first-days slippage widening (null coins)."""
    p0 = p.close(e_day)
    if p0 is None or not p0 > 0:
        return None
    age_in = 10_000 if aged else p.age(e_day)
    c_in = (PERP_FEE + slippage(p.vol_median(e_day), age_in)) * cost_mult
    x_day = e_day + timedelta(days=hold)
    F, last_x, maxx = 0.0, 1.0, 1.0
    reason, x_exit, exit_day, forced = "time", None, x_day, False
    liquidated = False
    t = e_day + DAY
    while t <= x_day:
        day_start, day_end = ts(t), ts(t + DAY)
        if t > p.last:  # the perp stopped trading (delisted): forced exit at its last close
            reason, x_exit, exit_day, forced = "delisted", last_x, p.last, True
            break
        if use_funding:
            tt, rr = p.funding_between(day_start, day_end - pd.Timedelta(seconds=1))
            F += float(np.sum(rr)) * last_x
        i = p.pos.get(t)
        if i is not None:
            x_liq = (1 + 1 / lev + F - c_in) / (1 + MMR)
            xo, xh = p.o[i] / p0, p.h[i] / p0
            maxx = max(maxx, xh, xo)
            if xo >= x_liq:
                liquidated, reason, exit_day = True, "liquidated", t
                break
            if stop is not None and xo >= stop:
                reason, x_exit, exit_day, forced = "stop (gap)", xo, t, True
                break
            trig = min(x_liq, stop if stop is not None else math.inf)
            if xh >= trig:
                if stop is not None and stop <= x_liq:
                    reason, x_exit, exit_day, forced = "stop", stop, t, True
                else:
                    liquidated, reason, exit_day = True, "liquidated", t
                break
            last_x = p.c[i] / p0
        if use_funding:  # the settlement at the end of the day (00:00 of the next day), at the day's close
            tt, rr = p.funding_between(day_end - pd.Timedelta(seconds=1), day_end)
            F += float(np.sum(rr)) * last_x
        t += DAY
    if liquidated:
        r = -1.0
        x_exit = None
        c_out = 0.0
    else:
        if x_exit is None:
            x_exit = last_x
        age_out = 10_000 if aged else p.age(exit_day)
        c_out = (PERP_FEE + slippage(p.vol_median(exit_day), age_out, forced=forced)) * cost_mult
        r = lev * (1 - x_exit + F - c_in - c_out * x_exit)
        r = max(r, -1.0)  # isolated margin: never more than the margin
    return {"ret": r, "x_exit": x_exit, "funding": F, "max_x": maxx, "reason": reason, "liquidated": liquidated,
            "exit_day": exit_day, "days": (exit_day - e_day).days, "c_in": c_in, "c_out": c_out}


def week_slice(p: Perp, monday: date, aged: bool):
    """One week's 1x short slice from the close before Monday to the close before the next Monday.

    Returns a dict (x_end, F, liq, cost = fee + slippage a side at the start, forced = forced-exit cost rate,
    delisted) or None if there is no close at the start."""
    d0 = monday - DAY
    p0 = p.close(d0)
    if p0 is None or not p0 > 0:
        return None
    age = 10_000 if aged else p.age(d0)
    vol = p.vol_median(d0)
    out = {"x_end": 1.0, "F": 0.0, "liq": False, "cost": PERP_FEE + slippage(vol, age),
           "forced": PERP_FEE + slippage(vol, age, forced=True), "delisted": False}
    F, last_x = 0.0, 1.0
    for j in range(7):
        t = monday + timedelta(days=j)
        if t > p.last:
            out.update(x_end=last_x, F=F, delisted=True)
            return out
        tt, rr = p.funding_between(ts(t), ts(t + DAY) - pd.Timedelta(seconds=1))
        F += float(np.sum(rr)) * last_x
        i = p.pos.get(t)
        if i is not None:
            x_liq = (2 + F - out["cost"]) / (1 + MMR)
            if max(p.o[i], p.h[i]) / p0 >= x_liq:
                out.update(x_end=None, F=F, liq=True)
                return out
            last_x = p.c[i] / p0
        tt, rr = p.funding_between(ts(t + DAY) - pd.Timedelta(seconds=1), ts(t + DAY))
        F += float(np.sum(rr)) * last_x
    out.update(x_end=last_x, F=F)
    return out


def run_basket(n_weeks, members_by_week, slices):
    """Equal-weight 1x short basket rebalanced each Monday (PLAN.md test 5).

    members_by_week[w]: member keys of week w. slices[(key, w)]: week_slice() output for that member (members without
    one are left out that week). Rebalancing trades |target - drifted notional| at each coin's cost rate; a coin
    that leaves is bought back at its last cost rate (fee + slippage). Returns the weekly
    returns (cash weeks 0) and the number of members each week."""
    V = 1.0
    N, last_rate = {}, {}
    rets, counts = np.zeros(n_weeks), np.zeros(n_weeks, dtype=int)
    for w in range(n_weeks):
        mem = [m for m in members_by_week[w] if (m, w) in slices]
        n = len(mem)
        counts[w] = n
        target = {m: V / n for m in mem} if n else {}
        cost = 0.0
        for m in set(N) | set(target):
            now, tgt = N.get(m, 0.0), target.get(m, 0.0)
            sl = slices.get((m, w))
            rate = sl["cost"] if sl is not None else last_rate.get(m, (PERP_FEE + 0.0025, 0.005))[0]
            cost += abs(tgt - now) * rate
        V_start = V
        V -= cost
        N = {}
        for m in mem:
            sl = slices[(m, w)]
            last_rate[m] = (sl["cost"], sl["forced"])
            if sl["liq"]:
                V -= target[m]
                continue
            V += target[m] * (1 - sl["x_end"] + sl["F"])
            if sl["delisted"]:
                V -= target[m] * sl["x_end"] * sl["forced"]
            else:
                N[m] = target[m] * sl["x_end"]
        if w == n_weeks - 1:  # close what is left at the end
            V -= sum(v * last_rate[m][0] for m, v in N.items())
        V = max(V, 0.0)  # isolated margins: the account can lose at most everything
        rets[w] = V / V_start - 1 if V_start > 0 else 0.0
        V = max(V, 0.0)
    return rets, counts
