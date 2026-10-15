"""Market regime detector: sizes positions up in hot markets and down in cold ones.

Memecoin returns depend heavily on the regime: SOL's trend, launchpad
activity, and how the bot itself has been doing recently.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass

from ..config import RegimeConfig


@dataclass
class RegimeState:
    label: str = "neutral"
    multiplier: float = 1.0
    sol_change_24h: float | None = None
    launches_per_hour: float | None = None
    migrations_per_hour: float | None = None
    recent_win_rate: float | None = None
    updated: float = 0.0


class RegimeDetector:
    def __init__(self, cfg: RegimeConfig) -> None:
        self.cfg = cfg
        self.state = RegimeState()
        self._launches: deque[float] = deque()
        self._migrations: deque[float] = deque()
        self._outcomes: deque[bool] = deque(maxlen=20)

    def record_launch(self, ts: float | None = None) -> None:
        self._launches.append(ts or time.time())

    def record_migration(self, ts: float | None = None) -> None:
        self._migrations.append(ts or time.time())

    def record_trade_outcome(self, won: bool) -> None:
        self._outcomes.append(won)

    def pace(self, now: float) -> dict:
        """The market's pace over the last hour, stamped on every BOOST trigger (Ideas #140, #157): launches and
        graduations seen, and the longest stretch without a launch (pump.fun launches every few seconds, so a long
        one means the stream was down and the counts are short)."""
        cut = now - 3600
        launches = sorted(t for t in self._launches if cut <= t <= now)
        edges = [cut] + launches + [now]
        return {"launches_1h": len(launches), "grads_1h": sum(1 for t in self._migrations if cut <= t <= now),
                "launch_gap_1h_s": round(max(b - a for a, b in zip(edges, edges[1:])), 1)}

    @staticmethod
    def _rate_per_hour(q: deque[float], now: float) -> float | None:
        while q and q[0] < now - 3600:
            q.popleft()
        return float(len(q)) if q else None

    def update(self, sol_change_24h: float | None, now: float | None = None) -> RegimeState:
        now = now or time.time()
        s = self.state
        s.sol_change_24h = sol_change_24h
        s.launches_per_hour = self._rate_per_hour(self._launches, now)
        s.migrations_per_hour = self._rate_per_hour(self._migrations, now)
        s.recent_win_rate = (sum(self._outcomes) / len(self._outcomes)) if len(self._outcomes) >= 5 else None

        m = 1.0
        if sol_change_24h is not None:
            # -10% SOL day => x0.6, +8% => x1.15
            m *= max(0.5, min(1.2, 1.0 + sol_change_24h / 50.0))
        if s.migrations_per_hour is not None:
            # ~13 graduations/hour is typical (300/day); fewer means a cold market
            m *= max(0.6, min(1.15, 0.6 + s.migrations_per_hour / 25.0))
        if s.recent_win_rate is not None:
            m *= max(0.5, min(1.2, 0.6 + s.recent_win_rate))
        if not self.cfg.enabled:
            m = 1.0
        s.multiplier = round(max(self.cfg.min_multiplier, min(self.cfg.max_multiplier, m)), 3)
        s.label = "hot" if s.multiplier >= 1.1 else "cold" if s.multiplier <= 0.7 else "neutral"
        s.updated = now
        return s
