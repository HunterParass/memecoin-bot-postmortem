"""Entity-linked holders: see through supply split across many wallets.

Popular holder filters (top-10 under 30%, dev under 5-10%) count wallets, so a launch team
that wants to pass them spreads its supply over wallets it funded itself. MELT (41k
graduations) found coordinated accounts hold 36.5% of supply on average.

Right before a buy, the bot looks up who first funded each top holder (2 RPC calls per
wallet, cached forever: a wallet's first funder never changes) and merges wallets into one
entity when they:
  - share a funder, or
  - were funded by another top holder, or
  - were funded by the creator or the creator's own funder.
A funder that funded dozens of different wallets is treated as a public source (an
exchange hot wallet, a bridge) and never links anyone.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .reputation import find_funder_in_tx

if TYPE_CHECKING:  # pragma: no cover
    from ..data.solana_rpc import SolanaRpc
    from ..portfolio.store import Store

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS wallet_funders (wallet TEXT PRIMARY KEY, funder TEXT, checked REAL);
CREATE INDEX IF NOT EXISTS idx_wallet_funder ON wallet_funders(funder);
"""
UNKNOWN = ""  # traced, but the first funding transfer couldn't be found (old or very busy wallet)
RETRY_AFTER_S = 600.0   # a failed lookup (rate limit, timeout) isn't tried again for this long
# "unknown" funders kept before this (Oct 20 2026 UTC) may be failed lookups (kept as unknown until then): traced again
UNKNOWN_TRUSTED_FROM = 1792454400.0


@dataclass
class Entity:
    wallets: list[str]
    pct: float
    funder: str | None = None
    creator_linked: bool = False


@dataclass
class EntityStats:
    entities: list[Entity] = field(default_factory=list)
    largest_entity_pct: float = 0.0     # biggest group of 2+ linked wallets
    linked_pct: float = 0.0             # everything held by wallets in groups of 2+
    creator_linked_pct: float = 0.0     # creator + wallets linked to the creator
    traced: int = 0
    untraced: int = 0


