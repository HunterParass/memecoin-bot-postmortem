"""Do big coins bounce back after a drop, by enough to pay for the trade? (Oct 21; the owner's question about a
"98.9% win rate" doubling bot, and the project's wider goal: trading as a whole, not only memecoins)

A simulation (research/STATUS.md, section 4) showed that doubling down adds no edge: it only turns many small wins
into a rare big loss. The one thing that could make a buy-the-dip bot pay is a real tendency to bounce back after a
drop. This tests that tendency directly, at a fixed size with no doubling, on real prices.

DATA: Binance spot, 1-hour candles (data.binance.vision's public monthly archive; no key, nothing private), for 10
large, liquid coins: BTC, ETH, SOL, BNB, XRP, DOGE, ADA, AVAX, LINK, LTC against USDT, Jan 2020 to Sep 2026.
Nothing here was looked at before this was written.

THE RULE (one position per coin at a time, a fixed stake, long only, as spot allows):
  - the signal: an hour's close at least DROP below the highest close of the 24 hours before it;
  - the entry: the next hour's open (nothing from the future);
  - the exit: the open HOLD hours later;
  - costs: 0.1% a side (Binance's base taker fee) plus 0.05% a side of slippage, 0.30% a round trip. A stress at
    0.60% (a Solana DEX swap's fees and impact at small size).
  DROP is one of 3%, 5%, 8% or 12%; HOLD one of 6, 24 or 72 hours: 12 versions.

WHAT IS MEASURED, per version: the mean net return a trade, and its EXCESS: the trade's gross return minus the same
coin's average HOLD-hour return over every hour of the same calendar month (what holding the coin then earned in that
time, whatever the signal). A positive net mean with no excess is the market's own drift, which holding earns
without the rule.
Intervals are 90%, resampling whole calendar weeks (a crash hits every coin at once, so trades in the same week
aren't independent).

PRE-REGISTERED (written before any result was read):
  TRAIN  Jan 2020 - Dec 2023: all 12 versions are read; the one with the highest mean EXCESS a trade (among those
         with 200+ trades) is chosen and frozen in FROZEN below, in a commit, before TEST is read.
  TEST   Jan 2024 - Sep 2026, read once, on the frozen version only (the other 11 are printed after it, for
         context, and decide nothing):
           EDGE     the net mean a trade AND the excess both have their 90% week-resampled intervals above 0;
           DRIFT    the net mean's interval is above 0 but the excess's isn't: the market went up, holding did that;
           NO EDGE  otherwise.
  At 0.60% costs the same verdict is printed beside it, as a stress; it doesn't change the verdict.

  python research/reversal_study.py --download     # ~810 monthly files, ~35 MB, resumable
  python research/reversal_study.py --train        # TRAIN only, and the pick
  python research/reversal_study.py --test         # TEST, once FROZEN is set

RESULTS
  TRAIN (Jan 2020 - Dec 2023, read Oct 22; net at 0.30% a round trip, excess over the month's drift, 90% intervals
  resampling weeks):
    drop  hold  trades  win   net a trade              excess
     3%    6 h  20,212  48%   -0.14 [-0.22, -0.06]   +0.06 [-0.00, +0.13]
     3%   24 h   7,435  51%   +0.19 [-0.07, +0.45]   +0.09 [-0.12, +0.31]
     3%   72 h   3,433  52%   +1.01 [+0.29, +1.75]   +0.24 [-0.33, +0.84]
     5%    6 h  11,072  50%   -0.08 [-0.20, +0.04]   +0.11 [+0.01, +0.22]
     5%   24 h   4,387  53%   +0.37 [-0.01, +0.76]   +0.24 [-0.09, +0.57]
     5%   72 h   2,423  53%   +1.16 [+0.34, +1.97]   +0.39 [-0.31, +1.07]
     8%    6 h   4,665  53%   +0.02 [-0.18, +0.23]   +0.21 [+0.03, +0.39]
     8%   24 h   2,032  58%   +0.88 [+0.33, +1.45]   +0.69 [+0.20, +1.21]
     8%   72 h   1,306  54%   +1.84 [+0.54, +3.17]   +0.97 [-0.07, +2.08]
    12%    6 h   1,703  59%   +0.36 [+0.03, +0.73]   +0.53 [+0.22, +0.86]
    12%   24 h     808  64%   +2.36 [+1.20, +3.58]   +2.05 [+1.07, +3.08]   <- the pick (FROZEN)
    12%   72 h     555  56%   +2.33 [+0.33, +4.42]   +1.30 [-0.49, +3.12]
  The bigger the drop, the bigger the bounce, in every hold. 2020-2023 holds the March 2020 crash, the 2021 boom,
  the May 2021 and 2022 crashes (LUNA, FTX). The pick is the best of 12 on the same data, so TRAIN flatters it;
  TEST decides.
  TEST: not read yet.
"""

