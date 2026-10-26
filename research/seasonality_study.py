"""Time-of-day and day-of-week effects in SOL, BTC and ETH: is there a window worth holding the coin in, at Solana DEX
costs? (Oct 26; research/BEYOND_MEMECOINS_OCT26.md, candidate "seasonality")

MECHANISM CLAIMED (by others): flows that recur on a clock, such as US ETF creations around the 4 pm ET fixing, the
8-hourly perpetual funding settlements (00, 08, 16 UTC), Asian vs US sessions, thin weekend books. Who would pay: the
flow traders who must trade at a fixed time. Published evidence on returns (not volume or volatility) is weak.

DATA: Binance spot 1-hour candles (data.binance.vision), BTCUSDT, ETHUSDT, SOLUSDT, Jan 2020 (SOL from Aug 2020) to
Sep 2026. All three trade on Solana (SOL; cbBTC/WBTC; wETH) through Jupiter, the cheapest venue the owner has.

THE RULE FAMILY (long only, one coin-trade per day per coin, flat in USDC otherwise):
  A. hour of day: buy at the open of UTC hour H, sell at the open K hours later; H in 0..23, K in {1, 2, 4, 8, 12}:
     120 versions, every day;
  B. day of week: buy at 00:00 UTC on weekday D, sell K hours later; D in Mon..Sun, K in {24, 48}: 14 versions.
  134 versions in all; the same version on all three coins (pooled, one trade per coin).
COSTS: primary 0.10% a round trip (a Jupiter SOL/USDC swap at $100-1,000 is ~1-3 bps a side by the live quotes in
research/dex_cex_leadlag_study.py, plus ~0.0001 SOL priority fee a transaction; 0.10% leaves room for a stale quote).
Stress: 0.80% (Kraken's entry-tier maker fee, 0.40% a side, Oct 26).
MEASURED: net = the trade's gross return minus costs; excess = gross minus the coin's mean K-hour return over every
hour of the same calendar month (what holding the coin earned then, signal or not) minus costs.

PRE-REGISTERED (written before any result was read, Oct 26):
  TRAIN  entries and exits in Jan 2020 - Dec 2023: all 134 versions; the pick is the highest mean excess a trade, and
         it is frozen in FROZEN below before TEST is read.
  TEST   entries and exits in Jan 2024 - Sep 2026, read once on the frozen version:
           EDGE     net and excess both have 95% intervals (resampling whole calendar weeks) above 0;
           DRIFT    net's interval above 0 but excess's isn't (holding the coin did it);
           NO EDGE  otherwise.
  After the verdict, deciding nothing: TRAIN's next four on TEST (did the ranking carry over?), the stress cost, the
  best weeks' share, and the expected dollars a month at US$1,000.

  python research/seasonality_study.py --download
  python research/seasonality_study.py --train
  python research/seasonality_study.py --test

RESULTS (run Oct 26; the freeze was written into FROZEN before --test ran; nothing committed, per the task)
  TRAIN (Jan 2020 - Dec 2023), 134 versions at 0.10%: only 4 had a positive mean excess after costs, the best
  +0.13% [-0.58, +0.78] (Wed 00:00 UTC, hold 24 h, 595 trades). Hour-of-day versions: every one's excess within
  +-0.25% a trade, none with an interval above 0. Nothing on TRAIN either; the pick is the least bad.
  TEST (Jan 2024 - Sep 2026), frozen Wed 00:00 UTC hold 24 h, 429 trades: net +0.46% [-0.11, +1.03], excess +0.36%
  [-0.17, +0.91] -> NO EDGE. At Kraken's maker 0.80%: -0.24%. The best 5 of 143 weeks make 83% of the total; without
  them +0.08% a trade. TRAIN's 2nd-5th picks on TEST: excess -0.17% to -0.03%.
  What it means: no time-of-day or day-of-week window in SOL/BTC/ETH carries over from one period to the next, as
  the published work on returns (not volume) suggested. Variants tried: 134.
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, "research")
from beyond_common import ci_str, concentration, download_spot, load_spot, ts, week_ci  # noqa: E402

COINS = ("SOLUSDT", "BTCUSDT", "ETHUSDT")
TRAIN = (ts(2020), ts(2024))
TEST = (ts(2024), ts(2026, 10))
COST, STRESS = 0.0010, 0.0080
HOURS, KS_A = range(24), (1, 2, 4, 8, 12)
DAYS, KS_B = range(7), (24, 48)
FROZEN: tuple[int, int, int | None] | None = (0, 24, 2)   # TRAIN's pick (Oct 26): Wed 00:00 UTC, hold 24 h
WD = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def versions():
    for h in HOURS:
        for k in KS_A:
            yield (h, k, None)
    for d in DAYS:
        for k in KS_B:
            yield (0, k, d)


def name(v) -> str:
    h, k, d = v
    return f"{WD[d]} 00:00 UTC, hold {k} h" if d is not None else f"{h:02d}:00 UTC, hold {k} h"


class Coin:
    def __init__(self, sym: str):
        a = load_spot(sym, "1h")
        self.t, self.o = a[:, 0], a[:, 1]
        self.pos = {int(t): i for i, t in enumerate(self.t)}
        self.month = np.array([datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m") for t in self.t])
        self._drift = {}

    def drift(self, k: int, lo: float, hi: float) -> dict[str, float]:
        """{month: mean K-hour return from every hour's open}, holds inside [lo, hi)."""
        key = (k, lo, hi)
        if key not in self._drift:
            i = np.arange(len(self.t) - k)
            ok = (self.t[i + k] - self.t[i] == k * 3600) & (self.t[i] >= lo) & (self.t[i + k] < hi)
            r = self.o[i + k][ok] / self.o[i][ok] - 1
            by = defaultdict(list)
            for m, x in zip(self.month[i][ok], r):
                by[m].append(x)
            self._drift[key] = {m: float(np.mean(v)) for m, v in by.items()}
        return self._drift[key]

    def trades(self, v, lo: float, hi: float):
        """[(entry time, gross, month drift)] with the entry and exit inside [lo, hi)."""
        h, k, d = v
        dr = self.drift(k, lo, hi)
        out = []
        day = (int(lo) // 86400) * 86400
        while day < hi:
            t0 = day + h * 3600
            wd = datetime.fromtimestamp(day, timezone.utc).weekday()
            if d is None or wd == d:
                i, j = self.pos.get(t0), self.pos.get(t0 + k * 3600)
                if i is not None and j is not None and t0 >= lo and t0 + k * 3600 < hi:
                    m = self.month[i]
                    out.append((t0, self.o[j] / self.o[i] - 1, dr.get(m, 0.0)))
            day += 86400
        return out


def evaluate(coins, v, lo, hi, cost=COST):
    rows = [x for c in coins for x in c.trades(v, lo, hi)]
    t = np.array([r[0] for r in rows])
    g = np.array([r[1] for r in rows])
    dr = np.array([r[2] for r in rows])
    return t, g - cost, g - dr - cost


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--train", action="store_true")
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.download:
        for s in COINS:
            download_spot(s, "1h", (2020, 1), (2026, 9))
        return
    coins = [Coin(s) for s in COINS]
    if a.train:
        res = []
        for v in versions():
            t, net, exc = evaluate(coins, v, *TRAIN)
            res.append((exc.mean(), v, len(t), net.mean()))
        res.sort(key=lambda r: -r[0])
        print(f"TRAIN (Jan 2020 - Dec 2023), {len(res)} versions, pooled over {', '.join(COINS)}, costs "
              f"{COST * 100:.2f}% a round trip. Top 15 by mean excess a trade:")
        for e, v, n, m in res[:15]:
            t, net, exc = evaluate(coins, v, *TRAIN)
            ci = week_ci(t, exc)
            print(f"   {name(v):28s} {n:5d} trades  net {m * 100:+.3f}%  excess {ci_str(ci, unit='%')}")
        print("   ...bottom 3:")
        for e, v, n, m in res[-3:]:
            print(f"   {name(v):28s} {n:5d} trades  net {m * 100:+.3f}%  excess {e * 100:+.3f}%")
        pos = sum(r[0] > 0 for r in res)
        print(f"   versions with a positive mean excess after costs: {pos} of {len(res)}")
        print(f"PICK: {res[0][1]} = {name(res[0][1])}")
        return
    if a.test:
        assert FROZEN is not None, "freeze TRAIN's pick first"
        v = FROZEN
        t, net, exc = evaluate(coins, v, *TEST)
        n_ci, e_ci = week_ci(t, net), week_ci(t, exc)
        verdict = ("EDGE" if n_ci[1] > 0 and e_ci[1] > 0 else "DRIFT" if n_ci[1] > 0 else "NO EDGE")
        print(f"TEST (Jan 2024 - Sep 2026), the frozen version {name(v)}: {len(t)} trades, "
              f"won {np.mean(net > 0):.0%}")
        print(f"   net {ci_str(n_ci)} a trade; excess over the month's drift {ci_str(e_ci)} -> {verdict}")
        _, net_s, exc_s = evaluate(coins, v, *TEST, cost=STRESS)
        print(f"   at the stress cost {STRESS * 100:.2f}%: net {ci_str(week_ci(t, net_s))}, "
              f"excess {ci_str(week_ci(t, exc_s))}")
        c = concentration(t, net)
        print(f"   total {c['total'] * 100:+.0f}% of a stake over {c['weeks']} weeks; best 5 weeks' share "
              f"{c['share_top']:.0%}; without them {c['mean_without_top'] * 100:+.3f}% a trade")
        per_month = net.mean() * len(t) / 33 / len(COINS)
        print(f"   one coin, US$1,000 a trade: {per_month * 1000:+.2f} US$ a month (mean net x trades a month)")
        for s, coin in zip(COINS, coins):
            tt, nn, ee = evaluate([coin], v, *TEST)
            print(f"   {s}: {len(tt)} trades, net {ci_str(week_ci(tt, nn))}, excess {ci_str(week_ci(tt, ee))}")
        print("AFTER THE VERDICT, deciding nothing: TRAIN's 2nd-5th picks on TEST")
        res = []
        for w in versions():
            tt, nn, ee = evaluate(coins, w, *TRAIN)
            res.append((ee.mean(), w))
        res.sort(key=lambda r: -r[0])
        for _, w in res[1:5]:
            tt, nn, ee = evaluate(coins, w, *TEST)
            print(f"   {name(w):28s} {len(tt):5d} trades  net {ci_str(week_ci(tt, nn))}  excess "
                  f"{ci_str(week_ci(tt, ee))}")


if __name__ == "__main__":
    main()