class FunderTracer:
    def __init__(self, store: "Store", rpc: "SolanaRpc", public_funder_min: int = 30,
                 concurrency: int = 4) -> None:
        self.store = store
        self.rpc = rpc
        self.public_funder_min = public_funder_min
        self._sem = asyncio.Semaphore(concurrency)
        self._retry_at: dict[str, float] = {}           # a failed lookup waits RETRY_AFTER_S before the next try
        self._inflight: dict[str, asyncio.Future] = {}  # one lookup per wallet at a time, shared by its callers
        store.conn.executescript(SCHEMA)

    def cached(self, wallets: list[str]) -> dict[str, str]:
        """Known funders. An "unknown" kept before UNKNOWN_TRUSTED_FROM may have been a failed lookup (they were kept
        then): it counts as not looked up, so it is traced once more (third review, Oct 20)."""
        if not wallets:
            return {}
        q = ",".join("?" * len(wallets))
        rows = self.store.query(f"SELECT wallet, funder, checked FROM wallet_funders WHERE wallet IN ({q})",
                                tuple(wallets))
        return {r["wallet"]: r["funder"] or UNKNOWN for r in rows
                if r["funder"] or (r["checked"] or 0) >= UNKNOWN_TRUSTED_FROM}

    async def _trace_once(self, wallet: str) -> str | None:
        """_trace, shared by concurrent callers of the same wallet, and not retried within RETRY_AFTER_S of a
        failure (third review, Oct 20: a failing RPC was asked again at every buy). The shared task keeps its own
        result and cooldown (fourth review, Oct 20: they were kept by the caller, so a lookup whose callers were all
        cancelled finished and was thrown away)."""
        now = time.time()
        if now < self._retry_at.get(wallet, 0.0):
            return None
        if len(self._retry_at) > 1000:   # expired cooldowns go
            self._retry_at = {w: t for w, t in self._retry_at.items() if t > now}
        fut = self._inflight.get(wallet)
        if fut is None:
            fut = self._inflight[wallet] = asyncio.ensure_future(self._trace_and_keep(wallet))
            fut.add_done_callback(lambda _f, w=wallet: self._inflight.pop(w, None))
        return await asyncio.shield(fut)

    async def _trace_and_keep(self, wallet: str) -> str | None:
        found = await self._trace(wallet)
        if found is None:
            self._retry_at[wallet] = time.time() + RETRY_AFTER_S
            return None
        try:
            self.store.conn.execute("INSERT OR REPLACE INTO wallet_funders(wallet, funder, checked) VALUES (?,?,?)",
                                    (wallet, found, time.time()))
            self.store.conn.commit()
        except Exception as exc:   # the journal closed while the lookup ran (shutdown): nothing to keep it in
            log.debug("funder of %s not kept: %s", wallet, exc)
        return found

    async def _trace(self, wallet: str) -> str | None:
        """The wallet's first funder; UNKNOWN when its history doesn't show one; None when the lookup failed (a rate
        limit, a timeout: not kept, so it is tried again next time; outside review, Oct 19)."""
        async with self._sem:
            try:
                sigs = await self.rpc.get_signatures(wallet, limit=1000)
                if not sigs or len(sigs) >= 1000:
                    return UNKNOWN  # can't see the first transaction of a very busy wallet
                tx = await self.rpc.call("getTransaction", [sigs[-1]["signature"], {
                    "encoding": "jsonParsed", "maxSupportedTransactionVersion": 1}])
                return find_funder_in_tx(tx, wallet) or UNKNOWN
            except Exception as exc:
                log.debug("funder trace failed for %s: %s", wallet, exc)
                return None

    async def funders(self, wallets: list[str], max_new: int = 12) -> dict[str, str]:
        """Funder of each wallet (UNKNOWN when it can't be found). New lookups are capped per call."""
        have = self.cached(wallets)
        todo = [w for w in wallets if w not in have][:max_new]
        if todo:   # each lookup keeps what it finds itself (_trace_and_keep)
            have.update((w, f) for w, f in zip(todo, await asyncio.gather(*(self._trace_once(w) for w in todo)))
                        if f is not None)
        return have

    def is_public(self, funder: str) -> bool:
        """A source that funded many unrelated wallets (exchange hot wallet, bridge, faucet). By count alone: a big
        operator funding 30+ of its own wallets reads the same, so entities_at_buy records what such funders' wallets
        hold (ent_public_pct) rather than drop it unseen."""
        row = self.store.query("SELECT COUNT(*) n FROM wallet_funders WHERE funder=?", (funder,))
        return bool(row and row[0]["n"] >= self.public_funder_min)


def group_holders(top_wallets: list[tuple[str, float]], funders: dict[str, str], creator: str | None = None,
                  creator_funder: str | None = None, public: set[str] | None = None) -> EntityStats:
    """Union wallets that share a funder, funded each other, or trace back to the creator."""
    public = public or set()
    wallets = [w for w, _ in top_wallets]
    pct = dict(top_wallets)
    parent = {w: w for w in wallets}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_funder: dict[str, list[str]] = {}
    for w in wallets:
        f = funders.get(w) or UNKNOWN
        if f == UNKNOWN or f in public:
            continue
        by_funder.setdefault(f, []).append(w)
        if f in parent:  # funded by another top holder
            union(f, w)
    for group in by_funder.values():
        for w in group[1:]:
            union(group[0], w)

    creator_roots: set[str] = set()
    creator_sources = {x for x in (creator, creator_funder) if x and x not in public}
    for w in wallets:
        if w == creator or (funders.get(w) or UNKNOWN) in creator_sources:
            creator_roots.add(find(w))

    groups: dict[str, list[str]] = {}
    for w in wallets:
        groups.setdefault(find(w), []).append(w)
    stats = EntityStats(traced=sum(1 for w in wallets if funders.get(w)),
                        untraced=sum(1 for w in wallets if not funders.get(w)))
    for root, members in groups.items():
        total = sum(pct[m] for m in members)
        f = next((funders.get(m) for m in members if funders.get(m)), None)
        ent = Entity(sorted(members, key=lambda m: -pct[m]), total, f, root in creator_roots)
        stats.entities.append(ent)
        if len(members) >= 2:
            stats.linked_pct += total
            stats.largest_entity_pct = max(stats.largest_entity_pct, total)
        if ent.creator_linked:
            stats.creator_linked_pct += total
    stats.entities.sort(key=lambda e: -e.pct)
    return stats
