"""When perpetual-futures shorts are crowded (funding paid by shorts to longs), does buying the spot coin pay, at
Solana DEX costs? (Oct 26; research/BEYOND_MEMECOINS_OCT26.md, candidate "funding signal")

MECHANISM: a negative funding rate means short perpetual positions outnumber longs enough that shorts pay longs every
8 hours. Crowded shorts are forced buyers later (they close or get liquidated in a squeeze), and they pay to stay in.
A spot buyer is on the other side of nothing directly: the trade bets that the crowded side unwinds. The owner can't
trade futures (Kraken offers none to Canadian residents), but the signal is public and the spot coin trades on Jupiter.
Published: funding/basis predicts returns weakly and with sign changes across studies; no clean retail-tier evidence.

DATA: Binance USD-M perpetual funding history (data.binance.vision futures/um monthly fundingRate; 8-hourly at 00, 08,
16 UTC) and Binance spot 1-hour candles, BTCUSDT, ETHUSDT, SOLUSDT, Jan 2020 (SOL perp from Sep 2020) to Sep 2026.

THE RULE FAMILY (long only, one position per coin, fixed stake):
  the signal, at a funding print T (known at T):
    S1 the rate < 0;  S2 the rate <= -0.01% (a funding interval);
    S3 the rate <= the 5th percentile of that coin's previous 270 prints (90 days);  S4 the same at the 10th;
  the entry: the spot open at T + 1 h; the exit: the open HOLD hours later, HOLD in {24, 72, 168}: 12 versions.
COSTS: 0.10% a round trip primary (Jupiter, see research/seasonality_study.py); 0.80% stress (Kraken maker both ways).
MEASURED: net (gross minus costs) and excess (gross minus the coin's mean HOLD-hour return over every hour of the
same calendar month, minus costs).

PRE-REGISTERED (written before any result was read, Oct 26):
  TRAIN  entries and exits in Jan 2020 - Dec 2023: all 12 versions; the pick is the highest mean excess a trade among
         versions with 60+ trades, frozen in FROZEN before TEST is read.
  TEST   Jan 2024 - Sep 2026, read once on the frozen version: EDGE if net and excess both have 95% intervals
         (resampling whole calendar weeks) above 0; DRIFT if only net's is; NO EDGE otherwise.
  After the verdict, deciding nothing: the other versions on TEST, the stress cost, the best weeks' share, by coin.

  python research/funding_signal_study.py --download | --train | --test

RESULTS (run Oct 26; FROZEN written before --test ran; nothing committed, per the task)
  The data: SOLUSDT's funding interval is sometimes 4 h or 2 h (Binance shortens it in extremes), so S2's
  per-print threshold is stricter there; BTC and ETH are 8-hourly throughout. Funding was negative 14% of prints
  for BTC/ETH, 29% for SOL.
  TRAIN (Jan 2020 - Dec 2023), 12 versions at 0.10%: every excess positive in point, the strongest S2 (rate <=
  -0.01%) hold 168 h, 146 trades, excess +2.92% [+0.30, +5.78] (net +2.58% [-0.37, +6.01]) -> the pick.
  TEST (Jan 2024 - Sep 2026), frozen S2 hold 168 h, 67 trades (46 SOL): net -0.80% [-3.05, +1.46], excess -0.16%
  [-2.12, +1.77] -> NO EDGE. Total negative. Every one of the 12 versions on TEST has an interval spanning 0
  (excess -0.19% to +0.56% a trade).
  What it means: crowded-short funding predicted bounces in 2020-2023 (the 2021-2022 crashes) and not since. Variants
  tried: 12.
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

sys.path.insert(0, "research")
from beyond_common import (  # noqa: E402
    ci_str,
    concentration,
    download_funding,
    download_spot,
    load_funding,
    load_spot,
    ts,
    week_ci,
)

COINS = ("SOLUSDT", "BTCUSDT", "ETHUSDT")
TRAIN = (ts(2020), ts(2024))
TEST = (ts(2024), ts(2026, 10))
COST, STRESS = 0.0010, 0.0080
SIGNALS = ("S1 rate<0", "S2 rate<=-0.01%", "S3 <=5th pct of 90 d", "S4 <=10th pct of 90 d")
HOLDS = (24, 72, 168)
MIN_TRADES = 60
FROZEN: tuple[int, int] | None = (1, 168)   # TRAIN's pick (Oct 26): S2 rate <= -0.01%, hold 168 h


class Coin:
    def __init__(self, sym: str):
        a = load_spot(sym, "1h")
        self.t, self.o = a[:, 0], a[:, 1]
        self.pos = {int(t): i for i, t in enumerate(self.t)}
        self.month = [datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m") for t in self.t]
        f = load_funding(sym)
        self.ft, self.fr = f[:, 0], f[:, 1]
        self._drift = {}

    def drift(self, k: int, lo: float, hi: float) -> dict[str, float]:
        key = (k, lo, hi)
        if key not in self._drift:
            i = np.arange(len(self.t) - k)
            ok = (self.t[i + k] - self.t[i] == k * 3600) & (self.t[i] >= lo) & (self.t[i + k] < hi)
            by = defaultdict(list)
            for ii in i[ok]:
                by[self.month[ii]].append(self.o[ii + k] / self.o[ii] - 1)
            self._drift[key] = {m: float(np.mean(v)) for m, v in by.items()}
        return self._drift[key]

    def signal(self, s: int) -> np.ndarray:
        r = self.fr
        if s == 0:
            return r < 0
        if s == 1:
            return r <= -0.0001
        q = 5 if s == 2 else 10
        out = np.zeros(len(r), bool)
        for j in range(270, len(r)):
            out[j] = r[j] <= np.percentile(r[j - 270:j], q)
        return out

    def trades(self, s: int, hold: int, lo: float, hi: float, cache={}):
        key = (id(self), s)
        if key not in cache:
            cache[key] = self.signal(s)
        sig = cache[key]
        dr = self.drift(hold, lo, hi)
        out, busy_until = [], -1.0
        for j in np.nonzero(sig)[0]:
            t0 = int(self.ft[j]) + 3600
            t1 = t0 + hold * 3600
            if t0 < busy_until or not (lo <= t0 and t1 < hi):
                continue
            i, k = self.pos.get(t0), self.pos.get(t1)
            if i is None or k is None:
                continue
            out.append((t0, self.o[k] / self.o[i] - 1, dr.get(self.month[i], 0.0)))
            busy_until = t1
        return out


def evaluate(coins, s, hold, lo, hi, cost=COST):
    rows = [x for c in coins for x in c.trades(s, hold, lo, hi)]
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
            download_funding(s, (2019, 9), (2026, 9))
        return
    coins = [Coin(s) for s in COINS]
    for s, c in zip(COINS, coins):
        gaps = np.diff(c.ft)
        print(f"{s}: {len(c.ft)} funding prints {datetime.fromtimestamp(c.ft[0], timezone.utc):%Y-%m-%d} to "
              f"{datetime.fromtimestamp(c.ft[-1], timezone.utc):%Y-%m-%d}; intervals {np.unique(gaps)[:5] / 3600} h; "
              f"share < 0: {np.mean(c.fr < 0):.0%}")
    if a.train:
        res = []
        for s in range(len(SIGNALS)):
            for h in HOLDS:
                t, net, exc = evaluate(coins, s, h, *TRAIN)
                res.append((exc.mean() if len(t) >= MIN_TRADES else -9, s, h, t, net, exc))
        print(f"TRAIN (Jan 2020 - Dec 2023), costs {COST * 100:.2f}% a round trip:")
        for e, s, h, t, net, exc in res:
            print(f"   {SIGNALS[s]:22s} hold {h:3d} h: {len(t):4d} trades, net {ci_str(week_ci(t, net))}, "
                  f"excess {ci_str(week_ci(t, exc))}")
        best = max(res, key=lambda r: r[0])
        print(f"PICK: ({best[1]}, {best[2]}) = {SIGNALS[best[1]]}, hold {best[2]} h")
        return
    if a.test:
        assert FROZEN is not None, "freeze TRAIN's pick first"
        s, h = FROZEN
        t, net, exc = evaluate(coins, s, h, *TEST)
        n_ci, e_ci = week_ci(t, net), week_ci(t, exc)
        verdict = "EDGE" if n_ci[1] > 0 and e_ci[1] > 0 else "DRIFT" if n_ci[1] > 0 else "NO EDGE"
        print(f"TEST (Jan 2024 - Sep 2026), frozen {SIGNALS[s]}, hold {h} h: {len(t)} trades, won "
              f"{np.mean(net > 0):.0%}")
        print(f"   net {ci_str(n_ci)} a trade; excess {ci_str(e_ci)} -> {verdict}")
        _, ns, es = evaluate(coins, s, h, *TEST, cost=STRESS)
        print(f"   at {STRESS * 100:.2f}%: net {ci_str(week_ci(t, ns))}, excess {ci_str(week_ci(t, es))}")
        c = concentration(t, net)
        print(f"   total {c['total'] * 100:+.0f}% of a stake in {c['weeks']} weeks; best 5 weeks' share "
              f"{c['share_top']:.0%}; without them {c['mean_without_top'] * 100:+.2f}% a trade")
        print(f"   trades a month (3 coins): {len(t) / 33:.1f}; at US$1,000 a trade: "
              f"{net.mean() * len(t) / 33 * 1000:+.1f} US$ a month")
        for sym, coin in zip(COINS, coins):
            tt, nn, ee = evaluate([coin], s, h, *TEST)
            if len(tt):
                print(f"   {sym}: {len(tt)} trades, net {ci_str(week_ci(tt, nn))}, excess {ci_str(week_ci(tt, ee))}")
        print("AFTER THE VERDICT, deciding nothing: every version on TEST")
        for s2 in range(len(SIGNALS)):
            for h2 in HOLDS:
                tt, nn, ee = evaluate(coins, s2, h2, *TEST)
                if len(tt):
                    print(f"   {SIGNALS[s2]:22s} hold {h2:3d} h: {len(tt):4d} trades, net {ci_str(week_ci(tt, nn))}, "
                          f"excess {ci_str(week_ci(tt, ee))}")


if __name__ == "__main__":
    main()
