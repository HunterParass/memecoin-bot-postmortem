"""A calm second strategy? Trend following on SOL, BTC and ETH, daily (Oct 5, Ideas #240).

research/EXTERNAL_STRATEGIES.md (#221): the best-documented predictable strategy is time-series momentum (trend
following) on big liquid markets. Before building a shadow book that would need months of daily signals, the
same rules can be replayed on the daily closes since mid-2021 (Coinbase, public). Textbook settings only, chosen
before looking, so nothing is tuned to this history:

  hold        buy and hold
  ma50        hold while the close is above its 50-day average, cash below
  ma200       the same with the 200-day average
  tsmom30     hold while the last 30 days' return is positive
  donchian    buy when the close makes a new 20-day high, sell on a new 10-day low (the "turtle" rule)

Signals use the close; the trade happens at the next day's close (no peeking). Each switch pays 0.3% (a spot swap
on Jupiter plus slippage on a small amount). Cash earns nothing. Results per asset for the whole period, each
calendar year, and the two halves: return, worst drawdown, time in the market, switches a year.

  python research/sol_trend_study.py --out data/daily
"""

from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ASSETS = ("SOL-USD", "BTC-USD", "ETH-USD")
START = datetime(2021, 6, 1, tzinfo=timezone.utc)
COST = 0.003


def download(product: str, folder: Path) -> list[tuple[int, float]]:
    f = folder / f"{product}.json"
    if f.exists() and time.time() - f.stat().st_mtime < 86400:
        return [tuple(x) for x in json.loads(f.read_text())]
    rows: dict[int, float] = {}
    t = int(START.timestamp())
    with httpx.Client(headers={"User-Agent": "Mozilla/5.0"}, timeout=30) as c:
        while t < time.time():
            end = min(t + 299 * 86400, int(time.time()))
            r = c.get(f"https://api.exchange.coinbase.com/products/{product}/candles",
                      params={"granularity": 86400, "start": datetime.fromtimestamp(t, timezone.utc).isoformat(),
                              "end": datetime.fromtimestamp(end, timezone.utc).isoformat()})
            r.raise_for_status()
            for ts, _low, _high, _open, close, _vol in r.json():
                rows[int(ts)] = float(close)
            t = end + 86400
            time.sleep(0.4)
    out = sorted(rows.items())
    folder.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out))
    return out


def positions(closes: list[float], rule: str) -> list[int]:
    """1 = hold at day i's close (decided on day i-1's close or earlier), 0 = cash."""
    n, pos, want = len(closes), [0] * len(closes), 0
    for i in range(1, n):
        j = i - 1                                # decide on yesterday's close, trade at today's
        c = closes[j]
        if rule == "hold":
            want = 1
        elif rule in ("ma50", "ma200"):
            k = 50 if rule == "ma50" else 200
            want = int(j >= k and c > sum(closes[j - k + 1:j + 1]) / k) if j >= k else 0
        elif rule == "tsmom30":
            want = int(j >= 30 and c > closes[j - 30])
        elif rule == "donchian":
            if j >= 20 and c > max(closes[j - 20:j]):
                want = 1
            elif j >= 10 and c < min(closes[j - 10:j]):
                want = 0
        pos[i] = want
    return pos


def run(closes: list[float], pos: list[int], a: int, b: int) -> dict:
    """Equity over days a..b (inclusive), holding pos[i] through day i -> i+1."""
    eq, peak, dd, switches, held, rets = 1.0, 1.0, 0.0, 0, 0, []
    for i in range(a, b):
        if i > a and pos[i] != pos[i - 1] or i == a and pos[i]:
            eq *= 1 - COST
            switches += 1
        r = closes[i + 1] / closes[i] - 1 if pos[i] else 0.0
        eq *= 1 + r
        rets.append(r)
        held += pos[i]
        peak = max(peak, eq)
        dd = max(dd, 1 - eq / peak)
    days = max(1, b - a)
    mu = sum(rets) / len(rets) if rets else 0.0
    sd = math.sqrt(sum((x - mu) ** 2 for x in rets) / len(rets)) if rets else 0.0
    return {"ret": eq - 1, "dd": dd, "in": held / days, "sw": switches / days * 365,
            "sharpe": mu / sd * math.sqrt(365) if sd else 0.0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/daily")
    args = ap.parse_args()
    rules = ("hold", "ma50", "ma200", "tsmom30", "donchian")
    for product in ASSETS:
        data = download(product, Path(args.out))
        ts = [t for t, _ in data]
        closes = [c for _, c in data]
        day = lambda i: datetime.fromtimestamp(ts[i], timezone.utc).strftime("%Y-%m-%d")  # noqa: E731
        print(f"\n{product}: {len(closes)} days, {day(0)} .. {day(-1)}, {closes[0]:,.2f} -> {closes[-1]:,.2f}")
        pos = {r: positions(closes, r) for r in rules}
        start = 200                                      # every rule has its history from here
        mid = (start + len(closes) - 1) // 2
        years = sorted({day(i)[:4] for i in range(start, len(closes))})
        spans = [("whole", start, len(closes) - 1), (f"1st half to {day(mid)}", start, mid),
                 ("2nd half", mid, len(closes) - 1)]
        for y in years:
            idx = [i for i in range(start, len(closes)) if day(i)[:4] == y]
            spans.append((y, idx[0], min(idx[-1] + 1, len(closes) - 1)))
        print(f"   {'':22s}" + "".join(f"{r:>24s}" for r in rules))
        for name, a, b in spans:
            cells = []
            for r in rules:
                m = run(closes, pos[r], a, b)
                cells.append(f"{m['ret']:+8.0%} dd {m['dd']:3.0%} in {m['in']:3.0%}")
            print(f"   {name:22s}" + "".join(f"{c:>24s}" for c in cells))
        m = {r: run(closes, pos[r], start, len(closes) - 1) for r in rules}
        print("   whole period, Sharpe (yearly) / switches a year: "
              + ", ".join(f"{r} {m[r]['sharpe']:.2f} / {m[r]['sw']:.0f}" for r in rules))


if __name__ == "__main__":
    main()
