"""When US buyers pay more on Coinbase than the rest of the world pays on Binance, does the coin keep rising long
enough to pay a spot buyer? (Oct 26; research/BEYOND_MEMECOINS_OCT26.md, candidate "Coinbase premium")

MECHANISM (as traders tell it; the published evidence is practitioner charts, not a held-out study): Coinbase is where
US money enters (spot ETF creations clear through Coinbase Prime; US retail). Persistent US buying lifts Coinbase's
price over Binance's until arbitrageurs move coins; if that flow persists for hours to days, the premium flags demand
that hasn't finished. Who pays: the flow buyers, who are slow and price-insensitive. Long-only spot on Jupiter.

DATA: Coinbase Exchange 1-hour candles (api.exchange.coinbase.com; SOL-USD, BTC-USD, ETH-USD and USDT-USD), Binance
spot 1-hour candles (SOLUSDT, BTCUSDT, ETHUSDT; data.binance.vision), Jun 2021 - Sep 2026.
  premium(hour) = Coinbase coin-USD close / (Binance coinUSDT close x Coinbase USDT-USD close) - 1.

THE RULE FAMILY (long only, one position per coin):
  P = the premium averaged over the last W hours, W in {6, 24};
  signal at an hour's close: P above the Q-th percentile of the coin's hourly premiums over the previous 30 days,
  Q in {80, 90, 95}; entry at the next hour's open (Binance), exit HOLD hours later, HOLD in {24, 72}: 12 versions.
COSTS: 0.10% a round trip primary (Jupiter); 0.80% stress (Kraken maker both ways).
MEASURED: net and excess (gross minus the coin's mean HOLD-hour return over every hour of the same month, minus costs).

PRE-REGISTERED (written before any result was read, Oct 26):
  TRAIN  entries and exits Jul 2021 - Dec 2023: all 12 versions; the pick is the highest mean excess a trade among
         versions with 60+ trades, frozen in FROZEN.
  TEST   Jan 2024 - Sep 2026, read once: EDGE if net and excess both have 95% intervals (resampling whole calendar
         weeks) above 0; DRIFT if only net's; NO EDGE otherwise.
  After the verdict, deciding nothing: every version on TEST, the stress cost, the best weeks' share, by coin.

  python research/coinbase_premium_study.py --download | --train | --test

RESULTS (run Oct 26; FROZEN written before --test ran; nothing committed, per the task)
  The premium (bps, hourly): SOL 5th-95th -4.5 to +6.9, BTC -2.2 to +3.0, ETH -2.3 to +2.9; medians +0.3 to +0.4.
  TRAIN (Jul 2021 - Dec 2023), 12 versions at 0.10%: excess -0.53% to +1.39% a trade, no interval above 0; pick
  W 6 h, Q 80, hold 72 h (484 trades, excess +0.30% [-0.50, +1.09]).
  TEST (Jan 2024 - Sep 2026), frozen, 557 trades, 55% won: net +0.76% [+0.10, +1.38], excess +0.44% [-0.13, +0.98]
  -> DRIFT (the net's interval clears 0 only with the market's rise in it). At 0.80%: net +0.06%, excess -0.26%.
  Best 5 of 138 weeks: 47% of the total; without them +0.42%. By coin: SOL excess +0.11%, BTC +0.27%, ETH +0.95%
  [+0.14, +1.75].
  After the verdict, deciding nothing: all 12 versions have a positive excess on TEST (+0.09% to +1.82%; one,
  W 6 Q 90 hold 24 h, +0.52% [+0.20, +0.85]); the frozen version by year: excess 2021H2 +0.30, 2022 +0.00, 2023
  +0.71, 2024 +0.71, 2025 +0.44, 2026 +0.15 (every year's interval spans 0). Consistent in sign, small, fading, and
  not specific to the spot-ETF era (2023 was as strong as 2024).
  Not momentum in disguise (deciding nothing): the premium fires after modest rises (the past 6 h +0.24% SOL,
  +0.52% BTC, +0.37% ETH, against ~+0.02% overall), but a momentum twin (the past 6 h return above its 30-day 80th
  percentile, hold 72 h) on TEST: 863 trades, excess -0.05% [-0.51, +0.40]; only 185 of the 557 premium trades start
  within 6 h of a twin's entry.
  Late fills don't matter (deciding nothing): entered 1 h late, excess +0.45% [-0.09, +0.98]; 3 h late +0.49%
  [-0.04, +1.03]. A slow bot loses nothing.
  What it means: a lead, not an edge. Worth at most a forward paper test at Jupiter costs; dead at exchange fees.
  Variants tried: 12.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np

sys.path.insert(0, "research")
from beyond_common import ci_str, concentration, load_spot, ts, week_ci  # noqa: E402

CB_DIR = Path("data/beyond/coinbase")
PAIRS = {"SOL": ("SOL-USD", "SOLUSDT"), "BTC": ("BTC-USD", "BTCUSDT"), "ETH": ("ETH-USD", "ETHUSDT")}
TRAIN = (ts(2021, 7), ts(2024))
TEST = (ts(2024), ts(2026, 10))
COST, STRESS = 0.0010, 0.0080
WS, QS, HOLDS = (6, 24), (80, 90, 95), (24, 72)
MIN_TRADES = 60
FROZEN: tuple[int, int, int] | None = (6, 80, 72)   # TRAIN's pick (Oct 26)


def cb_download(product: str) -> None:
    CB_DIR.mkdir(parents=True, exist_ok=True)
    f = CB_DIR / f"{product}-1h.json"
    if f.exists():
        return
    c = httpx.Client(timeout=30)
    rows = {}
    t = int(ts(2021, 5, 1))
    end = int(ts(2026, 10, 1))
    while t < end:
        t2 = min(t + 300 * 3600, end)
        for attempt in range(5):
            r = c.get(f"https://api.exchange.coinbase.com/products/{product}/candles",
                      params={"granularity": 3600, "start": datetime.fromtimestamp(t, timezone.utc).isoformat(),
                              "end": datetime.fromtimestamp(t2, timezone.utc).isoformat()})
            if r.status_code == 200:
                break
            time.sleep(1 + attempt)
        for tt, lo, hi, op, cl, vol in r.json():
            rows[int(tt)] = (int(tt), op, cl)
        t = t2
        time.sleep(0.15)
    f.write_text(json.dumps([rows[k] for k in sorted(rows)]))
    print(product, len(rows), "hours")


def cb_load(product: str) -> dict[int, float]:
    return {int(t): cl for t, op, cl in json.loads((CB_DIR / f"{product}-1h.json").read_text())}


class Coin:
    def __init__(self, coin: str, usdt: dict[int, float]):
        cbp, bnp = PAIRS[coin]
        a = load_spot(bnp, "1h")
        self.t, self.o, self.c = a[:, 0].astype(int), a[:, 1], a[:, 4]
        self.pos = {int(t): i for i, t in enumerate(self.t)}
        cb = cb_load(cbp)
        # the premium at each Binance hour (NaN where Coinbase or USDT-USD has no candle)
        self.prem = np.array([cb[t] / (c * usdt[t]) - 1 if t in cb and t in usdt else np.nan
                              for t, c in zip(self.t, self.c)])
        self.month = [datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m") for t in self.t]
        self._drift = {}

    def drift(self, k: int, lo: float, hi: float) -> dict[str, float]:
        key = (k, lo, hi)
        if key not in self._drift:
            by = defaultdict(list)
            for i in range(len(self.t) - k):
                if self.t[i + k] - self.t[i] == k * 3600 and lo <= self.t[i] and self.t[i + k] < hi:
                    by[self.month[i]].append(self.o[i + k] / self.o[i] - 1)
            self._drift[key] = {m: float(np.mean(v)) for m, v in by.items()}
        return self._drift[key]

    def signal(self, w: int, q: int) -> np.ndarray:
        p = self.prem
        n = len(p)
        avg = np.full(n, np.nan)
        cs = np.nancumsum(np.nan_to_num(p))
        cnt = np.cumsum(~np.isnan(p))
        for i in range(w, n):
            k = cnt[i] - cnt[i - w]
            if k >= w * 0.75:
                avg[i] = (cs[i] - cs[i - w]) / k
        sig = np.zeros(n, bool)
        for i in range(720, n):
            past = p[i - 720:i]
            past = past[~np.isnan(past)]
            if len(past) > 500 and not np.isnan(avg[i]):
                sig[i] = avg[i] > np.percentile(past, q)
        return sig

    def trades(self, w, q, hold, lo, hi, cache={}):
        key = (id(self), w, q)
        if key not in cache:
            cache[key] = self.signal(w, q)
        sig = cache[key]
        dr = self.drift(hold, lo, hi)
        out, free = [], -1
        for i in np.nonzero(sig)[0]:
            e = i + 1
            if e >= len(self.t):
                break
            t0 = int(self.t[e])
            if t0 < free or not lo <= t0 or t0 + hold * 3600 >= hi:
                continue
            x = self.pos.get(t0 + hold * 3600)
            if x is None:
                continue
            out.append((t0, self.o[x] / self.o[e] - 1, dr.get(self.month[e], 0.0)))
            free = t0 + hold * 3600
        return out


def evaluate(coins, w, q, h, lo, hi, cost=COST):
    rows = [x for c in coins for x in c.trades(w, q, h, lo, hi)]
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
        for p in ("USDT-USD", "SOL-USD", "BTC-USD", "ETH-USD"):
            cb_download(p)
        return
    usdt = cb_load("USDT-USD")
    coins = {k: Coin(k, usdt) for k in PAIRS}
    for k, c in coins.items():
        p = c.prem[~np.isnan(c.prem)] * 1e4
        print(f"{k}: {len(p)} hours with a premium; bps 5th {np.percentile(p, 5):+.1f}, median {np.median(p):+.1f}, "
              f"95th {np.percentile(p, 95):+.1f}")
    cl = list(coins.values())
    if a.train:
        res = []
        for w in WS:
            for q in QS:
                for h in HOLDS:
                    t, net, exc = evaluate(cl, w, q, h, *TRAIN)
                    res.append((exc.mean() if len(t) >= MIN_TRADES else -9, (w, q, h)))
                    print(f"   W {w:2d} h, Q {q}, hold {h} h: {len(t):4d} trades, net {ci_str(week_ci(t, net))}, "
                          f"excess {ci_str(week_ci(t, exc))}")
        print(f"PICK: {max(res)[1]}")
        return
    if a.test:
        assert FROZEN is not None
        w, q, h = FROZEN
        t, net, exc = evaluate(cl, w, q, h, *TEST)
        n_ci, e_ci = week_ci(t, net), week_ci(t, exc)
        verdict = "EDGE" if n_ci[1] > 0 and e_ci[1] > 0 else "DRIFT" if n_ci[1] > 0 else "NO EDGE"
        print(f"TEST (Jan 2024 - Sep 2026), frozen W {w} h, Q {q}, hold {h} h: {len(t)} trades, won "
              f"{np.mean(net > 0):.0%}")
        print(f"   net {ci_str(n_ci)} a trade; excess {ci_str(e_ci)} -> {verdict}")
        _, ns, es = evaluate(cl, w, q, h, *TEST, cost=STRESS)
        print(f"   at {STRESS * 100:.2f}%: net {ci_str(week_ci(t, ns))}, excess {ci_str(week_ci(t, es))}")
        c = concentration(t, net)
        print(f"   total {c['total'] * 100:+.0f}% of a stake in {c['weeks']} weeks; best 5 weeks' share "
              f"{c['share_top']:.0%}; without them {c['mean_without_top'] * 100:+.2f}% a trade")
        monthly = net.mean() * len(t) / 33 * 1000
        print(f"   {len(t) / 33:.1f} trades a month (3 coins); at US$1,000 a trade {monthly:+.1f}"
              f" US$ a month")
        for k, coin in coins.items():
            tt, nn, ee = evaluate([coin], w, q, h, *TEST)
            if len(tt):
                print(f"   {k}: {len(tt)} trades, net {ci_str(week_ci(tt, nn))}, excess {ci_str(week_ci(tt, ee))}")
        print("AFTER THE VERDICT, deciding nothing: every version on TEST")
        for w2 in WS:
            for q2 in QS:
                for h2 in HOLDS:
                    tt, nn, ee = evaluate(cl, w2, q2, h2, *TEST)
                    print(f"   W {w2:2d} h, Q {q2}, hold {h2} h: {len(tt):4d} trades, net {ci_str(week_ci(tt, nn))}, "
                          f"excess {ci_str(week_ci(tt, ee))}")


if __name__ == "__main__":
    main()
