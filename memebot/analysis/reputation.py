"""Dev wallet reputation: long-term memory of every creator (and who funded them).

What it tracks, persisted in SQLite so it survives restarts:
  - every pump.fun launch seen on the live stream (creator, time, symbol)
  - graduations per creator (a creator with past graduations is a better bet)
  - rugs per creator, from the outcome tracker's labels
  - dumps, when a creator sold into buyers while we held
  - the funder: the wallet that first sent SOL to the creator. Serial
    ruggers fund fresh wallets from the same source, so a funder behind
    several rugs is a red flag for every wallet it funds.

Launch inserts are buffered because pump.fun produces 30-50k launches a day.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from ..data.solana_rpc import SolanaRpc
from ..portfolio.store import Store

log = logging.getLogger(__name__)


@dataclass
class CreatorRep:
    creator: str
    launches: int = 0
    graduated: int = 0
    rugged: int = 0
    dumped: int = 0
    funder: str | None = None
    funder_creators: int = 0
    funder_rugger_creators: int = 0
    history_launches: int | None = None   # from pump.fun: earlier launches (None = not looked up)
    history_graduated: int | None = None

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def find_funder_in_tx(tx: dict | None, wallet: str) -> str | None:
    """Return the source of the first SOL transfer into `wallet` in a jsonParsed transaction."""
    if not tx:
        return None
    msg = ((tx.get("transaction") or {}).get("message")) or {}
    ixs = list(msg.get("instructions") or [])
    for inner in ((tx.get("meta") or {}).get("innerInstructions") or []):
        ixs.extend(inner.get("instructions") or [])
    for ix in ixs:
        parsed = ix.get("parsed") if isinstance(ix, dict) else None
        if not isinstance(parsed, dict):
            continue
        info = parsed.get("info") or {}
        if parsed.get("type") in ("transfer", "transferWithSeed", "createAccount") and info.get("destination",
                                                                                              info.get("newAccount")) == wallet:
            src = info.get("source")
            if src and src != wallet:
                return src
    return None


class ReputationDB:
    FLUSH_EVERY = 500

    def __init__(self, store: Store, rpc: SolanaRpc | None = None) -> None:
        self.store = store
        self.rpc = rpc
        self._launch_buf: list[tuple[str, str, float, str]] = []

    # ---- writes ---------------------------------------------------------------
    def record_launch(self, mint: str, creator: str, ts: float, symbol: str = "") -> None:
        if not creator:
            return
        self._launch_buf.append((mint, creator, ts, symbol))
        if len(self._launch_buf) >= self.FLUSH_EVERY:
            self.flush()

    def flush(self) -> None:
        if not self._launch_buf:
            return
        buf, self._launch_buf = self._launch_buf, []
        c = self.store.conn
        c.executemany("INSERT OR IGNORE INTO launches(mint, creator, ts, symbol) VALUES (?,?,?,?)", buf)
        per: dict[str, tuple[int, float, float]] = {}
        for _, creator, ts, _ in buf:
            n, lo, hi = per.get(creator, (0, ts, ts))
            per[creator] = (n + 1, min(lo, ts), max(hi, ts))
        c.executemany(
            "INSERT INTO creators(creator, launches, first_seen, last_seen) VALUES (?,?,?,?) "
            "ON CONFLICT(creator) DO UPDATE SET launches = launches + excluded.launches, "
            "last_seen = MAX(last_seen, excluded.last_seen)",
            [(k, n, lo, hi) for k, (n, lo, hi) in per.items()],
        )
        c.commit()

    def creator_of(self, mint: str) -> str | None:
        """Creator of a pump.fun launch we saw (buffered or saved)."""
        for m, creator, _, _ in reversed(self._launch_buf):
            if m == mint:
                return creator
        return self._creator_of(mint)

    def _creator_of(self, mint: str) -> str | None:
        row = self.store.conn.execute("SELECT creator FROM launches WHERE mint=?", (mint,)).fetchone()
        return row["creator"] if row else None

    def record_graduation(self, mint: str, ts: float | None = None) -> None:
        self.flush()
        c = self.store.conn
        cur = c.execute("UPDATE launches SET graduated_at=? WHERE mint=? AND graduated_at IS NULL",
                        (ts or time.time(), mint))
        if cur.rowcount:
            creator = self._creator_of(mint)
            if creator:
                c.execute("UPDATE creators SET graduated = graduated + 1 WHERE creator=?", (creator,))
        c.commit()

    def record_rug(self, mint: str, creator: str | None = None) -> None:
        self.flush()
        c = self.store.conn
        creator = creator or self._creator_of(mint)
        if not creator:
            return
        c.execute("INSERT OR IGNORE INTO launches(mint, creator, ts) VALUES (?,?,?)", (mint, creator, time.time()))
        cur = c.execute("UPDATE launches SET rugged=1 WHERE mint=? AND rugged=0", (mint,))
        if cur.rowcount:
            c.execute("INSERT OR IGNORE INTO creators(creator, launches, first_seen, last_seen) VALUES (?,1,?,?)",
                      (creator, time.time(), time.time()))
            c.execute("UPDATE creators SET rugged = rugged + 1 WHERE creator=?", (creator,))
            row = c.execute("SELECT funder, rugged FROM creators WHERE creator=?", (creator,)).fetchone()
            if row and row["funder"] and row["rugged"] == 1:  # first rug for this creator
                c.execute("UPDATE funders SET rugger_creators = rugger_creators + 1 WHERE funder=?", (row["funder"],))
        c.commit()

    def record_dump(self, creator: str | None) -> None:
        if not creator:
            return
        c = self.store.conn
        c.execute("INSERT OR IGNORE INTO creators(creator, launches, first_seen, last_seen) VALUES (?,0,?,?)",
                  (creator, time.time(), time.time()))
        c.execute("UPDATE creators SET dumped = dumped + 1 WHERE creator=?", (creator,))
        c.commit()

    def set_funder(self, creator: str, funder: str | None) -> None:
        c = self.store.conn
        c.execute("INSERT OR IGNORE INTO creators(creator, launches, first_seen, last_seen) VALUES (?,0,?,?)",
                  (creator, time.time(), time.time()))
        c.execute("UPDATE creators SET funder=?, funder_checked=? WHERE creator=?", (funder, time.time(), creator))
        if funder:
            c.execute("INSERT OR IGNORE INTO funders(funder) VALUES (?)", (funder,))
            rugged = c.execute("SELECT rugged FROM creators WHERE creator=?", (creator,)).fetchone()["rugged"]
            c.execute("UPDATE funders SET creators_funded = creators_funded + 1, "
                      "rugger_creators = rugger_creators + ? WHERE funder=?", (1 if rugged else 0, funder))
        c.commit()

    # ---- reads ----------------------------------------------------------------
    def get(self, creator: str | None) -> CreatorRep | None:
        if not creator:
            return None
        self.flush()
        c = self.store.conn
        row = c.execute("SELECT * FROM creators WHERE creator=?", (creator,)).fetchone()
        if not row:
            return CreatorRep(creator)
        rep = CreatorRep(creator, row["launches"], row["graduated"], row["rugged"], row["dumped"], row["funder"])
        if rep.funder:
            f = c.execute("SELECT * FROM funders WHERE funder=?", (rep.funder,)).fetchone()
            if f:
                rep.funder_creators, rep.funder_rugger_creators = f["creators_funded"], f["rugger_creators"]
        return rep

    def funder_checked(self, creator: str) -> bool:
        row = self.store.conn.execute("SELECT funder_checked FROM creators WHERE creator=?", (creator,)).fetchone()
        return bool(row and row["funder_checked"])

    async def trace_funder(self, creator: str) -> str | None:
        """Find who first funded `creator` (2 RPC calls, cached forever)."""
        if self.rpc is None or self.funder_checked(creator):
            rep = self.get(creator)
            return rep.funder if rep else None
        funder = None
        try:
            sigs = await self.rpc.get_signatures(creator, limit=1000)
            if sigs and len(sigs) < 1000:  # we can see the wallet's first transaction
                oldest = sigs[-1]["signature"]
                tx = await self.rpc.call("getTransaction", [oldest, {"encoding": "jsonParsed",
                                                                     "maxSupportedTransactionVersion": 1}])
                funder = find_funder_in_tx(tx, creator)
        except Exception as exc:
            log.debug("funder trace failed for %s: %s", creator, exc)
            return None
        self.set_funder(creator, funder)
        return funder

    def prune(self, now: float, keep_days: float = 30.0) -> None:
        """Forget one-off creators with no history after `keep_days`."""
        self.flush()
        cutoff = now - keep_days * 86_400
        c = self.store.conn
        c.execute("DELETE FROM launches WHERE ts < ? AND graduated_at IS NULL AND rugged = 0", (cutoff,))
        c.execute("DELETE FROM creators WHERE last_seen < ? AND launches <= 1 AND graduated = 0 AND rugged = 0 "
                  "AND dumped = 0", (cutoff,))
        c.commit()

    def stats(self) -> dict:
        c = self.store.conn
        return {
            "creators": c.execute("SELECT COUNT(*) n FROM creators").fetchone()["n"],
            "launches": c.execute("SELECT COUNT(*) n FROM launches").fetchone()["n"],
            "rug_creators": c.execute("SELECT COUNT(*) n FROM creators WHERE rugged > 0").fetchone()["n"],
            "grad_creators": c.execute("SELECT COUNT(*) n FROM creators WHERE graduated > 0").fetchone()["n"],
        }