from __future__ import annotations

import argparse
import csv
import io
import random
import sys
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

DATA = Path("data/reversal")
COINS = ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "ADA", "AVAX", "LINK", "LTC")
URL = "https://data.binance.vision/data/spot/monthly/klines/{s}USDT/1h/{s}USDT-1h-{y}-{m:02d}.zip"
FIRST, LAST = (2020, 1), (2026, 9)
TRAIN_END = datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp()
DROPS, HOLDS = (0.03, 0.05, 0.08, 0.12), (6, 24, 72)
LOOKBACK = 24
COST, STRESS = 0.0030, 0.0060
MIN_TRADES = 200
FROZEN: tuple[float, int] | None = (0.12, 24)   # TRAIN's pick (Oct 22), frozen in its own commit before TEST is read
BOOT = 2000


def months():
    y, m = FIRST
    while (y, m) <= LAST:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def download() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    for s in COINS:
        for y, m in months():
            f = DATA / f"{s}-{y}-{m:02d}.csv"
            if f.exists():
                continue
            try:
                with urllib.request.urlopen(URL.format(s=s, y=y, m=m), timeout=60) as r:
                    z = zipfile.ZipFile(io.BytesIO(r.read()))
            except Exception as exc:           # a coin listed later than Jan 2020 has no early months
                if "404" in str(exc):
                    f.write_text("")
                    continue
                print(f"{s} {y}-{m:02d}: {exc}", flush=True)
                continue
            f.write_bytes(z.read(z.namelist()[0]))
        print(f"{s} done", flush=True)


def load(s: str) -> list[tuple[float, float, float]]:
    """[(open time s, open, close)] in time order. Binance's archive switched to microseconds in Jan 2025."""
    rows = {}
    for f in sorted(DATA.glob(f"{s}-*.csv")):
        for r in csv.reader(f.read_text().splitlines()):
            if not r or not r[0].isdigit():
                continue
            t = int(r[0])
            t = t / 1e6 if t > 1e14 else t / 1e3
            rows[t] = (t, float(r[1]), float(r[4]))
    return [rows[t] for t in sorted(rows)]


