"""`memebot chain-scan`: find the BOOST scanner's coins on-chain for a few minutes, next to pump.fun's board.

The test of strategies.boost.scan_source before relying on it (research/ONCHAIN_DISCOVERY_OCT26.md): the curve feed
runs as the bot would run it (the RPC node's websocket, PumpPortal's launch events), its rows go through the bot's own
scanner rule, and pump.fun's board is read every 5 s alongside, when it answers. It reports what each saw at the
entry level and how much earlier the chain saw the coins both saw. Counts and times only: no prices after the fact.
"""

from __future__ import annotations

import asyncio
import statistics
import time
from dataclasses import dataclass, field
from typing import Callable

from ..constants import PUMP_GRADUATION_MCAP_SOL

SCAN_S = 5.0
STATUS_S = 60.0


@dataclass
class ChainScanResult:
    seconds: float = 0.0
    writes: int = 0
    kbytes: float = 0.0
    connects: int = 0
    drops: int = 0
    lookups: int = 0
    triggers: dict[str, float] = field(default_factory=dict)      # mint -> frac at the chain trigger (scanner rule)
    chain_first: dict[str, float] = field(default_factory=dict)   # mint -> first write at the entry level
    board_first: dict[str, float] = field(default_factory=dict)   # mint -> first board scan at the entry level
    board_ok: int = 0
    board_failed: int = 0
    board_error: str = ""

    def summary(self) -> list[str]:
        secs = max(self.seconds, 1.0)
        hours, kb_s = secs / 3600, self.kbytes / secs
        out = [f"curve feed: {self.writes} writes ({self.writes / secs:.1f}/s), {kb_s:.1f} KB/s "
               f"(~{kb_s * 0.0864:.2f} GB a day), {self.connects} connection(s), {self.drops} drop(s), "
               f"{self.lookups} lookup call(s)",
               f"chain triggers (the bot's rule): {len(self.triggers)} (~{len(self.triggers) / hours:.0f} an hour)"]
        if not self.board_ok:
            out.append(f"pump.fun's board: no answer in {self.board_failed} tries ({self.board_error or 'not read'}): "
                       f"the chain is the only source here")
            return out
        both = set(self.chain_first) & set(self.board_first)
        leads = [self.board_first[m] - self.chain_first[m] for m in both]
        out.append(f"pump.fun's board: answered {self.board_ok} of {self.board_ok + self.board_failed} scans")
        out.append(f"coins at the entry level: chain {len(self.chain_first)}, board {len(self.board_first)}, both "
                   f"{len(both)}" + (f"; the chain saw them {statistics.median(leads):+.0f} s earlier (median)"
                                     if leads else ""))
        only_board = sorted(set(self.board_first) - set(self.chain_first))
        if only_board:
            out.append(f"seen by the board only: {len(only_board)} ({', '.join(m[:6] for m in only_board[:8])})")
        return out


async def chain_scan(cfg, minutes: float, say: Callable[[str], None] = print, feed=None, board=None, stream=None,
                     clock: Callable[[], float] = time.time) -> ChainScanResult:
    """Run the feed (and the board alongside) for `minutes`; `say` gets a line per chain trigger and a status line a
    minute. feed/board/stream: stand-ins for tests."""
    from ..data.curve_feed import feed_for
    from ..strategy.boost import BoostScanner, plain_pump_coin

    bc = cfg.strategies.boost
    own: list = []
    if feed is None:
        feed = feed_for(cfg)
        own.append(feed.rpc)
    if board is None:
        from ..data.pumpfun import PumpFunApi

        board = PumpFunApi(rate_per_s=0.5, timeout_s=cfg.api.timeout_s)
        board.max_retries = 0
        own.append(board)
    if stream is None:
        from ..data.pumpportal import PumpPortalStream

        stream = PumpPortalStream(cfg.api.pumpportal_ws_url, new_tokens=True, migrations=False)   # free, no key
    stream.taps.append(feed.note_event)

    async def ignore(_ev) -> None:
        return None

    tasks = [asyncio.create_task(feed.run()), asyncio.create_task(stream.run(ignore))]
    scanner = BoostScanner(bc)
    res = ChainScanResult()
    board_seen: set[str] = set()
    start = clock()
    next_status = start + STATUS_S
    try:
        while clock() - start < minutes * 60:
            await asyncio.sleep(SCAN_S)
            now = clock()
            for t in scanner.scan(feed.coins(now), now):
                res.triggers[t.mint] = t.frac
                age = f"{(now - t.created_at) / 60:.0f} min old" if t.created_at else "age unknown"
                say(f"chain trigger: {t.symbol} at {t.frac:.1%} of graduation, {age}, {t.below_peak_pct:.0f}% below "
                    f"its high ({t.mint})")
            # the coins each source saw reach the entry level while this ran (not those already past it at the start)
            for st in feed.curves.values():
                launch = feed.launches.get(st.curve)
                if launch is not None and st.entry_at is not None and launch.mint not in res.chain_first \
                        and st.first_frac < bc.entry_frac and (st.entry_frac or 1.0) <= bc.max_frac:
                    res.chain_first[launch.mint] = st.entry_at
            try:
                rows, _ = await board.scan_coins()
                first_scan = not res.board_ok
                res.board_ok += 1
                for c in rows:
                    frac = float(c.get("market_cap") or 0.0) / PUMP_GRADUATION_MCAP_SOL
                    if c.get("mint") and not c.get("complete") and plain_pump_coin(c) \
                            and bc.entry_frac <= frac <= bc.max_frac and c["mint"] not in board_seen:
                        board_seen.add(c["mint"])
                        if not first_scan:
                            res.board_first[c["mint"]] = now
            except Exception as exc:
                res.board_failed += 1
                res.board_error = f"{type(exc).__name__}: {exc}"[:120]
            if now >= next_status:
                next_status = now + STATUS_S
                s = feed.stats
                say(f"[{(now - start) / 60:.0f} min] feed {'up' if feed.live(now) else 'DOWN'}: {s.writes} writes, "
                    f"{len(feed.curves)} curves near graduation, {s.drops} drop(s), {s.lookups} lookups; "
                    f"board {res.board_ok} ok / {res.board_failed} failed")
    finally:
        feed.stop()
        stream.stop()
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for c in own:
            await c.close()
    s = feed.stats
    res.seconds, res.writes, res.kbytes = clock() - start, s.writes, s.bytes / 1024
    res.connects, res.drops, res.lookups = s.connects, s.drops, s.lookups
    return res
