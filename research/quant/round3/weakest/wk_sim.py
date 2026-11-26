"""The weakest-link study: the entry-rule simulator. One trigger, one entry rule (the buy level L and the look's
check delay C), one value.

The look is the bot's own (history_backtest.look, as history_v2 built the data's `look` column): from the trigger's
scan, every 5 s; the first scan that finds the coin at L or more starts the clock; the scan C seconds later buys if
the coin is at L..97% then, else it looks again every 60 s; 2 h at most; a scan sees the trades of the seconds that
are over (LOOK_LAG_S). Today's rule is L 85%, C 15 s.

The buy fills at the curve's last price `lat` seconds after the decision (qlab.fill_curve; 2 s as every study here).
If the curve completes first, the buy FAILS: it costs one network fee (FAIL_FEE points, as L99's book charges) and
buys nothing. The sale is today's hybrid with the agent-timed sale (exitsim: at g+30 sell under 1.1x the graduation
price, else on the agent's first buy from g+294 s, by g+306 s; a coin not graduated 2 h after the buy is sold on the
curve), on the pool's chain clock, at the audited costs (qlab.net).

value(coin) in points of a stake: the trade's net % if bought, -FAIL_FEE if the buy failed, 0 if not bought, NaN if
the sale can't be priced (a pool hole: the coin is then left out of every variant, see run()).
"""

from __future__ import annotations

import bisect
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import wk_data  # noqa: E402,I001,F401  (sets the paths and the environment first)
import exitsim as xs  # noqa: E402
import history_backtest as hb  # noqa: E402
import qlab  # noqa: E402

TOP = 0.97                 # strategies.boost.max_buy_frac
WAIT_S = 7200.0            # strategies.boost.buy_wait_minutes
FAIL_FEE = 0.15            # a failed buy's network fee, points of a stake (extra_sell_pct; L99's convention)
TODAY = (0.85, 15.0)
EXIT = xs.P(sale_agent=True, sale_s=306.0, agent_from_s=294.0)
LEVELS = (0.85, 0.875, 0.90, 0.925, 0.95)
CHECKS = (0.0, 5.0, 10.0, 15.0, 20.0, 30.0, 45.0, 60.0)


def decide_ref(coin: dict, level: float, check_s: float):
    """(decision, scan time) of the bot's look with these settings: history_backtest.look itself (slow: it rebuilds
    its stamps on every call)."""
    g = coin["g"]
    closes = [x for x in coin["closes"] if g is None or x[0] < g]
    return hb.look(closes, coin["seen_ts"], g, level, TOP, check_s, WAIT_S)


def _prep(coin: dict):
    if "_st" not in coin:
        g = coin["g"]
        cl = [x for x in coin["closes"] if g is None or x[0] < g]
        coin["_st"] = [x[0] for x in cl]
        coin["_px"] = [x[1] for x in cl]
    return coin["_st"], coin["_px"]


def decide(coin: dict, level: float, check_s: float):
    """history_backtest.look line for line, with the coin's stamps built once (checked equal on every coin and
    setting of a day: `wk_grid.py --validate`)."""
    stamps, pxs = _prep(coin)
    g, p0 = coin["g"], coin["seen_ts"]
    buy, top, wait_s, P, LAG, G = level, TOP, WAIT_S, hb.POLL_S, hb.LOOK_LAG_S, hb.GRAD_PRICE_SOL
    first = due = None
    p = p0 + P
    n = len(stamps)
    while True:
        if p - p0 > wait_s:
            return (f"never reached {buy:.0%}" if first is None else "no look in range before the wait ran out"), p
        if g is not None and g + LAG <= p:
            return (f"graduated during the {check_s:.0f}s wait at {buy:.0%}" if first is not None
                    else f"graduated before {buy:.0%}"), p
        i = bisect.bisect_right(stamps, p - LAG) - 1
        x = pxs[i] / G if i >= 0 else 0.0
        if x >= buy and first is None:
            first, due = p, p + check_s
        if check_s > 0:
            if first is not None and p >= due:
                if buy <= x <= top:
                    return "bought", p
                while due <= p:
                    due += 60.0
        elif x >= buy:
            return ("bought" if x <= top else f"past {top:.0%} before the bot saw it"), p
        nxt = [p0 + wait_s + P]
        if i + 1 < n:
            nxt.append(stamps[i + 1] + LAG)
        if g is not None:
            nxt.append(g + LAG)
        if first is not None and check_s > 0:
            nxt.append(due)
        p = max(p + P, p0 + math.ceil((min(nxt) - p0) / P - 1e-9) * P)


def fill(coin: dict, p: float, lat: float = 2.0):
    """The buy's fill price at p + lat, or None if the curve completed first."""
    return qlab.fill_curve(coin["cts"], coin["cpx"], p + (lat - qlab.LATENCY_S), coin["g"])


def sell(coin: dict, entry_ts: float, entry_px: float, cost: dict, exit_p: dict = EXIT):
    """Today's sale of a buy filled at entry_ts / entry_px: the trade row (exitsim.simulate) or None (unpriced)."""
    c = dict(coin)
    c["entry_ts"], c["entry_px"] = entry_ts, entry_px
    return xs.simulate(qlab, c, exit_p, cost)


def one(coin: dict, level: float, check_s: float, cost: dict, lat: float = 2.0, exit_p: dict = EXIT) -> dict:
    d, p = decide(coin, level, check_s)
    out = {"mint": coin["mint"], "day": coin["day"], "decision": d, "p": p, "bought": False, "failed": False,
           "value": 0.0, "grad_held": None, "entry_px": None, "entry_ts": None, "why": None}
    if d != "bought":
        return out
    px = fill(coin, p, lat)
    out["bought"] = True
    if px is None:
        out["failed"] = True
        out["value"] = -FAIL_FEE
        return out
    r = sell(coin, p + lat, px, cost, exit_p)
    out["entry_px"], out["entry_ts"] = px, p + lat
    if r is None:
        out["value"] = math.nan
        return out
    out["value"] = r["ret"]
    out["why"] = r["why"]
    out["grad_held"] = r["venue"] == "amm"
    return out


def run(coins: list[dict], grid, lat: float = 2.0, exit_p: dict = EXIT):
    """A long frame: one row a (coin, variant)."""
    import pandas as pd

    cost = qlab.costs()
    rows = []
    for c in coins:
        for (lv, ck) in grid:
            r = one(c, lv, ck, cost, lat, exit_p)
            r.update({"level": lv, "check": ck, "lat": lat, "week": c["week"], "period": c["period"],
                      "grad": c["g"] is not None})
            rows.append(r)
    return pd.DataFrame(rows)


def full_grid():
    return [(lv, ck) for lv in LEVELS for ck in CHECKS]
