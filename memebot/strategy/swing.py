"""Swing strategy: daily trend-following on established memecoins.

Fresh pump.fun coins lose money before costs and pay ~6% a round trip. Large memecoins pay ~0.6%
in pool fees, are much harder to manipulate, and move over days, so a slow home bot isn't at a
disadvantage (research/PROFITABLE_BOTS.md). The rule, once per completed UTC day:

  buy   the close crossed above its `sma_days` average (it was below the day before), and the
        memecoin market is rising: an equal-weight index of all the coins is above its own
        `market_sma_days` average
  sell  the close is back below the coin's `sma_days` average

Daily candles come from GeckoTerminal (one request per coin per day). The engine turns the answers
into normal orders, so sizing, risk limits, paper trading and reports work as for every strategy.
"""

from __future__ import annotations

import logging
import statistics
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:  # pragma: no cover
    from ..config import SwingStrategyConfig

log = logging.getLogger(__name__)
DAY = 86400


class CandleSource(Protocol):
    async def token_pools(self, mint: str) -> list: ...
    async def ohlcv(self, pool: str, timeframe: str = "minute", aggregate: int = 1, before: int | None = None,
                    limit: int = 1000) -> list[list[float]]: ...


@dataclass
class CoinBars:
    symbol: str
    mint: str
    pool: str | None = None
    liquidity_usd: float = 0.0
    closes: dict[int, float] = field(default_factory=dict)  # UTC day number -> close

    def series(self, upto_day: int) -> list[tuple[int, float]]:
        return [(d, c) for d, c in sorted(self.closes.items()) if d <= upto_day]


class SwingPlanner:
    def __init__(self, cfg: "SwingStrategyConfig", source: CandleSource) -> None:
        self.cfg = cfg
        self.source = source
        self.coins = {mint: CoinBars(sym, mint) for sym, mint in cfg.coins.items()}
        self.last_day: int | None = None       # the latest completed UTC day we have data for

    async def refresh(self, now: float) -> bool:
        """Fetch daily candles once per UTC day. True when the data covers yesterday."""
        yesterday = int(now // DAY) - 1
        if self.last_day == yesterday:
            return True
        got = 0
        for bars in self.coins.values():
            try:
                if bars.pool is None:
                    pools = [p for p in await self.source.token_pools(bars.mint) if (p.reserve_usd or 0) > 0]
                    if not pools:
                        continue
                    best = max(pools, key=lambda p: p.reserve_usd or 0)
                    bars.pool, bars.liquidity_usd = best.address, best.reserve_usd or 0.0
                rows = await self.source.ohlcv(bars.pool, "day", 1, limit=max(60, 3 * self.cfg.sma_days))
            except Exception as exc:  # one coin failing must not stop the rest
                log.warning("swing: daily candles for %s failed: %s", bars.symbol, exc)
                continue
            for ts, _o, _h, _l, close, _v in rows:
                day = int(ts // DAY)
                if day <= yesterday and close > 0:  # today's candle is still forming
                    bars.closes[day] = close
            got += 1
        if got and any(yesterday in b.closes for b in self.coins.values()):
            self.last_day = yesterday
            return True
        return False

    def market_up(self, day: int) -> bool:
        """Equal-weight index of the coins' daily returns, above its own average on `day`."""
        if not self.cfg.market_filter:
            return True
        rets: dict[int, list[float]] = {}
        for b in self.coins.values():
            s = b.series(day)
            for (_, a), (d, c) in zip(s, s[1:]):
                rets.setdefault(d, []).append(min(1.0, max(-0.9, c / a - 1)))
        level, levels = 1.0, []
        for d in sorted(rets):
            level *= 1 + statistics.mean(rets[d])
            levels.append((d, level))
        n = self.cfg.market_sma_days
        if len(levels) < n or levels[-1][0] != day:
            return False
        return levels[-1][1] > statistics.mean(v for _, v in levels[-n:])

    def _sma_state(self, bars: CoinBars, day: int) -> tuple[bool, bool] | None:
        """(above the average on `day`, above it the day before), or None without enough data."""
        s = [c for d, c in bars.series(day)]
        n = self.cfg.sma_days
        if len(s) < n + 1 or day not in bars.closes:
            return None
        now_above = s[-1] > statistics.mean(s[-n:])
        prev_above = s[-2] > statistics.mean(s[-n - 1 : -1])
        return now_above, prev_above

    def entries(self) -> list[tuple[str, str, str]]:
        """(mint, symbol, reason) for coins that crossed above their average on the last completed day."""
        day = self.last_day
        if day is None or not self.market_up(day):
            return []
        out = []
        for b in self.coins.values():
            st = self._sma_state(b, day)
            if st and st[0] and not st[1] and b.liquidity_usd >= self.cfg.min_liquidity_usd:
                out.append((b.mint, b.symbol, f"daily close crossed above its {self.cfg.sma_days}-day average"
                                              + (" (memecoin market rising)" if self.cfg.market_filter else "")))
        return out

    def exit_reason(self, mint: str) -> str | None:
        day = self.last_day
        b = self.coins.get(mint)
        if day is None or b is None:
            return None
        st = self._sma_state(b, day)
        if st and not st[0]:
            return f"swing exit: daily close below its {self.cfg.sma_days}-day average"
        return None