def month_of(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m")


def month_drift(bars, hold: int) -> dict[str, float]:
    """{month: the coin's mean HOLD-hour return from every hour's open in that month}."""
    by = defaultdict(list)
    for j in range(len(bars) - hold):
        if bars[j + hold][0] - bars[j][0] == hold * 3600 and bars[j][1] > 0:
            by[month_of(bars[j][0])].append(bars[j + hold][1] / bars[j][1] - 1)
    return {k: sum(v) / len(v) for k, v in by.items()}


def trades(bars, drop: float, hold: int, lo: float, hi: float) -> list[tuple[float, float, float]]:
    """[(entry time, gross return, the coin's mean HOLD-hour return that month)] for one coin, entries in [lo, hi).
    One position at a time."""
    out = []
    n = len(bars)
    drift = month_drift(bars, hold)
    i = LOOKBACK
    while i < n - hold - 1:
        t = bars[i][0]
        if not lo <= t < hi:
            i += 1
            continue
        # consecutive hours only: a gap in the archive breaks the look-back
        if bars[i][0] - bars[i - LOOKBACK][0] != LOOKBACK * 3600:
            i += 1
            continue
        top = max(b[2] for b in bars[i - LOOKBACK:i])
        if bars[i][2] <= top * (1 - drop):
            a, z = bars[i + 1][1], bars[i + 1 + hold][1]
            if bars[i + 1 + hold][0] - bars[i + 1][0] == hold * 3600 and a > 0:
                out.append((bars[i + 1][0], z / a - 1, drift.get(month_of(bars[i + 1][0]), 0.0)))
                i += 1 + hold
                continue
        i += 1
    return out


def week_ci(rows: list[tuple[float, float]]) -> tuple[float, float, float]:
    """(mean, 5th, 95th percentile) of the mean, resampling whole calendar weeks."""
    by = defaultdict(list)
    for t, v in rows:
        by[int(t // (7 * 86400))].append(v)
    groups = list(by.values())
    mean = sum(map(sum, groups)) / sum(map(len, groups))
    rng, ms = random.Random(1), []
    for _ in range(BOOT):
        pick = [rng.choice(groups) for _ in groups]
        ms.append(sum(map(sum, pick)) / sum(map(len, pick)))
    ms.sort()
    return mean, ms[int(.05 * BOOT)], ms[int(.95 * BOOT) - 1]


def version(data, drop, hold, lo, hi, cost=COST) -> dict:
    rows = [x for s in COINS for x in trades(data[s], drop, hold, lo, hi)]
    if not rows:
        return {"n": 0}
    net = week_ci([(t, g - cost) for t, g, _ in rows])
    exc = week_ci([(t, g - r) for t, g, r in rows])
    win = sum(g - cost > 0 for _, g, _ in rows) / len(rows)
    return {"n": len(rows), "net": net, "exc": exc, "win": win}


def fmt(v: dict) -> str:
    if not v["n"]:
        return "no trades"
    n, e = v["net"], v["exc"]
    return (f"{v['n']:5d} trades, win {v['win']:4.0%}; net {n[0] * 100:+.2f}% a trade [{n[1] * 100:+.2f}, "
            f"{n[2] * 100:+.2f}]; excess over the month's drift {e[0] * 100:+.2f} [{e[1] * 100:+.2f}, {e[2] * 100:+.2f}]")


def verdict(v: dict) -> str:
    if v["n"] and v["net"][1] > 0 and v["exc"][1] > 0:
        return "EDGE"
    if v["n"] and v["net"][1] > 0:
        return "DRIFT"
    return "NO EDGE"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.download:
        download()
        return
    data = {s: load(s) for s in COINS}
    for s in COINS:
        if data[s]:
            print(f"   {s:<5} {len(data[s]):6d} hours, {datetime.fromtimestamp(data[s][0][0], timezone.utc):%Y-%m-%d}"
                  f" to {datetime.fromtimestamp(data[s][-1][0], timezone.utc):%Y-%m-%d}")
    if a.train:
        print(f"\n== TRAIN, Jan 2020 - Dec 2023 (costs {COST:.2%} a round trip)")
        best = None
        for d in DROPS:
            for h in HOLDS:
                v = version(data, d, h, 0.0, TRAIN_END)
                print(f"   drop {d:4.0%}, hold {h:2d} h: {fmt(v)}")
                if v["n"] >= MIN_TRADES and (best is None or v["exc"][0] > best[2]):
                    best = (d, h, v["exc"][0])
        print(f"\n   the pick (highest mean excess, {MIN_TRADES}+ trades): drop {best[0]:.0%}, hold {best[1]} h"
              if best else "\n   no version has enough trades")
        return
    if a.test:
        if FROZEN is None:
            sys.exit("FROZEN isn't set: run --train, freeze its pick in a commit, then --test")
        d, h = FROZEN
        v = version(data, d, h, TRAIN_END, 1e12)
        s = version(data, d, h, TRAIN_END, 1e12, cost=STRESS)
        print(f"\n== TEST, Jan 2024 - Sep 2026, the frozen version: drop {d:.0%}, hold {h} h")
        print(f"   {fmt(v)}\n   VERDICT: {verdict(v)}")
        print(f"   at {STRESS:.2%} costs (stress, not deciding): {fmt(s)} -> {verdict(s)}")
        print("\n   the other versions, for context only:")
        for dd in DROPS:
            for hh in HOLDS:
                if (dd, hh) != (d, h):
                    print(f"   drop {dd:4.0%}, hold {hh:2d} h: {fmt(version(data, dd, hh, TRAIN_END, 1e12))}")


if __name__ == "__main__":
    main()
