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

  SOLANA (pre-registered Oct 22, before any of these coins' results were read): could the bot trade it from its
  own wallet? The frozen rule (FROZEN, unchanged) on the Solana-native tokens Binance lists (SOLANA_NATIVE below:
  every one with a Binance USDT pair, whatever its history), which a Solana wallet swaps through Jupiter; none was in
  TRAIN, TEST or the 16 extra coins. All their hours from listing to Sep 2026. Costs 0.60% a round trip as the
  primary here (a Jupiter swap's fees and impact at a small size), 1.0% as the stress. Same verdicts: EDGE (net
  and excess both above 0), DRIFT, NO EDGE. Run once with --solana.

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
  TEST (Jan 2024 - Sep 2026, read once on Oct 22, after the freeze in 98ce052), the frozen version (12% drop, 24 h):
    226 trades, 66% won; net +2.14% a trade [+0.99, +3.19]; excess over the month's drift +2.48 [+1.36, +3.45].
    VERDICT: EDGE. At 0.60% costs: +1.84% [+0.69, +2.89], EDGE too.
    For context (deciding nothing): the same pattern as TRAIN, the bigger the drop the bigger the bounce. 3-5% drops
    lose after costs (-0.07 to -0.29% a trade at 6-24 h); 8%, 24 h +0.69 [+0.16, +1.25]; 12%, 72 h +3.60
    [+1.90, +5.18].
  AFTER THE VERDICT (--test --robust, and the collapse check below; deciding nothing):
  - Not one lucky week: the 226 trades fall in 43 weeks. The best 5 weeks make 57% of the profit (crash weeks:
    Feb-Mar 2024, Aug 2024, Dec 2024, Feb 2026); without them +1.20% a trade, without the best one +1.93%.
  - By year: 2024 +3.27% [+1.88, +4.51] (96 trades), 2025 +1.16% [-0.56, +2.68] (107), 2026 to Sep +1.94%
    [-3.43, +5.08] (23). Weaker after 2024: 2025 alone can't tell it from zero.
  - Every coin positive (BTC 2 trades, ETH 11, SOL 23, the alts 23-36 each).
  - Late: an hour late, +2.01% a trade [+0.98, +3.11]. Worst prices (bought at the entry hour's high, sold at the
    exit hour's low): -0.92% [-2.20, +0.34]. So it needs fills near the price when the signal fires; latency of an
    hour doesn't hurt, a bad fill inside a crash hour can.
  - Not the coins picked: 16 more coins, the next largest on Binance as of Jan 2024 (DOT, TRX, MATIC to its
    delisting, SHIB, UNI, ATOM, NEAR, BCH, ETC, FIL, APT, OP, ARB, ICP, INJ, SUI): TRAIN +1.44% [+0.58, +2.29] (1,275
    trades), TEST +1.37% [+0.31, +2.41] (630).
  - The account: one stake a coin (10 in all), idle cash earning nothing: +48% over 2.6 years (+16% a year), the
    worst drawdown -6% (booked at each exit, so a mark-to-market one is deeper), invested 2.3% of the time; holding
    the 10 coins equally did +28% over the same months.
  - The tail risk, a coin that collapses (not in either universe, which is the point): FTT in Nov 2022, 7 buys on
    the way down, -169% of a stake that month (-75%, -54%, -39% the worst), though +59% over 2021-2023 in all.
    LUNA in May 2022: three buys at -50%, -93%, -100%; its "wins" after that are bounces near zero while Binance had
    halted it, not real. A collapsing coin costs one to two stakes; with one stake a coin that is a few years of
    that coin's profit. A collapse rule (stop buying a coin far below its month's high, say) would need its own
    pre-registered test.
  SOLANA (pre-registered in b7e689c, read once Oct 22): the frozen rule on the 15 Solana-native tokens with Binance
  data (JUP, BONK, WIF, PYTH, JTO, RAY, W, BOME, TNSR, RENDER, ORCA, PNUT, KMNO, ME, TRUMP; MEW and POPCAT have no
  Binance spot data), every hour since listing, 1,270 trades: net -0.04% a trade [-0.74, +0.74] at 0.60% a round
  trip, excess over the month's drift +0.38 [-0.31, +1.10]. VERDICT: NO EDGE (at 1.0%: -0.44%, NO EDGE). By year,
  2024 +0.92%, 2025 -0.49%, 2026 -0.09%. The bounce is in the large exchange-traded coins, not in the tokens the
  bot's own wallet can swap; of the first ten only SOL, BTC and ETH (wrapped) trade on Solana with depth, 36 of the
  226 TEST trades, about 13 a year.
  THE NINTH OUTSIDE REVIEW (Oct 22), diagnostics only, the registered verdicts stand:
  - The split wasn't clean: the registered runs filtered the signal hour, so a Dec 31 signal could enter or exit in
    January, and the month's drift came from every bar. With the entry and exit inside each period and the drift
    from holds inside it too (--robust, clean_check): TRAIN picks the same rule; TEST is the same 226 trades,
    +2.14% a trade [+0.99, +3.19].
  - The excess was gross minus the gross drift; net of costs it is +2.18 points [+1.06, +3.15], still above 0.
    With 4-week blocks in place of weeks (crash episodes span weeks) the net's interval is [+1.07, +3.10].
  - Still true and not repaired: the ten coins are today's survivors, not a universe chosen as of 2020 (the 16
    extra coins chosen as of Jan 2024 and the FTT/LUNA checks are disclosures, not a repair); the "account" adds
    fixed stakes at exits, with no cash limit or marking of open losses, so it isn't an account simulation; a
    collapse cost is an observation, not a bound (the rule can re-enter a falling coin daily); and printing all 12
    versions on TEST used that period up for choosing between them.
  - The Solana check used Binance's prices of Solana tokens with a DEX-like cost, not trades on Solana, so it says
    the rule did nothing on those coins, not that the venue made the difference.
  - Published evidence is mixed: short-term reversal in crypto shows up mostly away from the largest coins, which
    tend to show daily momentum (Zaremba and coauthors); a contrarian response after large negative moves is found
    in some coins (Caporale and Plastun). Forced liquidations overwhelming buyers is a plausible mechanism, not one
    this study shows.
  What it means: a real, held-out bounce after sharp drops in large coins, the bigger the drop the bigger the
  bounce, likely forced selling (liquidations) overshooting (a mechanism, not shown here). It survives costs twice
  the base, an hour's delay and another 16 coins. It is concentrated in crash weeks, weaker in 2025, and needs good
  fills inside crash hours, and on Solana's own tokens it isn't there. Parked (Ideas #342). A forward paper check
needs no account (the prices are public), but at ~80 trades a year, clustered in crashes, a few months of paper only
checks the mechanics; it can't confirm the edge.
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


def load(s: str) -> list[tuple[float, float, float, float, float]]:
    """[(open time s, open, close, high, low)] in time order. Binance's archive switched to microseconds in Jan
    2025."""
    rows = {}
    for f in sorted(DATA.glob(f"{s}-*.csv")):
        for r in csv.reader(f.read_text().splitlines()):
            if not r or not r[0].isdigit():
                continue
            t = int(r[0])
            t = t / 1e6 if t > 1e14 else t / 1e3
            rows[t] = (t, float(r[1]), float(r[4]), float(r[2]), float(r[3]))
    return [rows[t] for t in sorted(rows)]


def month_of(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m")


def month_drift(bars, hold: int, lo: float = 0.0, hi: float = 1e12) -> dict[str, float]:
    """{month: the coin's mean HOLD-hour return from every hour's open in that month}, from holds that start and end
    inside [lo, hi) (the clean diagnostic's bounds; the registered run used every bar)."""
    by = defaultdict(list)
    for j in range(len(bars) - hold):
        if not (lo <= bars[j][0] and bars[j + hold][0] < hi):
            continue
        if bars[j + hold][0] - bars[j][0] == hold * 3600 and bars[j][1] > 0:
            by[month_of(bars[j][0])].append(bars[j + hold][1] / bars[j][1] - 1)
    return {k: sum(v) / len(v) for k, v in by.items()}


def trades(bars, drop: float, hold: int, lo: float, hi: float, late: int = 0,
           worst: bool = False, clean: bool = False) -> list[tuple[float, float, float]]:
    """[(entry time, gross return, the coin's mean HOLD-hour return that month)] for one coin, entries in [lo, hi).
    One position at a time. `late`: enter that many hours after the next open (latency); `worst`: buy at the entry
    hour's high and sell at the exit hour's low (the worst prices those hours traded at). `clean` (the ninth review's
    diagnostic): the entry and the exit both inside [lo, hi), and the month's drift from holds inside it too; the
    registered runs filtered the signal hour only, so a Dec 31 signal could enter or exit in January."""
    out = []
    n = len(bars)
    drift = month_drift(bars, hold, lo, hi) if clean else month_drift(bars, hold)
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
        e, x = i + 1 + late, i + 1 + late + hold
        if clean and x < n and not (lo <= bars[e][0] and bars[x][0] < hi):
            i += 1
            continue
        if bars[i][2] <= top * (1 - drop) and x < n:
            a = bars[e][3] if worst else bars[e][1]
            z = bars[x][4] if worst else bars[x][1]
            if bars[x][0] - bars[i + 1][0] == (late + hold) * 3600 and a > 0:
                out.append((bars[e][0], z / a - 1, drift.get(month_of(bars[e][0]), 0.0)))
                i = x
                continue
        i += 1
    return out


def week_ci(rows: list[tuple[float, float]], block_days: int = 7) -> tuple[float, float, float]:
    """(mean, 5th, 95th percentile) of the mean, resampling whole calendar blocks (weeks unless said)."""
    by = defaultdict(list)
    for t, v in rows:
        by[int(t // (block_days * 86400))].append(v)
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


SOLANA_NATIVE = ("JUP", "BONK", "WIF", "PYTH", "JTO", "RAY", "W", "BOME", "TNSR", "RENDER", "ORCA", "MEW", "POPCAT",
                 "PNUT", "KMNO", "ME", "TRUMP")   # Solana-native tokens with Binance USDT pairs (Oct 22)
EXTRA = ("DOT", "TRX", "MATIC", "SHIB", "UNI", "ATOM", "NEAR", "BCH", "ETC", "FIL", "APT", "OP", "ARB", "ICP",
         "INJ", "SUI")   # the next large coins on Binance as of Jan 2024 (none chosen by what happened after)


def robust(data, d: float, h: int) -> None:
    """After the verdict, deciding nothing: is the TEST result a few weeks, a few coins, coins known to have survived,
    or prices nobody could get?"""
    lo = TRAIN_END
    rows = [(s, t, g, r) for s in COINS for t, g, r in trades(data[s], d, h, lo, 1e12)]
    by_w = defaultdict(list)
    for s_, t, g, r in rows:
        by_w[int(t // (7 * 86400))].append(g - COST)
    weeks = sorted(by_w.items(), key=lambda kv: -sum(kv[1]))
    tot = sum(map(sum, by_w.values()))
    print(f"   {len(rows)} trades in {len(by_w)} weeks; the total {tot * 100:+.0f}% of a stake")
    for k in (1, 3, 5):
        keep = [v for _, vs in weeks[k:] for v in vs]
        print(f"   without the best {k} week(s) ({sum(sum(vs) for _, vs in weeks[:k]) / tot:.0%} of the total): "
              f"{len(keep)} trades, {sum(keep) / len(keep) * 100:+.2f}% a trade")
    for wk, vs in weeks[:5]:
        print(f"      week of {datetime.fromtimestamp(wk * 7 * 86400, timezone.utc):%Y-%m-%d}: {len(vs)} trades, "
              f"{sum(vs) * 100:+.0f}% of a stake")
    by_y, by_c = defaultdict(list), defaultdict(list)
    for s_, t, g, r in rows:
        by_y[datetime.fromtimestamp(t, timezone.utc).year].append((t, g - COST))
        by_c[s_].append(g - COST)
    for y, v in sorted(by_y.items()):
        m = week_ci(v)
        print(f"   {y}: {len(v):3d} trades, {m[0] * 100:+.2f}% a trade [{m[1] * 100:+.2f}, {m[2] * 100:+.2f}]")
    print("   by coin: " + ", ".join(f"{c} {len(v)} at {sum(v) / len(v) * 100:+.1f}%" for c, v in sorted(by_c.items())))
    for name, kw in (("an hour late", {"late": 1}), ("bought at the entry hour's high, sold at the exit hour's low",
                                                     {"worst": True})):
        rr = [(t, g - COST) for s_ in COINS for t, g, _ in trades(data[s_], d, h, lo, 1e12, **kw)]
        m = week_ci(rr)
        print(f"   {name}: {len(rr)} trades, {m[0] * 100:+.2f}% a trade [{m[1] * 100:+.2f}, {m[2] * 100:+.2f}]")
    # the account: one stake per coin (10 stakes in all), idle cash earning nothing, each trade booked at its exit
    pnl = sorted((t + h * 3600, g - COST) for s_, t, g, _ in rows)
    eq, peak, dd = 10.0, 10.0, 0.0
    for _, v in pnl:
        eq += v
        peak = max(peak, eq)
        dd = min(dd, eq / peak - 1)
    yrs = (pnl[-1][0] - lo) / (365.25 * 86400)
    hold = sum(data[s_][-1][2] / next(b for b in data[s_] if b[0] >= lo)[1] for s_ in COINS) / len(COINS) - 1
    print(f"   the account (one stake a coin, 10 in all, idle cash at 0%): {eq / 10 - 1:+.0%} over {yrs:.1f} years "
          f"({(eq / 10) ** (1 / yrs) - 1:+.0%} a year), worst drawdown {dd:.0%}, invested "
          f"{len(rows) * h / (len(COINS) * yrs * 8766):.1%} of the time; holding the 10 coins equally: {hold:+.0%}")
    extra = {s_: load(s_) for s_ in EXTRA}
    have = [s_ for s_ in EXTRA if extra[s_]]
    for label, a_, b_ in (("TRAIN", 0.0, TRAIN_END), ("TEST", TRAIN_END, 1e12)):
        rr = [(t, g - COST) for s_ in have for t, g, _ in trades(extra[s_], d, h, a_, b_)]
        if rr:
            m = week_ci(rr)
            print(f"   {len(have)} more coins (Jan 2024's next largest, delisted ones to their last day), {label}: "
                  f"{len(rr)} trades, {m[0] * 100:+.2f}% a trade [{m[1] * 100:+.2f}, {m[2] * 100:+.2f}]")


def clean_check(data, d: float, h: int) -> None:
    """The ninth review's diagnostic, deciding nothing (the registered verdict stands): the split with clean
    boundaries, TRAIN's pick again under it, the frozen version's TEST under it, the excess net of costs (the
    verdict's excess was gross minus the gross drift), and 4-week blocks for a longer dependence."""
    print("\n== DIAGNOSTIC (ninth review; the registered verdict stands): clean boundaries")
    best = None
    for dd in DROPS:
        for hh in HOLDS:
            rows = [x for s_ in COINS for x in trades(data[s_], dd, hh, 0.0, TRAIN_END, clean=True)]
            if len(rows) >= MIN_TRADES:
                e = sum(g - r for _, g, r in rows) / len(rows)
                if best is None or e > best[2]:
                    best = (dd, hh, e)
    print(f"   TRAIN's pick with clean boundaries: drop {best[0]:.0%}, hold {best[1]} h"
          + (" (the same as frozen)" if (best[0], best[1]) == (d, h) else f" (frozen: drop {d:.0%}, hold {h} h)"))
    rows = [x for s_ in COINS for x in trades(data[s_], d, h, TRAIN_END, 1e12, clean=True)]
    net = week_ci([(t, g - COST) for t, g, _ in rows])
    exc = week_ci([(t, g - r - COST) for t, g, r in rows])
    blk = week_ci([(t, g - COST) for t, g, _ in rows], block_days=28)
    print(f"   TEST, frozen version, clean: {len(rows)} trades; net {net[0] * 100:+.2f}% [{net[1] * 100:+.2f}, "
          f"{net[2] * 100:+.2f}]; excess net of costs {exc[0] * 100:+.2f} [{exc[1] * 100:+.2f}, {exc[2] * 100:+.2f}]; "
          f"net with 4-week blocks [{blk[1] * 100:+.2f}, {blk[2] * 100:+.2f}]")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--robust", action="store_true", help="after the verdict: concentration, years, coins, costs")
    ap.add_argument("--solana", action="store_true", help="the frozen rule on Solana-native tokens, once")
    a = ap.parse_args()
    global COINS
    if a.download:
        download()
        if a.robust:
            COINS = EXTRA
            download()
        if a.solana:
            COINS = SOLANA_NATIVE
            download()
        return
    if a.solana:
        COINS = tuple(c for c in SOLANA_NATIVE if load(c))
        data = {c: load(c) for c in COINS}
        d, h = FROZEN
        print(f"== SOLANA-NATIVE, the frozen rule (drop {d:.0%}, hold {h} h), every hour since listing; "
              f"{len(COINS)} coins with data: {', '.join(COINS)}")
        for cost, label in ((0.0060, "primary, 0.60%"), (0.0100, "stress, 1.0%")):
            v = version(data, d, h, 0.0, 1e12, cost=cost)
            print(f"   {label}: {fmt(v)} -> {verdict(v)}")
        rows = [(s_, t, g) for s_ in COINS for t, g, _ in trades(data[s_], d, h, 0.0, 1e12)]
        by = defaultdict(list)
        for s_, t, g in rows:
            by[s_].append(g - 0.0060)
        print("   by coin: " + ", ".join(f"{c} {len(v)} at {sum(v) / len(v) * 100:+.1f}%" for c, v in sorted(by.items())))
        by_y = defaultdict(list)
        for s_, t, g in rows:
            by_y[datetime.fromtimestamp(t, timezone.utc).year].append((t, g - 0.0060))
        for y, v in sorted(by_y.items()):
            m = week_ci(v)
            print(f"   {y}: {len(v):3d} trades, {m[0] * 100:+.2f}% a trade [{m[1] * 100:+.2f}, {m[2] * 100:+.2f}]")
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
    if a.robust:
        d, h = FROZEN
        print(f"\n== AFTER THE VERDICT (deciding nothing): drop {d:.0%}, hold {h} h, TEST")
        robust(data, d, h)
        clean_check(data, d, h)


if __name__ == "__main__":
    main()
