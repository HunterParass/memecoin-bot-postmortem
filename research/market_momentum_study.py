"""Does momentum outside the coin help our BOOST trades? (Oct 3, Ideas #221)

In stocks and large coins, what went up over the last weeks tends to keep going (time-series momentum). Our
trade is a few minutes long on one tiny coin, but it could still lean on momentum around it. For every trade
today's rule made in the history (look at +15 s, small-buy climbs skipped; never-graduated coins at their real
share), measured before the buy, no look-ahead:

  sol_24h          SOL's return over the last 24 hours (hourly prices)
  sol_7d           SOL's return over the last 7 days (daily closes before the buy's day)
  sol_30d          SOL's return over the last 30 days
  heat             memecoin activity momentum: graduations of called coins in the last 24 h against the daily
                   average of the 7 days before (H1/H2 only: the call channel's coins)
  rule_last20      the rule's own momentum: the average of its last 20 trades closed before this buy (what the
                   shadow switch reads)

Each signal is split into thirds per period (H1 Jul-Aug, H2 Aug-Sep; the forward test F is 3 days, too short
for a market signal to vary) and counts only if the high third beats the low third the same way in both
periods, on the average without each third's best trade (a jackpot lands in one third at random).

  python research/market_momentum_study.py --forward data/fwd --climbs data/climb_trades --calls data/call_candles \\
      --grad data/calls_all/grad --sol-prices sol_daily.json --sol-hourly sol_hourly.json [--mayhem mayhem.json]
"""

from __future__ import annotations

import argparse
import bisect
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from coin_types_study import check_decision, features  # noqa: E402
from first_sight_study import REACT  # noqa: E402
from jackpot_capture_study import small  # noqa: E402
from realtime_entry_study import GP, candle_price, coins_touching_85, covers_touch, net  # noqa: E402

TS, WALLET, BUY, SOL, TOK = range(5)
SIGNALS = ("sol_24h", "sol_7d", "sol_30d", "heat", "rule_last20")


def series(path: str, hourly: bool):
    """price_at(t): the last price at or before t."""
    d = json.loads(Path(path).read_text())
    rows = sorted((int(k), v) for k, v in d.items()) if hourly else sorted((t / 1000, v) for t, v in d["prices"])
    ts = [t for t, _ in rows]

    def at(t: float) -> float | None:
        i = bisect.bisect_right(ts, t) - 1
        return rows[i][1] if i >= 0 else None
    return at


def trades(args) -> tuple[list[dict], dict]:
    may = json.loads(Path(args.mayhem).read_text()) if args.mayhem else {}
    population, downloaded = defaultdict(int), defaultdict(int)
    out = []
    for period, mint, cs, g, _ in coins_touching_85(args, may):
        key = (period, g is not None)
        population[key] += 1
        cf = Path(args.climbs) / f"{mint}.json"
        if not cf.exists():
            continue
        data = json.loads(cf.read_text())
        if g is None and not covers_touch(data, cs):
            continue
        downloaded[key] += 1
        tr = sorted((x for x in data["trades"] if x[TOK] > 0 and (g is None or x[TS] < g)), key=lambda x: x[TS])
        if not tr:
            continue
        times = [x[TS] for x in tr]
        prices = [x[SOL] / x[TOK] / GP for x in tr]
        i85 = next((i for i, p in enumerate(prices) if p >= 0.85), None)
        if not i85:
            continue
        dec = check_decision(times, prices, times[i85], g)
        if dec is None or small(features(tr, prices, i85, times[i85], 0)):
            continue
        t_buy = dec[0] + REACT
        ratios = [p / cp for t, p in zip(times, prices) if (cp := candle_price(cs, t))]
        k = st.median(ratios) if ratios else 1.0
        px = candle_price(cs, g + 300) if g is not None else candle_price(cs, t_buy + 7200) or cs[-1][4]
        if px is None:
            continue
        out.append({"period": period, "grad": g is not None, "t": t_buy, "ret": net(dec[1], px * k, g is not None),
                    "closed": g + 300 if g is not None else t_buy + 7200})
    return out, {key: population[key] / max(1, downloaded[key]) for key in population}


def add_signals(rows: list[dict], args) -> None:
    daily, hourly = series(args.sol_prices, False), series(args.sol_hourly, True)
    grads = sorted(json.loads(f.read_text())["created_at"] for f in Path(args.grad).glob("*.json"))
    by_close = sorted(rows, key=lambda r: r["closed"])
    closes = [r["closed"] for r in by_close]

    def ret(at, t, back):
        a, b = at(t - back), at(t)
        return (b / a - 1) * 100 if a and b else None

    for r in rows:
        t = r["t"]
        day = t - t % 86400                                   # the last daily close before the buy's day
        r["sol_24h"] = ret(hourly, t, 86400)
        r["sol_7d"] = ret(daily, day - 1, 7 * 86400)
        r["sol_30d"] = ret(daily, day - 1, 30 * 86400)
        if r["period"] in ("H1", "H2"):
            last = bisect.bisect_left(grads, t) - bisect.bisect_left(grads, t - 86400)
            week = (bisect.bisect_left(grads, t - 86400) - bisect.bisect_left(grads, t - 8 * 86400)) / 7
            r["heat"] = last / week if week else None
        prev = by_close[max(0, bisect.bisect_left(closes, t) - 20):bisect.bisect_left(closes, t)]
        r["rule_last20"] = st.mean(x["ret"] for x in prev) if len(prev) == 20 else None


def wavg(sel, weight, drop_best=False):
    if drop_best and len(sel) > 1:
        sel = sorted(sel, key=lambda r: r["ret"])[:-1]
    w = [weight[(r["period"], r["grad"])] for r in sel]
    return sum(r["ret"] * x for r, x in zip(sel, w)) / sum(w), sum(x for r, x in zip(sel, w) if r["grad"]) / sum(w)


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--forward", "--climbs", "--calls", "--grad", "--sol-prices", "--sol-hourly", "--mayhem"):
        ap.add_argument(a)
    args = ap.parse_args()
    rows, weight = trades(args)
    add_signals(rows, args)
    print(f"{len(rows)} trades of today's rule: " + ", ".join(f"{p} {sum(r['period'] == p for r in rows)}"
                                                             for p in ("H1", "H2", "F")))
    print("per third of each signal, per period: avg a trade (without its best trade) [graduated]")
    for sig in SIGNALS:
        cells, signs = [], []
        for p in ("H1", "H2"):
            sel = sorted((r for r in rows if r["period"] == p and r.get(sig) is not None), key=lambda r: r[sig])
            if len(sel) < 30:
                continue
            n = len(sel) // 3
            parts = (sel[:n], sel[n:-n], sel[-n:])
            stats = [wavg(x, weight) + wavg(x, weight, True)[:1] for x in parts]
            signs.append((stats[2][2] > stats[0][2]) - (stats[2][2] < stats[0][2]))
            cells.append(f"{p}: " + " | ".join(
                f"{lab} {x[0][sig]:+.3g}..{x[-1][sig]:+.3g}: {s[0]:+5.1f}% ({s[2]:+5.1f}%) [{s[1]:.0%}]"
                for lab, x, s in zip(("low", "mid", "high"), parts, stats)))
        flag = "same way in both" if len(signs) == 2 and signs[0] == signs[1] != 0 else "flips"
        print(f"  {sig} ({flag}):")
        for c in cells:
            print(f"     {c}")


if __name__ == "__main__":
    main()
