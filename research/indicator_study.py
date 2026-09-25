"""Classic chart signals on real graduations: RSI, support bounces and candlestick patterns.

Popular advice says to time memecoin entries with RSI, support/resistance and candlestick
patterns. This runs each as an entry rule through the same candle backtester as the bot's
own rules (same exits, same costs, compared with random entries on the same pools):

  python research/indicator_study.py --dir data/calls/graduated

Results are in research/REAL_DATA_RESULTS.md.
"""

from __future__ import annotations

import argparse
import random
from dataclasses import dataclass, field

from memebot.backtest.candles import C, H, L, O, V, MigrationRule, backtest_pools, load_dir
from memebot.config import Config, TakeProfitLevel


def rsi(closes: list[float], n: int = 14) -> list[float]:
    """Wilder's RSI; 50 until there's enough data."""
    out = [50.0] * len(closes)
    gain = loss = 0.0
    for i in range(1, len(closes)):
        ch = closes[i] - closes[i - 1]
        g, lo = max(ch, 0.0), max(-ch, 0.0)
        if i <= n:
            gain += g / n
            loss += lo / n
            if i < n:
                continue
        else:
            gain = (gain * (n - 1) + g) / n
            loss = (loss * (n - 1) + lo) / n
        out[i] = 100.0 if loss == 0 else 100 - 100 / (1 + gain / loss)
    return out


def enough_volume(c, i, usd=2_000.0) -> bool:
    return sum(x[V] for x in c[max(0, i - 4) : i + 1]) >= usd


@dataclass
class RsiBounce:
    """RSI dips under `oversold`, then crosses back above it: "buy when oversold"."""

    oversold: float = 30.0
    n: int = 14
    confirmations: int = 1
    lookback_long: int = 20
    _r: list[float] = field(default_factory=list)

    def prepare(self, ph) -> bool:
        self._r = rsi([x[C] for x in ph.candles], self.n)
        return True

    def signal(self, c, i) -> bool:
        return self._r[i - 1] < self.oversold <= self._r[i] and enough_volume(c, i)


@dataclass
class RsiStrength:
    """The opposite reading: RSI crossing above 50 = momentum turning up."""

    level: float = 50.0
    n: int = 14
    confirmations: int = 1
    lookback_long: int = 20
    _r: list[float] = field(default_factory=list)

    def prepare(self, ph) -> bool:
        self._r = rsi([x[C] for x in ph.candles], self.n)
        return True

    def signal(self, c, i) -> bool:
        return self._r[i - 1] < self.level <= self._r[i] and enough_volume(c, i)


@dataclass
class SupportBounce:
    """Price comes back to the lowest low of the last `window` minutes (support), holds it,
    and closes green: "buy at support"."""

    window: int = 60
    touch_pct: float = 3.0
    confirmations: int = 1
    lookback_long: int = 61

    def prepare(self, ph) -> bool:
        return True

    def signal(self, c, i) -> bool:
        support = min(x[L] for x in c[i - self.window : i - 5])  # set at least 5 minutes ago
        return (c[i][L] <= support * (1 + self.touch_pct / 100) and c[i][L] >= support * 0.99
                and c[i][C] > c[i][O] and enough_volume(c, i))


@dataclass
class BullishEngulfing:
    """A green candle whose body swallows the previous red candle's body, after a drop."""

    confirmations: int = 1
    lookback_long: int = 10

    def prepare(self, ph) -> bool:
        return True

    def signal(self, c, i) -> bool:
        p, k = c[i - 1], c[i]
        return (p[C] < p[O] and k[C] > k[O] and k[O] <= p[C] and k[C] >= p[O]
                and c[i - 5][C] > p[C] and enough_volume(c, i))


@dataclass
class Hammer:
    """Long lower wick (>= 2x the body), small upper wick, after a drop."""

    confirmations: int = 1
    lookback_long: int = 10

    def prepare(self, ph) -> bool:
        return True

    def signal(self, c, i) -> bool:
        o, h, lo, cl = c[i][O], c[i][H], c[i][L], c[i][C]
        body = abs(cl - o)
        if body <= 0:
            return False
        return (min(o, cl) - lo >= 2 * body and h - max(o, cl) <= body
                and c[i - 5][C] > cl and enough_volume(c, i))


def scalp_config(target_pct: float) -> Config:
    cfg = Config()
    cfg.exit_overrides.migration = {
        "stop_loss_pct": target_pct, "take_profits": [TakeProfitLevel(gain_pct=target_pct, sell_fraction=1.0)],
        "trailing_activate_pct": 1e9, "breakeven_after_first_tp": False, "time_stop_minutes": 1e9}
    return cfg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    pools = load_dir(args.dir)
    ps = pools[:]
    random.Random(42).shuffle(ps)
    A, B = ps[: len(ps) // 2], ps[len(ps) // 2:]

    def avg(x):
        return sum(x) / len(x) if x else float("nan")

    rules = {
        "RSI oversold bounce (<30 then back up)": RsiBounce(),
        "RSI crosses above 50": RsiStrength(),
        "support bounce (60-min low)": SupportBounce(),
        "bullish engulfing candle": BullishEngulfing(),
        "hammer candle": Hammer(),
        "(bot) migration, wait 7 min": MigrationRule(min_minutes=7),
    }
    print(f"{len(pools)} pools, bot exits, 0.07 SOL trades (0.8 SOL bankroll)")
    for name, rule in rules.items():
        r = backtest_pools(pools, Config(), rule, size_sol=0.07, strategy="migration")
        rets = [t.ret_pct for t in r.trades]
        halves = [avg([t.ret_pct for t in backtest_pools(p, Config(), rule, size_sol=0.07, strategy="migration").trades])
                  for p in (A, B)]
        print(f"  {name:40s} {len(rets):5d} trades  win {sum(x > 0 for x in rets) / max(1, len(rets)):4.0%}  "
              f"avg {avg(rets):+6.1f}%  (halves {halves[0]:+.1f} / {halves[1]:+.1f})")

    print("\nScalping: any entry (random), take +X% or stop at -X%, 0.07 SOL trades")
    for target in (3.0, 5.0, 10.0):
        r = backtest_pools(pools, scalp_config(target), RsiStrength(), size_sol=0.07, strategy="migration")
        base = [t.ret_pct for t in r.baseline_trades]
        rets = [t.ret_pct for t in r.trades]
        print(f"  +/-{target:.0f}%: random entries win {sum(x > 0 for x in base) / len(base):4.0%} avg {avg(base):+.1f}% | "
              f"RSI>50 entries win {sum(x > 0 for x in rets) / len(rets):4.0%} avg {avg(rets):+.1f}%")


if __name__ == "__main__":
    main()
