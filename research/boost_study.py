"""The BOOST trade, taken apart: who graduates, what the stop costs, and whether the bot can tell
good weeks from bad ones by watching its own recent results.

The trade (research/DEEP_RESEARCH.md, #11): buy on the bonding curve when the price first reaches a
share of the graduation price, sell a few minutes after graduation into pump.fun's 17.6 SOL BOOST
buyback, or at a stop, or after 6 hours. It made +9% a trade from Aug 21 to Sep 25 and lost 5% in the
month before. This script, on the called tokens since BOOST started (2026-07-21):

  1. splits the result into "graduated" and "didn't", and how often the stop sells a coin that
     graduates later anyway
  2. tries wider stops and no stop
  3. looks for entry features that predict graduation (time split)
  4. tests an on/off switch the bot can compute live: trade only while the trades it *would* have
     made recently (closed before the new entry) are doing well

  python research/boost_study.py --calls data/call_candles --grad data/calls_all/grad --sol-prices sol_daily.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from entry_features_study import load_sol  # noqa: E402

from memebot.constants import PUMP_GRADUATION_MCAP_SOL  # noqa: E402

BOOST_START = datetime(2026, 7, 21, tzinfo=timezone.utc).timestamp()
HOLD_S = 6 * 3600
# curve buy: 1.25% fee + 2% slippage; PumpSwap sell: 1.25% + Jupiter 0.5% + 1% slippage; 2 network fees
BUY_SIDE, SELL_SIDE, FIXED = (1.25 + 2.0) / 100, (1.25 + 0.5 + 1.0) / 100, 2 * 0.0005 / 0.07
T, O, H, L, C, V = range(6)


def load_calls(calls_dir: Path, grad_dir: Path) -> tuple[list[dict], dict[str, float]]:
    grad = {}
    for f in grad_dir.glob("*.json"):
        d = json.loads(f.read_text())
        grad[d["base_mint"]] = d["created_at"]
    calls, seen = [], set()
    for f in sorted(calls_dir.glob("*.json")):
        c = json.loads(f.read_text())
        if c["mint"] in seen or not c["candles"] or c["t"] < BOOST_START:
            continue
        seen.add(c["mint"])
        calls.append(c)
    calls.sort(key=lambda c: c["t"])
    return calls, grad


def trade(c: dict, g: float | None, gp: float, trig: float = 0.6, stop_pct: float | None = 30.0,
          exit_after_s: float = 180.0) -> dict | None:
    """One BOOST trade on 1-minute candles, or None if the price never reached the trigger on the curve."""
    cs = c["candles"]
    i = next((k for k, x in enumerate(cs[:-1]) if x[C] >= trig * gp and (g is None or x[T] + 60 <= g)), None)
    if i is None:
        return None
    entry = cs[i + 1][O]
    if entry <= 0 or entry > gp * 1.05:
        return None
    stop = entry * (1 - stop_pct / 100) if stop_pct is not None else 0.0
    exit_px, exit_t, reason = None, None, "6 h"
    for x in cs[i + 1:]:
        if g is not None and x[T] >= g + exit_after_s:
            exit_px, exit_t, reason = x[O], x[T], "boost"
            break
        if x[L] <= stop:
            exit_px, exit_t, reason = stop, x[T], "stop"
            break
        if x[T] > cs[i][T] + HOLD_S:
            break
    if exit_px is None:
        exit_px, exit_t = cs[-1][C], cs[-1][T]
    pre = cs[max(0, i - 15):i + 1]
    usd_vol_5 = sum(x[V] * x[C] for x in cs[max(0, i - 4):i + 1])
    return {
        "t": cs[i + 1][T], "exit_t": exit_t, "reason": reason, "graduated": g is not None,
        "ret": (exit_px / entry * (1 - BUY_SIDE) * (1 - SELL_SIDE) - FIXED - 1) * 100,
        "min_after_call": (cs[i][T] - c["t"]) / 60,
        "call_mc_share": c["mc"] / (gp * 1e9),     # market cap at the call vs graduation market cap
        "chg_5m": (cs[i][C] / cs[max(0, i - 5)][O] - 1) * 100,
        "chg_15m": (cs[i][C] / pre[0][O] - 1) * 100,
        "dd_from_peak": (1 - cs[i][C] / max(x[H] for x in cs[:i + 1])) * 100,
        "vol_5m_k": usd_vol_5 / 1000,
        "hour": datetime.fromtimestamp(cs[i][T], tz=timezone.utc).hour,
        "grad_after_min": (g - cs[i + 1][T]) / 60 if g is not None else None,
    }


def all_trades(calls, grad, sol_at, **kw) -> list[dict]:
    out = []
    for c in calls:
        r = trade(c, grad.get(c["mint"]), PUMP_GRADUATION_MCAP_SOL * sol_at(c["t"]) / 1e9, **kw)
        if r is not None:
            out.append(r)
    out.sort(key=lambda r: r["t"])
    return out


def mean(xs) -> float:
    xs = list(xs)
    return statistics.mean(xs) if xs else float("nan")


def halves(rows, split: float) -> str:
    a, b = [r["ret"] for r in rows if r["t"] < split], [r["ret"] for r in rows if r["t"] >= split]
    return f"early {mean(a):+6.1f}% ({len(a):4d}) | late {mean(b):+6.1f}% ({len(b):4d})"


def switch(rows, lookback: int, threshold: float) -> list[dict]:
    """Trades the bot would take if it only traded while its last `lookback` shadow trades that had
    already closed averaged above `threshold`. Every trade is still recorded as a shadow trade."""
    taken = []
    for k, r in enumerate(rows):
        closed = [x["ret"] for x in rows[:k] if x["exit_t"] <= r["t"]][-lookback:]
        if len(closed) >= lookback and mean(closed) > threshold:
            taken.append(r)
    return taken


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calls", required=True, help="call candle files (research/calls_study.py)")
    ap.add_argument("--grad", required=True, help="graduated pool files (graduation times)")
    ap.add_argument("--sol-prices", required=True)
    args = ap.parse_args()
    sol_at = load_sol(args.sol_prices)
    calls, grad = load_calls(Path(args.calls), Path(args.grad))
    base = all_trades(calls, grad, sol_at)
    split = datetime(2026, 8, 21, tzinfo=timezone.utc).timestamp()
    print(f"{len(calls)} called tokens since BOOST started, {len(base)} BOOST trades "
          f"(entry 60% of the graduation price, stop -30%, sell 3 min after graduation)")
    print(f"  all                    {halves(base, split)}")

    print("\n1. Graduated or not")
    grads = [r for r in base if r["graduated"]]
    print(f"  {len(grads) / len(base):.0%} of entries graduate within the data")
    for name, f in [("graduated, sold into BOOST", lambda r: r["reason"] == "boost"),
                    ("graduated, but the stop sold first", lambda r: r["graduated"] and r["reason"] == "stop"),
                    ("never graduated, stopped", lambda r: not r["graduated"] and r["reason"] == "stop"),
                    ("never graduated, held 6 h", lambda r: not r["graduated"] and r["reason"] != "stop")]:
        rows = [r for r in base if f(r)]
        print(f"  {name:36s} {len(rows) / len(base):4.0%}  avg {mean(r['ret'] for r in rows):+6.1f}%   "
              f"{halves(rows, split)}")
    early_g = [r for r in grads if r["reason"] == "stop"]
    if early_g:
        print(f"  stopped-then-graduated coins graduated a median {statistics.median(r['grad_after_min'] for r in early_g):.0f} "
              f"min after entry")

    print("\n2. Stops (entry 60%, sell 3 min after graduation)")
    for stop in (20, 30, 40, 50, 60, None):
        rows = all_trades(calls, grad, sol_at, stop_pct=stop)
        print(f"  stop {'none' if stop is None else f'-{stop}%':6s} {halves(rows, split)}")
    for trig in (0.5, 0.7, 0.8):
        for stop in (30, 50):
            rows = all_trades(calls, grad, sol_at, trig=trig, stop_pct=stop)
            print(f"  entry {trig:.0%}, stop -{stop}%  {halves(rows, split)}")

    print("\n3. What predicts graduation? (share graduated / avg trade, by feature at entry)")
    feats = {
        "minutes since the call": ("min_after_call", (0, 5, 15, 60, 1e9)),
        "market cap at the call vs graduation": ("call_mc_share", (0, 0.15, 0.3, 0.5, 1e9)),
        "price change, last 5 min (%)": ("chg_5m", (-1e9, 10, 30, 60, 1e9)),
        "price change, last 15 min (%)": ("chg_15m", (-1e9, 20, 60, 120, 1e9)),
        "below the coin's peak (%)": ("dd_from_peak", (-1, 5, 15, 30, 101)),
        "volume, last 5 min ($k)": ("vol_5m_k", (0, 10, 25, 50, 1e9)),
    }
    for name, (key, edges) in feats.items():
        print(f"  {name}")
        for lo, hi in zip(edges, edges[1:]):
            e = [r for r in base if lo <= r[key] < hi and r["t"] < split]
            la = [r for r in base if lo <= r[key] < hi and r["t"] >= split]
            if len(e) + len(la) < 20:
                continue
            print(f"    {lo:>6g} to {hi:<6g}  graduated {mean(r['graduated'] for r in e):4.0%} / "
                  f"{mean(r['graduated'] for r in la):4.0%}   avg {mean(r['ret'] for r in e):+6.1f}% ({len(e)}) / "
                  f"{mean(r['ret'] for r in la):+6.1f}% ({len(la)})")

    print("\n4. On/off switch from the bot's own recent shadow trades (no look-ahead)")
    print(f"  always on               {len(base):5d} trades avg {mean(r['ret'] for r in base):+6.1f}%   {halves(base, split)}")
    for lookback in (20, 50, 100):
        for thr in (-5.0, 0.0, 5.0):
            rows = switch(base, lookback, thr)
            print(f"  last {lookback:3d} > {thr:+4.0f}%        {len(rows):5d} trades avg {mean(r['ret'] for r in rows):+6.1f}%   "
                  f"{halves(rows, split)}")
    print("\n  by half-month, always on vs last 50 > 0%:")
    on = {id(r) for r in switch(base, 50, 0.0)}
    start = BOOST_START
    while start < base[-1]["t"]:
        end = start + 15.5 * 86400
        rows = [r for r in base if start <= r["t"] < end]
        taken = [r for r in rows if id(r) in on]
        print(f"    {datetime.fromtimestamp(start, tz=timezone.utc):%b %d}  all {mean(r['ret'] for r in rows):+6.1f}% "
              f"({len(rows)})   switched {mean(r['ret'] for r in taken):+6.1f}% ({len(taken)})")
        start = end


if __name__ == "__main__":
    main()
