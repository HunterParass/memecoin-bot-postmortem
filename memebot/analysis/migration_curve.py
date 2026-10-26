"""Record what price does in the first 20 minutes after every pump.fun graduation.

pump.fun's BOOST buys for 5 minutes after each graduation, then stops (CROWD_RESEARCH.md).
The migration strategy therefore waits until minute 7. This recorder checks that choice
on real data: for every graduation the bot sees, it saves the price each minute (one
batched DexScreener request per minute covers every tracked token), and
`memebot migration-curve` shows the typical path relative to the first price.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from ..portfolio.store import Store

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS migration_curves (
    mint TEXT NOT NULL, migrated_at REAL NOT NULL, minute INTEGER NOT NULL, ts REAL, price REAL, liq REAL,
    PRIMARY KEY (mint, minute)
);
-- the after-graduation baseline reads the last 7 days (grad_baseline.py): ~70,000 rows a day are never pruned, and
-- without this every daily summary scanned them all on the event loop (Oct 26, round 4: 4.5 s at 180 days)
CREATE INDEX IF NOT EXISTS idx_migration_curves_at ON migration_curves(migrated_at);
"""


class MigrationCurveRecorder:
    def __init__(self, store: Store, minutes: int = 20, max_tracked: int = 60) -> None:
        self.store = store
        self.minutes = minutes
        self.max_tracked = max_tracked
        self.tracked: dict[str, float] = {}
        self.recorded: dict[str, set[int]] = {}
        store.conn.executescript(SCHEMA)

    def on_migration(self, mint: str, ts: float) -> None:
        if mint in self.tracked or len(self.tracked) >= self.max_tracked:
            return
        self.tracked[mint] = ts
        self.recorded[mint] = set()

    async def update(self, market, now: float) -> int:
        """Save this minute's price for every tracked graduation that doesn't have it yet."""
        for m in [m for m, t0 in self.tracked.items() if now - t0 > (self.minutes + 1) * 60]:
            self.tracked.pop(m, None)
            self.recorded.pop(m, None)
        due = {m: int((now - t0) // 60) for m, t0 in self.tracked.items()}
        due = {m: minute for m, minute in due.items() if minute not in self.recorded[m]}
        if not due:
            return 0
        mints = list(due)
        snaps: dict = {}
        for i in range(0, len(mints), 30):
            try:
                snaps.update(await market.snapshots(mints[i : i + 30], enrich=False))
            except Exception as exc:
                log.debug("migration curve fetch failed: %s", exc)
        if not snaps:
            return 0  # a data outage: try again next round rather than record gaps
        rows = []
        for m, minute in due.items():
            s = snaps.get(m)
            price = s.price_usd if s else None
            if price:
                rows.append((m, self.tracked[m], minute, now, price, s.liquidity_usd))
            self.recorded[m].add(minute)
        self.store.conn.executemany(
            "INSERT OR REPLACE INTO migration_curves(mint, migrated_at, minute, ts, price, liq) VALUES (?,?,?,?,?,?)",
            rows)
        self.store.conn.commit()
        return len(rows)


@dataclass
class CurvePoint:
    minute: int
    tokens: int
    median_pct: float   # median price change vs the first price after graduation
    p25_pct: float
    p75_pct: float
    share_up: float     # share of tokens above their first price


def _q(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def curve_summary(store: Store, max_ref_minute: int = 2) -> list[CurvePoint]:
    """Typical price path after graduation, relative to each token's first recorded price
    (minute 0-2; the pool usually shows up on DexScreener within a minute or two)."""
    store.conn.executescript(SCHEMA)
    by_mint: dict[str, dict[int, float]] = {}
    for r in store.query("SELECT mint, minute, price FROM migration_curves WHERE price > 0"):
        by_mint.setdefault(r["mint"], {})[r["minute"]] = r["price"]
    rel: dict[int, list[float]] = {}
    for points in by_mint.values():
        ref_minute = min(points)
        if ref_minute > max_ref_minute:
            continue
        ref = points[ref_minute]
        for minute, price in points.items():
            if minute > ref_minute:
                rel.setdefault(minute, []).append((price / ref - 1) * 100)
    return [CurvePoint(m, len(v), _q(v, 0.5), _q(v, 0.25), _q(v, 0.75), sum(1 for x in v if x > 0) / len(v))
            for m, v in sorted(rel.items())]


def cheapest_minute(points: list[CurvePoint], lo: int = 3, hi: int = 15, min_tokens: int = 20) -> CurvePoint | None:
    """The minute with the lowest median price (the cheapest typical time to buy)."""
    cands = [p for p in points if lo <= p.minute <= hi and p.tokens >= min_tokens]
    return min(cands, key=lambda p: p.median_pct) if cands else None
