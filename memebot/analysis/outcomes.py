"""Outcome tracker: what happened to every token the bot looked at?

For each evaluated token we save the feature vector at that moment, then
follow its price for 4 hours:
  - continuously while it's on the watchlist (every evaluation feeds observe())
  - at fixed checkpoints (+15m, +1h, +4h) after it leaves, using one batched fetch

Labels (computed after 4h):
  label_rug  = price fell 80%+ below the first price, or liquidity fell 80%+
  label_pump = price reached +50% BEFORE it ever fell 30% (a trade that
               would have hit a +50% target before a -30% stop)

These labels train the ML model (memebot train), feed the creator
reputation database, and let the nightly review ask "which filters blocked
winners?".
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Callable

from ..models import Candidate, MarketSnapshot
from ..portfolio.store import Store

log = logging.getLogger(__name__)

HORIZONS_S = (900.0, 3600.0, 14_400.0)
RUG_PRICE_FRACTION = 0.2
RUG_LIQ_FRACTION = 0.2
PUMP_UP = 1.5
PUMP_STOP = 0.7


@dataclass
class Obs:
    id: int
    mint: str
    kind: str
    ts: float
    creator: str | None
    price0: float
    liq0: float | None
    decision: str = ""
    traded: bool = False
    max_price: float = 0.0
    min_price: float = 0.0
    ts_up50: float | None = None
    ts_down30: float | None = None
    price_at: dict[int, float | None] = field(default_factory=dict)  # horizon index -> price
    liq_at: dict[int, float | None] = field(default_factory=dict)
    min_liq: float | None = None
    next_idx: int = 0
    dirty: bool = False

    @property
    def next_check(self) -> float | None:
        return self.ts + HORIZONS_S[self.next_idx] if self.next_idx < len(HORIZONS_S) else None

    def observe(self, price: float | None, liq: float | None, now: float) -> None:
        if price and price > 0:
            self.max_price = max(self.max_price, price)
            self.min_price = min(self.min_price, price) if self.min_price else price
            if self.ts_up50 is None and price >= self.price0 * PUMP_UP:
                self.ts_up50 = now
            if self.ts_down30 is None and price <= self.price0 * PUMP_STOP:
                self.ts_down30 = now
        if liq is not None:
            self.min_liq = liq if self.min_liq is None else min(self.min_liq, liq)
        self.dirty = True

    def labels(self) -> tuple[int | None, int | None]:
        seen_any = any(v is not None for v in self.price_at.values()) or self.max_price > 0
        if not seen_any:
            return None, None
        rug = int(
            (self.min_price and self.min_price <= self.price0 * RUG_PRICE_FRACTION)
            or (self.liq0 and self.min_liq is not None and self.min_liq <= self.liq0 * RUG_LIQ_FRACTION)
            # vanished from every data source for the last two checkpoints: almost always dead
            or (self.price_at.get(1) is None and self.price_at.get(2) is None and self.min_price
                and self.min_price <= self.price0 * 0.5)
        )
        pump = int(self.ts_up50 is not None and (self.ts_down30 is None or self.ts_up50 < self.ts_down30))
        return rug, pump


class OutcomeTracker:
    def __init__(self, store: Store, on_labeled: Callable[[Obs, int | None, int | None], None] | None = None,
                 max_open: int = 5000) -> None:
        self.store = store
        self.on_labeled = on_labeled
        self.max_open = max_open
        self._empty_rounds = 0
        self.open: dict[tuple[str, str], Obs] = {}
        self.load_open()

    def load_open(self) -> None:
        rows = self.store.query(
            "SELECT * FROM observations WHERE done=0 ORDER BY ts DESC LIMIT ?", (self.max_open,)
        )
        for r in rows:
            o = Obs(id=r["id"], mint=r["mint"], kind=r["kind"], ts=r["ts"], creator=r["creator"],
                    price0=r["price0"], liq0=r["liq0"], decision=r["decision"] or "", traded=bool(r["traded"]),
                    max_price=r["max_price"] or r["price0"], min_price=r["min_price"] or r["price0"],
                    ts_up50=r["ts_up50"], ts_down30=r["ts_down30"])
            nc = r["next_check"]
            o.next_idx = sum(1 for h in HORIZONS_S if nc is not None and r["ts"] + h < nc - 1)
            for i, col in enumerate(("price_15m", "price_1h", "price_4h")[: o.next_idx]):
                o.price_at[i] = r[col]
            self.open[(o.mint, o.kind)] = o

    def has(self, mint: str, kind: str = "first") -> bool:
        return (mint, kind) in self.open

    def record(self, kind: str, cand: Candidate, snap: MarketSnapshot, now: float,
               features: dict[str, float], decision: str, traded: bool = False) -> None:
        if (cand.mint, kind) in self.open or not snap.price_usd:
            return
        cur = self.store.conn.execute(
            "INSERT OR IGNORE INTO observations(mint, kind, ts, stage, source, creator, decision, traded, price0,"
            " liq0, mcap0, features, max_price, min_price, next_check) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (cand.mint, kind, now, cand.stage.value, cand.source, cand.creator, decision, int(traded),
             snap.price_usd, snap.liquidity_usd, snap.market_cap_usd,
             json.dumps({k: (None if v != v else v) for k, v in features.items()}),
             snap.price_usd, snap.price_usd, now + HORIZONS_S[0]),
        )
        self.store.conn.commit()
        if not cur.lastrowid:
            return
        self.open[(cand.mint, kind)] = Obs(
            id=cur.lastrowid, mint=cand.mint, kind=kind, ts=now, creator=cand.creator, price0=snap.price_usd,
            liq0=snap.liquidity_usd, decision=decision, traded=traded, max_price=snap.price_usd,
            min_price=snap.price_usd,
        )
        if len(self.open) > self.max_open:  # drop the oldest from memory; they stay unlabeled
            oldest = min(self.open.values(), key=lambda o: o.ts)
            self.open.pop((oldest.mint, oldest.kind), None)

    def set_decision(self, mint: str, decision: str, traded: bool = False) -> None:
        for kind in ("first", "signal"):
            o = self.open.get((mint, kind))
            if o is not None:
                o.decision = decision if kind == "signal" or not o.decision.startswith("signal") else o.decision
                o.traded = o.traded or traded
                o.dirty = True

    def observe(self, mint: str, price: float | None, liq: float | None, now: float) -> None:
        for kind in ("first", "signal"):
            o = self.open.get((mint, kind))
            if o is not None and now - o.ts <= HORIZONS_S[-1]:
                o.observe(price, liq, now)

    def due(self, now: float) -> list[str]:
        return sorted({o.mint for o in self.open.values() if o.next_check is not None and o.next_check <= now})

    def checkpoint(self, mint: str, snap: MarketSnapshot | None, now: float) -> None:
        for kind in ("first", "signal"):
            o = self.open.get((mint, kind))
            if o is None or o.next_check is None or o.next_check > now:
                continue
            price = snap.price_usd if snap else None
            liq = snap.liquidity_usd if snap else None
            o.observe(price, liq, now)
            o.price_at[o.next_idx] = price
            o.liq_at[o.next_idx] = liq
            o.next_idx += 1
            o.dirty = True
            if o.next_idx >= len(HORIZONS_S):
                self._finalize(o, now)

    def _finalize(self, o: Obs, now: float) -> None:
        rug, pump = o.labels()
        self._write(o, now, done=True, rug=rug, pump=pump)
        self.open.pop((o.mint, o.kind), None)
        if self.on_labeled is not None:
            try:
                self.on_labeled(o, rug, pump)
            except Exception:
                log.exception("on_labeled callback failed")

    def _write(self, o: Obs, now: float, done: bool = False, rug: int | None = None, pump: int | None = None) -> None:
        def ret(p: float | None) -> float | None:
            return None if not p or not o.price0 else (p / o.price0 - 1) * 100

        self.store.conn.execute(
            "UPDATE observations SET decision=?, traded=?, max_price=?, min_price=?, ts_up50=?, ts_down30=?,"
            " price_15m=?, price_1h=?, price_4h=?, liq_1h=?, liq_4h=?, last_check=?, next_check=?, done=?,"
            " label_rug=?, label_pump=?, ret_1h=?, ret_4h=?, max_ret=?, min_ret=? WHERE id=?",
            (o.decision, int(o.traded), o.max_price, o.min_price, o.ts_up50, o.ts_down30,
             o.price_at.get(0), o.price_at.get(1), o.price_at.get(2), o.liq_at.get(1), o.liq_at.get(2), now,
             o.next_check, int(done), rug, pump, ret(o.price_at.get(1)), ret(o.price_at.get(2)),
             ret(o.max_price), ret(o.min_price), o.id),
        )
        o.dirty = False

    def flush(self, now: float) -> None:
        for o in list(self.open.values()):
            if o.dirty:
                self._write(o, now)
        self.store.conn.commit()

    async def update(self, market, now: float) -> int:
        """Fetch checkpoint prices for everything that's due. Returns the number labeled."""
        mints = self.due(now)
        if not mints:
            return 0
        before = len(self.open)
        for i in range(0, len(mints), 30):
            chunk = mints[i : i + 30]
            try:
                snaps = await market.snapshots(chunk, enrich=False)
            except Exception as exc:
                log.debug("outcome checkpoint fetch failed: %s", exc)
                continue
            if not snaps and len(chunk) >= 5 and self._empty_rounds < 10:
                # Every token missing at once is a data outage, not 30 simultaneous deaths.
                # Retry next round (after 10 empty rounds in a row, accept it).
                self._empty_rounds += 1
                continue
            self._empty_rounds = 0 if snaps else self._empty_rounds
            for m in chunk:
                self.checkpoint(m, snaps.get(m), now)
        self.store.conn.commit()
        return max(0, before - len(self.open))
