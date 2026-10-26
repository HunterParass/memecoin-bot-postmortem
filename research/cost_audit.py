"""Ideas #341, the cost audit: what other wallets buying BOOST coins at our size really paid, against the book. A frozen
protocol, read once (built Oct 26, amended Oct 26 before the freeze; FREEZE and SALT below stay None until the owner
commits them).

WHY: the cheapest check of the cost model that spends none of our money (sixth outside review, Part B). The edge F
showed is erased by 8.1 points of drag beyond the book's costs (11.5 beyond the audited ones), the planning forecast
(+2.8) by about 2.8. The eighth review's order (research/EDGE_TEST.md): freeze this protocol, run it and read it once,
then set the scorer's primary costs from it (the larger of the book's and the audit's, per component) before the
scorer's clock starts.

THE DESIGN (Ideas #341 as rewritten Oct 22 after the eighth and ninth reviews, amended Oct 26 before the freeze):
- WINDOW: the 14 UTC days from the first midnight after FREEZE, all hours. Never extended.
- BUYS: every buy of 0.05-0.10 SOL on a BOOST coin (not Mayhem) whose curve stood at 85-97% of the graduation price
  just before it, graduated or not; one per wallet and mint (its first). Two bands, [0.05, 0.075) and [0.075, 0.10]
  SOL. Each UTC day's buys are drawn in the order of sha256(SALT + signature), SALT fixed in the freeze commit, at
  most 15 a day in each band (at most 210 a band, 420 in all). A short band stays short. (Amended Oct 26: the first
  version took them in time order, which filled every day's bands within about an hour of 00:00 UTC, inside the bot's
  night skip.) The sample's spread by UTC hour block is reported, and its drag on 06-24 UTC, both reported only.
- READ ONCE, at the follow-up deadline: under 100 buys or under 7 days with one, the verdict is TOO FEW, kept like any
  other; the window isn't extended. The verdict goes to cost_audit_verdict.json next to the journal (research/
  registry.py: the first verdict is kept, a lock stops two readings at once); every sampled buy's numbers go to
  cost_audit_rows.json beside it, for an outside check.
- SALES: each sampled buy's tokens followed for 3 h. A sale falls in the first window that holds it: the hybrid's
  [g+20, g+60), the agent's [g+280, g+370), the time stop's [buy+7,140, buy+7,320), else "other". Never twice.
- INVENTORY: first in, first out per wallet and mint, the tokens held before the sampled buy first (sold first, not
  followed); only the sampled buy's tokens are followed; a partial sale counts per token; a fee is charged in full
  to the transaction that paid it; a buy unsold at the deadline is kept, unmatched, with its buy-side costs.
- RECONCILED from each transaction's metadata: SOL and wSOL, token amounts, the network fee and tips, pool, creator
  and router fees, rent and refunds, failed attempts that landed. An unreadable transaction is counted, never
  replaced.
- Each fill against the finite-size quote from the reserves at that moment: the price's own move, the fees and the
  trade's impact apart; the reconstruction checked against the decoded transactions.
- FEES (amended Oct 26): the measurement is the fee each trade's own event says the program charged (it applied the
  configuration in force at that slot). The fee program's FeeConfig, decoded, and pump.fun's published tiers
  (margin_study.tier) are checks only: an account's past state can't be read over RPC.
- REPORTED: mean, median, 95th percentile and worst of the extra drag beyond the book's costs, by band, day and wallet,
  with the precision reached; per component the audit's mean (points of the trade's size) and its 90% upper bound;
  the scorer's primary cost = the larger of the book's and the audit's mean.
- KNOWN LIMITATION, kept on purpose (the eighth review: the audit can only make the scorer's costs more conservative;
  the book changes only by a settings change): the larger-of rule keeps the book's 2% / 1% slippage padding, which
  Ideas #268 found may count the price's own move twice (the replay already prices 2 s late). The audit doesn't fix it.

WHAT IT CAN'T MEASURE: our own decision-to-landing delay and how often our attempts fail (an attempt that never landed
leaves no swap to sample); other wallets' routes, priority fees, tips, accounts and adverse selection, which can
differ from ours (those need the bot's own live attempts, research/STATUS.md section 3); failed attempts that never
touched the wallet's token account for the coin (only that account's history is read, rule 12); coins neither the
scanner nor the graduation stream recorded (rule 2).

CHOICES TO FREEZE (where #341 is silent or ambiguous: the most conservative reading, implemented; to confirm before the
freeze, by the owner and an outside reviewer):
 1. Window: from the first UTC midnight strictly after FREEZE (a freeze at exactly midnight waits a day). SALT: any
    fixed string set in the same commit as FREEZE; either one None refuses the read and --collect. A buy's day is the
    UTC day of its block time (pump.fun's record timestamp).
 2. Coins: every coin the bot's journal holds near the window (shadow triggers from 72 h before it to its end;
    graduations from its start to 24 h after its end), confirmed on-chain: pump.fun's standard curve quoted in SOL,
    Mayhem flag off (curve byte 81). Cashback coins stay in. A coin both the scanner and the graduation stream missed
    can't be sampled: the scanner's uptime is reported beside the result.
 3. Size: the trade record's amountSol (the curve's SOL, before pump.fun's fee), in lamports: [50,000,000, 75,000,000)
    and [75,000,000, 100,000,000], the second's upper end included.
 4. "Just before it": the curve state the buy itself met, from its own SOL and tokens (margin_study.curve_v);
    0.85 <= price / graduation price <= 0.97, both ends in. A curve buy = before the graduation time and on the
    standard curve. The chain's own pre-trade state is reported beside it; it never re-samples.
 5. "One per wallet and mint (its first)": the pair's first qualifying buy in the window, in time order (block time,
    then slot and place in the slot, then signature), is its only candidate; if the draw doesn't take it, the pair
    isn't sampled later.
 6. The draw: each UTC day's candidates by sha256(SALT + signature) as lowercase hex, UTF-8, ties (two buys in one
    transaction) by place in the transaction then wallet; the first 15 of each band. Reported only: the sample by
    UTC hour block (00-06, 06-12, 12-18, 18-24) and its drag on 06-24 UTC.
 7. g: pump.fun's pool creation time (PumpSwapApi.graduated_at). No pool: the g windows hold nothing.
 8. A sale's time is its transaction's block time; windows are half-open; a sale at exactly buy + 3 h is followed.
 9. Followed transactions: every transaction touching the token account(s) the buy credited (getSignaturesForAddress),
    oldest first. Prior lot = the wallet's balance of the coin in those accounts just before the buy (transfers
    included). Later buys and transfers in queue behind the sampled lot. Transfers out and sales on a venue other
    than pump.fun's curve or the coin's canonical pool consume first in, first out like sales, but their tokens count
    as "transferred", never as sold (the buy then isn't a full round trip).
10. Per-transaction costs (network fee, tips, router fee, rent kept by others, failed attempts) are charged in full to
    the sampled buy whenever the transaction moved any of its tokens; per-token costs (fee, impact, price move) by
    the sampled share of the tokens sold.
11. SOL: the wallet's account plus every token account it owns (so wSOL wrapping and its own token-account rent net
    out). Network = the transaction's fee in full, whoever paid it, plus every lamport into Jito's tip accounts.
    What the wallet lost beyond its swaps, fee and tips is rent into new accounts it doesn't own (non-refundable,
    charged), then router and other fees (charged). An unexplained inflow is reported, never credited. Rent into the
    wallet's own new token accounts is refundable: reported (deposited, refunded), not a cost; the book's close
    transaction has no audited counterpart, so the book's value stands for it.
12. Failed attempts: failed transactions signed by the wallet that touch its token account: from 60 s before the buy
    up to it go to the buy; after it, up to the last sale of its tokens (or the deadline while any remain), to the
    sale side; each fee in full.
13. Unreadable: a sampled buy whose transaction can't be fetched or holds no TradeEvent of the record's wallet, coin
    and tokens keeps its place and is counted; a followed transaction that can't be read stops that buy's follow-up
    (the rest "unresolved"). The API or RPC not answering (an infrastructure error, not the data) stops the whole
    read: nothing is written; run it again.
14. The price's own move: from the market state at the end of the previous whole second, rebuilt from the trade's own
    on-chain pre-trade reserves by undoing the same-second trades before it (pump.fun's records; exact on the curve,
    the pool's constant product ignoring its LP fee within the second). Impact: the tokens at the pre-trade marginal
    price against the fill. A trade whose place among its second's records can't be found has its move unread
    (counted, never imputed).
15. Fees: the lamports each trade's own event says were charged are the fee component. Checks only, reported: the
    fee against the decoded FeeConfig's market-cap tier, against pump.fun's published tiers (margin_study.tier), and
    the three programs' last deployments (a fee change inside the window shows as tier mismatches).
16. Points: buy components in points of the stake (the curve SOL plus pump.fun's fees); per-token sale components in %
    of the sold tokens' value at the pre-trade marginal price; per-transaction sale costs in points of the stake.
17. The book: SideCosts.from_model at each buy's own stake with the config's execution settings and BOOST buy priority
    fee, split per component (checked to add up to it); the "realistic" line (SideCosts.realistic) beside it. A
    sale's book side is its venue's (curve or PumpSwap).
18. TOO FEW counts the sampled buys whose buy transaction decoded, and the UTC days with one.
19. Precision: bootstrap of the mean (2,000 draws, seed 341) resampling coins, wallets and days in turn, the widest
    kept (its 95% interval and its 90% upper bound); the round-trip drag over buys whose sampled tokens were all sold,
    the buy side over every decoded buy.
20. The read waits 1 h past the follow-up deadline (indexers settle). It refuses, writing nothing, when the journal
    holds no coin near the window (the wrong journal) or when 5+ coins scanned on a window day return no trade at all
    (pruned history); trade pages it couldn't read in full are reported, not blocking.
21. The scan: whole UTC days, in order from the window's start. Each coin is scanned from its creation (else 24 h
    before its first record) to its graduation (pump.fun's pool time; else 72 h after its last record), one request
    piece per coin and day, so a rerun asks the same questions and the cache answers them.
22. --collect (during the window) fetches the finished days' raw answers into the cache and prints counts only, never
    a cost. --smoke: one day before the window through the whole pipeline, printed, never a verdict (before SALT is
    set it draws with a placeholder salt).

WHAT IT NEEDS (the home PC): config.yaml and the bot's journal (the coins), pump.fun's swap-api, and a private Solana
RPC (config's api.rpc_url, e.g. through HELIUS_API_KEY; the public endpoint is refused). Whole-day scans read every
coin's curve trades: about 150-250 pump.fun coins a day, ~10-30 pages of 100 trades each plus its pool time, so
roughly 3,000-7,500 pump.fun requests a day and 40,000-100,000 for the window (an estimate, within a factor of 2):
4-9 h in one go at the default 3 a second, or 15-40 min a day through --collect. The RPC: about 4-8 calls a sampled
buy (its transaction, its token account's history, each followed transaction and failed attempt) plus one
getMultipleAccounts per 100 coins: 2,000-3,500 calls, ~10 min. Raw answers are cached next to the journal
(cost_audit_cache/: keep it), so a run that stops resumes.

WHAT THE OWNER RUNS:
  python research/cost_audit.py --smoke 2026-10-25    # before the freeze: a past day, to check the decoders
  python research/cost_audit.py --collect             # DURING THE WINDOW, ONCE A DAY (any time after 04:00 UTC):
                                                      # pump.fun may stop serving older trades, and a day it no longer
                                                      # serves can't be sampled; a missed day is caught up by the next
                                                      # run while pump.fun still has it
  python research/cost_audit.py                       # THE READ, once, after the deadline (window end + 4 h)
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import copy
import hashlib
import json
import math
import os
import random
import shutil
import sqlite3
import statistics as st
import struct
import sys
import tempfile
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cost_audit_study as cas  # noqa: E402  (the curve TradeEvent's fee fields)
import margin_study as ms  # noqa: E402  (curve_v, the curve's constant, event payloads, PumpSwap events, ms.boot)
import registry  # noqa: E402
from trade_source_study import JITO_TIPS  # noqa: E402

from memebot.config import PUBLIC_RPC_HOST, load_config  # noqa: E402
from memebot.constants import PUMP_AMM_PROGRAM, PUMP_GRADUATION_MCAP_SOL, PUMP_PROGRAM, SOL_MINT  # noqa: E402
from memebot.data.pool_price import (  # noqa: E402
    QUOTE_MINT_OFFSET,
    SOL_QUOTE_BYTES,
    bonding_curve_address,
    canonical_pool,
    decode_curve,
)
from memebot.data.pumpswap_config import PUMP_PROGRAMS, read_program_slots  # noqa: E402
from memebot.data.solana_rpc import derive_pda  # noqa: E402
from memebot.execution.live import _complete, fill_from_tx  # noqa: E402
from memebot.execution.sandwich import Trade, parse_slot_index  # noqa: E402
from memebot.models import Stage  # noqa: E402
from memebot.risk.costs import CostModel, price_impact_pct, venue_fee_pct  # noqa: E402
from memebot.strategy.boost import (  # noqa: E402
    GRAD_PRICE_SOL,
    REALISTIC_BUY_SLIPPAGE_PCT,
    REALISTIC_PRIORITY_FEE_SOL,
    REALISTIC_SELL_SLIPPAGE_PCT,
    SideCosts,
)

FREEZE: float | None = None     # set when frozen: the freeze commit's UTC time (unix seconds). None refuses every read
SALT: str | None = None         # set in the same commit: the sampling order's salt (any fixed string). None refuses too
DAY_S = 86400.0
WINDOW_DAYS = 14
BANDS = (("0.050-0.075", 50_000_000, 75_000_000, False), ("0.075-0.100", 75_000_000, 100_000_000, True))
DAY_CAP = 15
FRAC_LO, FRAC_HI = 0.85, 0.97
FOLLOW_S = 3 * 3600.0           # the 2 h stop plus an hour
SALE_WINDOWS = (("hybrid", "g", 20.0, 60.0), ("agent", "g", 280.0, 370.0), ("time stop", "buy", 7140.0, 7320.0))
OTHER = "other"
WINDOW_NAMES = tuple(w[0] for w in SALE_WINDOWS) + (OTHER,)
MIN_BUYS, MIN_DAYS = 100, 7
SETTLE_S = 3600.0               # the read waits this long past the follow-up deadline
PRE_FAIL_S = 60.0               # failed attempts this long before a buy count against it
LEAD_S = 24 * 3600.0            # a coin without a creation time is scanned from this long before its first record
LINGER_S = 72 * 3600.0          # a coin without a graduation is scanned until this long after its last record
PAGES = 200                     # trade pages (100 trades each) one request window may take
SIG_PAGES = 20                  # getSignaturesForAddress pages (1,000 each) for one token account
PRUNED_COINS = 5                # this many coins scanned on a day and not one trade: pump.fun's history is gone
DRAWS, SEED = 2000, 341
TEST = "cost_audit"
VERDICT_FILE = "cost_audit_verdict.json"
ROWS_FILE = "cost_audit_rows.json"
CACHE_DIR = "cost_audit_cache"
HOUR_BLOCKS = ((0, 6), (6, 12), (12, 18), (18, 24))   # UTC hours the sample's spread is reported in
TRADING_HOURS = (6, 24)         # the bot's hours with the night skip on: a reported-only drag line
SMOKE_SALT = "smoke run: no salt"   # the smoke run's order before SALT exists (never a verdict)
BREAK_EVEN = {"book": (("F's edge", 8.1), ("the planning forecast", 2.8)), "realistic": (("F's edge", 11.5),)}
PFEE_PROGRAM = PUMP_PROGRAMS["pump.fun fees"]
FEE_CONFIG_DISC = hashlib.sha256(b"account:FeeConfig").digest()[:8]
BUY_PARTS = ("fee", "impact", "drift", "router", "network", "rent", "failed")
SALE_TOKEN_PARTS = ("fee", "impact", "drift")
SALE_TX_PARTS = ("router", "network", "rent", "failed")


class NotFrozen(RuntimeError):
    """FREEZE isn't set: the design isn't frozen, so nothing can be read."""


class InfraError(RuntimeError):
    """pump.fun's API or the RPC didn't answer (not the data): nothing is read; run it again (the cache keeps what
    came)."""


def window(freeze: float | None) -> tuple[float, float, float]:
    """(start, end, follow-up deadline) of the window, from FREEZE."""
    if freeze is None:
        raise NotFrozen("FREEZE is None in research/cost_audit.py: set it to the freeze commit's UTC time when the "
                        "design is frozen, and commit that; until then nothing is read")
    start = (math.floor(freeze / DAY_S) + 1) * DAY_S
    end = start + WINDOW_DAYS * DAY_S
    return start, end, end + FOLLOW_S


def salt_of(salt: str | None) -> str:
    """The sampling order's salt, from SALT."""
    if salt is None or not str(salt):
        raise NotFrozen("SALT is None in research/cost_audit.py: set it to a fixed string in the same commit as "
                        "FREEZE; until then nothing is read or collected")
    return str(salt)


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


def utc(ts: float | None) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if ts is not None else "-"


# ---------------------------------------------------------------------------------------------- the buys sampled

@dataclass
class Cand:
    mint: str
    wallet: str
    ts: float
    slot: int
    idx: int
    tx: str
    lamports: int       # the record's amountSol in lamports (the curve's SOL, fee excluded)
    tokens: float
    frac: float
    band: str
    day: str

    @property
    def order(self) -> tuple:
        return self.ts, self.slot, self.idx, self.tx


def band_of(lamports: int) -> str | None:
    for name, lo, hi, hi_in in BANDS:
        if lo <= lamports < hi or (hi_in and lamports == hi):
            return name
    return None


def curve_frac(sol: float, tokens: float) -> float | None:
    """The curve's price just before a curve buy of `sol` SOL (fee excluded) for `tokens`, as a share of the
    graduation price; None when the trade isn't on pump.fun's standard curve."""
    if sol <= 0 or tokens <= 0:
        return None
    v = ms.curve_v({"sol": sol, "tokens": tokens, "is_buy": True})
    if not 29.9 < v < ms.CURVE_DONE_SOL:
        return None
    return v * v / ms.CURVE_K / GRAD_PRICE_SOL


def candidate(mint: str, t: Trade, g: float | None) -> Cand | None:
    """A buy the protocol can sample: a curve buy (before the graduation) in a size band, the curve at 85-97%."""
    if not t.is_buy or (g is not None and t.ts >= g):
        return None
    lam = int(round(t.sol * 1e9))
    band = band_of(lam)
    frac = curve_frac(t.sol, t.tokens) if band else None
    if band is None or frac is None or not FRAC_LO <= frac <= FRAC_HI:
        return None
    return Cand(mint, t.wallet, t.ts, t.slot, t.idx, t.tx, lam, t.tokens, frac, band, day_of(t.ts))


def rank(c: Cand, salt: str) -> str:
    """A candidate's place in its day's draw: sha256(SALT + signature), hex (rule 6)."""
    return hashlib.sha256((salt + c.tx).encode("utf-8")).hexdigest()


def sample(cands, salt: str) -> list[Cand]:
    """The protocol's sample from every candidate: each wallet and mint's first (in time order, rule 5), then each UTC
    day's in the salted hash order, at most DAY_CAP a day in each band (rule 6). Returned in time order."""
    first: dict[tuple[str, str], Cand] = {}
    for c in sorted(cands, key=lambda c: c.order):
        first.setdefault((c.wallet, c.mint), c)
    out, n = [], Counter()
    for c in sorted(first.values(), key=lambda c: (c.day, rank(c, salt), c.idx, c.wallet)):
        if n[(c.day, c.band)] < DAY_CAP:
            n[(c.day, c.band)] += 1
            out.append(c)
    return sorted(out, key=lambda c: c.order)


def hour_block(ts: float) -> str:
    h = datetime.fromtimestamp(ts, tz=timezone.utc).hour
    a, b = next((a, b) for a, b in HOUR_BLOCKS if a <= h < b)
    return f"{a:02d}-{b:02d}"


# ---------------------------------------------------------------------------------------------- sources and cache

class Cache:
    """Raw answers kept as files (one per request): a stopped run resumes. Only well-formed answers are kept."""

    def __init__(self, folder: Path | None) -> None:
        self.folder = folder

    def _path(self, key: str) -> Path:
        h = hashlib.sha256(key.encode()).hexdigest()
        return self.folder / h[:2] / f"{h}.json"

    def get(self, key: str):
        if self.folder is None:
            return None
        p = self._path(key)
        try:
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        except ValueError:
            return None

    def put(self, key: str, value) -> None:
        if self.folder is None or value is None:
            return
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(value), encoding="utf-8")
        tmp.replace(p)


class Source:
    """pump.fun's swap-api (memebot.data.pumpfun.PumpSwapApi) and the RPC (memebot.data.solana_rpc.SolanaRpc), or test
    fakes with the same calls, behind the cache. `call` makes it an RPC client for the repo's own readers."""

    def __init__(self, api, rpc, cache: Cache, lock: Path | None = None) -> None:
        self.api, self.rpc, self.cache, self.lock = api, rpc, cache, lock
        self.calls: Counter = Counter()
        self._touched = time.time()

    def alive(self) -> None:
        """Keep the reading's lock fresh: a read can take longer than registry.LOCK_STALE_S, after which another run
        would take the lock over."""
        if self.lock is not None and time.time() - self._touched > 60.0:
            self._touched = time.time()
            try:
                os.utime(self.lock)
            except OSError:
                pass

    async def _page(self, mint: str, cursor: str):
        key = f"trades|{mint}|{cursor}"
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        self.calls["pump.fun"] += 1
        self.alive()
        try:
            d = await self.api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
        except Exception as exc:
            if getattr(exc, "status", None) == 404:      # pump.fun doesn't list this coin: a piece unread, reported
                return None
            raise InfraError(f"pump.fun trades of {mint[:8]}: {str(exc)[:80]}") from exc
        if isinstance(d, dict) and isinstance(d.get("trades"), list):
            self.cache.put(key, d)
        return d

    async def trades(self, mint: str, since: float, before: float, pages: int = PAGES) -> tuple[list[Trade], bool]:
        """Trades in [since, before), oldest first, and whether every page to `since` came and was read: the paging and
        completeness rule of PumpSwapApi.trades_between (ninth review), keeping each trade's slot, place and signature
        as trades_detail reads them (trades_between drops them)."""
        cursor, out, complete, skipped = f"9999999999999999999999-{int(before * 1000)}", [], False, 0
        for _ in range(pages):
            d = await self._page(mint, cursor)
            listed = isinstance(d, dict) and isinstance(d.get("trades"), list)
            rows = d["trades"] if listed else []
            got = []
            for t in rows:
                try:
                    slot, idx = parse_slot_index(t["slotIndexId"])
                    ts = datetime.fromisoformat(t["timestamp"].replace("Z", "+00:00")).timestamp()
                    got.append(Trade(slot, idx, t["userAddress"], t["type"] == "buy", float(t["amountSol"]),
                                     float(t["baseAmount"]), t.get("tx") or "", ts))
                except (KeyError, TypeError, ValueError, AttributeError):
                    skipped += 1
            out += got
            page = (d.get("pagination") or {}) if isinstance(d, dict) else {}
            if not rows or not page.get("hasMore"):
                complete = listed and not skipped
                break
            if got and min(t.ts for t in got) < since:
                complete = not skipped
                break
            cursor = page.get("nextCursor")
            if not cursor:
                break
        return sorted((t for t in out if since <= t.ts < before), key=lambda t: (t.ts, t.slot, t.idx, t.tx)), complete

    async def grad(self, mint: str) -> float | None:
        key = f"pool|{mint}"
        hit = self.cache.get(key)
        if hit is not None:
            return hit.get("g")
        self.calls["pump.fun"] += 1
        try:
            g = await self.api.graduated_at(mint)
        except Exception as exc:
            raise InfraError(f"pump.fun pool of {mint[:8]}: {str(exc)[:80]}") from exc
        if g is not None:
            self.cache.put(key, {"g": g})
        return g

    async def call(self, method: str, params: list | None = None):
        self.calls["rpc"] += 1
        self.alive()
        try:
            return await self.rpc.call(method, params or [])
        except Exception as exc:   # never the URL: a private RPC's carries its key
            raise InfraError(f"RPC {method} failed ({type(exc).__name__})") from exc

    async def tx(self, sig: str) -> dict | None:
        """A landed transaction as SolanaRpc.get_transaction asks for it (json, confirmed, version 1), or None."""
        if not sig:
            return None
        key = f"tx|{sig}"
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        res = await self.call("getTransaction", [sig, {"encoding": "json", "commitment": "confirmed",
                                                       "maxSupportedTransactionVersion": 1}])
        if res:
            self.cache.put(key, res)
        return res or None

    async def signatures(self, address: str, oldest: float) -> tuple[list[dict], bool]:
        """Every signature touching `address`, newest first, back past `oldest` (block time), and whether it got
        there."""
        out, before = [], None
        for _ in range(SIG_PAGES):
            opts: dict = {"limit": 1000}
            if before:
                opts["before"] = before
            res = await self.call("getSignaturesForAddress", [address, opts]) or []
            out += res
            if len(res) < 1000 or (res[-1].get("blockTime") or 0) < oldest:
                return out, True
            before = res[-1]["signature"]
        return out, False

    async def accounts(self, addresses: list[str]) -> list[dict | None]:
        out: list = []
        for i in range(0, len(addresses), 100):
            part = addresses[i:i + 100]
            res = await self.call("getMultipleAccounts", [part, {"encoding": "base64"}])
            vals = list((res or {}).get("value") or [])
            out += vals[:len(part)] + [None] * (len(part) - len(vals))
        return out


# ---------------------------------------------------------------------------------------------- the coins

@dataclass
class Coin:
    mint: str
    lo: float                     # scanned from
    hi: float                     # scanned until (its graduation, or LINGER_S after its last record)
    end: float = float("inf")     # the window's end: a graduation pump.fun reports later moves `hi` up to it
    kind: str = "unchecked"
    g: float | None = None
    g_read: bool = False
    trades: dict = field(default_factory=dict)      # (slot, idx, tx) -> Trade
    covered: list = field(default_factory=list)     # [a, b) pieces fetched

    def between(self, a: float, b: float) -> list[Trade]:
        return sorted((t for t in self.trades.values() if a <= t.ts < b), key=lambda t: (t.ts, t.slot, t.idx, t.tx))


def gaps(covered: list, a: float, b: float) -> list[tuple[float, float]]:
    out, x = [], a
    for ca, cb in sorted(covered):
        if cb <= x:
            continue
        if ca >= b:
            break
        if ca > x:
            out.append((x, ca))
        x = max(x, cb)
    if x < b:
        out.append((x, b))
    return out


def add_cover(covered: list, a: float, b: float) -> list:
    out: list = []
    for ca, cb in sorted(covered + [(a, b)]):
        if out and ca <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], cb))
        else:
            out.append((ca, cb))
    return out


def journal_coins(db: str, start: float, end: float) -> tuple[dict[str, Coin], dict[str, float], list[str]]:
    """(the coins near the window, the scanner's uptime a day, tables missing) from a consistent copy of the journal
    (as research/slot_test.py copies it): shadow triggers from LINGER_S before the window to its end, graduations from
    its start to LEAD_S after it."""
    tmp = Path(tempfile.mkdtemp()) / "journal.db"
    src = sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True)
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)
    src.close()
    info: dict[str, dict] = defaultdict(lambda: {"ts": [], "created": None, "g": None})
    missing, up = [], {}
    try:
        try:
            for mint, ts, data in dst.execute("SELECT mint, ts, data FROM shadow_trades WHERE ts >= ? AND ts < ?",
                                              (start - LINGER_S, end)):
                d = info[mint]
                d["ts"].append(float(ts))
                try:
                    x = json.loads(data or "{}")
                except ValueError:
                    x = {}
                if x.get("created_at"):
                    c = float(x["created_at"])
                    d["created"] = c / 1000 if c > 1e11 else c
                if x.get("graduated_at"):
                    d["g"] = float(x["graduated_at"])
        except sqlite3.OperationalError:
            missing.append("shadow_trades")
        try:
            for mint, ts in dst.execute("SELECT mint, ts FROM graduates WHERE ts >= ? AND ts <= ?",
                                        (start, end + LEAD_S)):
                info[mint]["ts"].append(float(ts))
                info[mint]["g"] = info[mint]["g"] or float(ts)
        except sqlite3.OperationalError:
            missing.append("graduates")
        try:
            for (data,) in dst.execute("SELECT data FROM events WHERE kind = 'opp' AND message = 'up'"):
                try:
                    d = json.loads(data)
                    day = day_of(float(d["from"]))
                    up[day] = up.get(day, 0.0) + float(d.get("ok_s") or 0.0)
                except (TypeError, ValueError, KeyError):
                    continue
        except sqlite3.OperationalError:
            missing.append("events")
    finally:
        dst.close()
        shutil.rmtree(tmp.parent, ignore_errors=True)
    coins = {}
    for mint, d in info.items():
        if not d["ts"]:
            continue
        lo = max(start, d["created"] if d["created"] else min(d["ts"]) - LEAD_S)
        # the journal's graduation is the stream's report: 10 minutes of slack; pump.fun's pool time cuts the buys
        hi = min(end, d["g"] + 600.0) if d["g"] else min(end, max(d["ts"]) + LINGER_S)
        if hi > lo:
            coins[mint] = Coin(mint, lo, hi, end)
    return coins, up, missing


def coin_kind(acc: dict | None) -> str:
    """A coin's curve account: "boost" for pump.fun's standard SOL curve without the Mayhem flag, else why not."""
    if not acc or acc.get("owner") != PUMP_PROGRAM:
        return "no pump.fun curve"
    data = acc.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], str):
        return "unreadable"
    cp = decode_curve(data[0])
    if cp is None:
        return "not the standard SOL curve"
    raw = base64.b64decode(data[0])
    quote = raw[QUOTE_MINT_OFFSET:QUOTE_MINT_OFFSET + 32] if len(raw) >= QUOTE_MINT_OFFSET + 32 else bytes(32)
    if quote not in SOL_QUOTE_BYTES:
        return "not quoted in SOL"
    return "Mayhem" if cp.mayhem else "boost"


async def check_coins(src: Source, coins: dict[str, Coin]) -> Counter:
    mints = sorted(coins)
    accs = await src.accounts([bonding_curve_address(m) for m in mints])
    kinds: Counter = Counter()
    for m, acc in zip(mints, accs):
        coins[m].kind = coin_kind(acc)
        kinds[coins[m].kind] += 1
    return kinds


# ---------------------------------------------------------------------------------------------- the scan

@dataclass
class Scan:
    pool: dict = field(default_factory=dict)        # (tx, idx, wallet) -> Cand
    incomplete: list = field(default_factory=list)  # (mint, a, b): pieces whose pages couldn't all be read
    trades_by_day: Counter = field(default_factory=Counter)
    coins_by_day: dict = field(default_factory=lambda: defaultdict(set))


async def cover(src: Source, coin: Coin, a: float, b: float, scan: Scan, clamp: bool = True) -> None:
    """Fetch the coin's trades in [a, b) not fetched yet (within its scan span unless `clamp` is off)."""
    if clamp:
        a, b = max(a, coin.lo), min(b, coin.hi)
    for ga, gb in gaps(coin.covered, a, b):
        rows, ok = await src.trades(coin.mint, ga, gb)
        for t in rows:
            coin.trades[(t.slot, t.idx, t.tx)] = t
        coin.covered = add_cover(coin.covered, ga, gb)   # an incomplete piece isn't fetched again: it's reported
        if not ok:
            scan.incomplete.append((coin.mint, ga, gb))


async def scan_day(src: Source, coins: dict[str, Coin], d0: float, scan: Scan) -> None:
    """One whole UTC day (rule 21): every coin's trades that day, in one piece per coin and day (the same request on a
    rerun, so the cache serves it), its pool time read first; every candidate kept for the draw."""
    day = day_of(d0)
    for coin in sorted(coins.values(), key=lambda c: c.mint):
        if coin.kind != "boost" or not (coin.lo < d0 + DAY_S and coin.hi > d0):
            continue
        if not coin.g_read:
            coin.g, coin.g_read = await src.grad(coin.mint), True
            if coin.g is not None:
                coin.hi = min(coin.end, coin.g + 1.0)
        a, b = max(d0, coin.lo), min(d0 + DAY_S, coin.hi)
        if b <= a:
            continue
        await cover(src, coin, a, b, scan)
        got = coin.between(a, b)
        scan.trades_by_day[day] += len(got)
        scan.coins_by_day[day].add(coin.mint)
        for t in got:
            c = candidate(coin.mint, t, coin.g)
            if c is not None:
                scan.pool.setdefault((c.tx, c.idx, c.wallet), c)


# ---------------------------------------------------------------------------------------------- transactions

def keys_of(tx: dict) -> list[str]:
    msg = (tx.get("transaction") or {}).get("message") or {}
    keys = [k if isinstance(k, str) else (k or {}).get("pubkey") for k in msg.get("accountKeys") or []]
    loaded = (tx.get("meta") or {}).get("loadedAddresses") or {}
    return keys + list(loaded.get("writable") or []) + list(loaded.get("readonly") or [])


def signers_of(tx: dict) -> list[str]:
    msg = (tx.get("transaction") or {}).get("message") or {}
    n = int(((msg.get("header") or {}).get("numRequiredSignatures")) or 1)
    return keys_of(tx)[:n]


def _pk(raw: bytes, off: int) -> str:
    from solders.pubkey import Pubkey

    return str(Pubkey.from_bytes(raw[off:off + 32]))


def _u64(raw: bytes, off: int) -> int:
    return struct.unpack_from("<Q", raw, off)[0]


def payloads(tx: dict) -> list[bytes]:
    """margin_study.event_payloads, each event once: a program that both logs an event and emits it as an inner
    instruction would otherwise count every trade twice."""
    seen, out = set(), []
    for raw in ms.event_payloads(tx):
        if raw not in seen:
            seen.add(raw)
            out.append(raw)
    return out


def pump_events(tx: dict) -> list[dict]:
    """pump.fun TradeEvents (pump-public-docs idl/pump.json): cost_audit_study's fee fields, plus the mint, amounts,
    trader, the curve's virtual reserves after the trade and the fees in lamports."""
    out = []
    for raw in payloads(tx):
        ev = cas.decode_trade_event(raw)
        if ev is None:
            continue
        ev.update(kind="curve", mint=_pk(raw, 8), sol_raw=_u64(raw, 40), tokens_raw=_u64(raw, 48), user=_pk(raw, 57),
                  v_sol=_u64(raw, 97), v_tok=_u64(raw, 105), fee=_u64(raw, 169), creator_fee=_u64(raw, 217))
        out.append(ev)
    return out


def amm_events(tx: dict) -> list[dict]:
    """PumpSwap BuyEvents and SellEvents (pump-public-docs idl/pump_amm.json): margin_study's decoder plus the token
    amount, the gross and the trader's SOL, the pool and the trader."""
    out = []
    for raw in payloads(tx):
        if raw[:8] not in (ms.BUY_EVENT, ms.SELL_EVENT) or len(raw) < 184:
            continue
        ev = ms.decode_amm_event(raw) if raw[:8] == ms.SELL_EVENT else {"side": "buy"}
        if ev is None:
            continue
        ev.update(kind="pool", base_raw=_u64(raw, 16), pool_base_raw=_u64(raw, 48), pool_quote_raw=_u64(raw, 56),
                  quote_raw=_u64(raw, 64), user_quote_raw=_u64(raw, 112), pool=_pk(raw, 120), user=_pk(raw, 152))
        out.append(ev)
    return out


def flows(tx: dict, wallet: str) -> dict:
    """The wallet's side of one transaction: SOL over its account and every token account it owns, its own token
    accounts' rent deposited and refunded (wSOL excluded: its lamports are wrapped SOL), rent into new accounts it
    doesn't own, Jito tips, the fee and who paid it."""
    meta = tx.get("meta") or {}
    keys = keys_of(tx)
    pre, post = meta.get("preBalances") or [], meta.get("postBalances") or []
    toks = (meta.get("preTokenBalances") or []) + (meta.get("postTokenBalances") or [])
    mine = {r.get("accountIndex") for r in toks if r.get("owner") == wallet}
    wsol = {r.get("accountIndex") for r in toks if r.get("owner") == wallet and r.get("mint") == SOL_MINT}
    w = keys.index(wallet) if wallet in keys else None

    def bal(arr, i):
        try:
            return int(arr[i])
        except (IndexError, TypeError, ValueError):
            return 0
    d_total = (bal(post, w) - bal(pre, w)) if w is not None else 0
    deposits = refunds = new_other = tips = 0
    for i in range(len(keys)):
        a, b = bal(pre, i), bal(post, i)
        if i in mine:
            d_total += b - a
            if i not in wsol:
                deposits += b if a == 0 and b > 0 else 0
                refunds += a if a > 0 and b == 0 else 0
        elif keys[i] in JITO_TIPS:
            tips += max(0, b - a)
        elif i != w and a == 0 and b > 0:
            new_other += b
    return {"d_total": d_total, "deposits": deposits, "refunds": refunds, "new_other": new_other, "tips": tips,
            "fee": int(meta.get("fee") or 0), "payer": bool(keys) and keys[0] == wallet}


def swap_flow(ev: dict) -> int:
    """The wallet's SOL from one of its swaps, lamports (a buy negative)."""
    if ev["kind"] == "curve":
        fees = ev["fee"] + ev["creator_fee"]
        return -(ev["sol_raw"] + fees) if ev["is_buy"] else ev["sol_raw"] - fees
    return -ev["user_quote_raw"] if ev["side"] == "buy" else ev["user_quote_raw"]


def reconcile(tx: dict, wallet: str) -> dict:
    """Rule 11: every lamport the wallet moved, split into its swaps (any coin), the network fee and tips, rent kept by
    others, and router or other fees; an unexplained inflow apart (never credited). Lamports."""
    f = flows(tx, wallet)
    swaps = [e for e in pump_events(tx) + amm_events(tx) if e.get("user") == wallet]
    expected = sum(swap_flow(e) for e in swaps) - (f["fee"] if f["payer"] else 0)
    residual = f["d_total"] - expected
    lost = max(0, -residual)
    tips_w = min(lost, f["tips"])
    rent_other = min(lost - tips_w, f["new_other"])
    return {"network": f["fee"] + f["tips"], "router": lost - tips_w - rent_other, "rent": rent_other,
            "inflow": max(0, residual), "deposits": f["deposits"], "refunds": f["refunds"], "payer": f["payer"]}


def token_change(tx: dict, wallet: str, mint: str) -> tuple[int, int, list[str]]:
    """(the wallet's balance of the coin before, its change (live.fill_from_tx), the token accounts holding it)."""
    meta = tx.get("meta") or {}
    keys = keys_of(tx)

    def rows(name):
        return [r for r in meta.get(name) or [] if r.get("owner") == wallet and r.get("mint") == mint]
    pre = sum(int((r.get("uiTokenAmount") or {}).get("amount") or 0) for r in rows("preTokenBalances"))
    fill = fill_from_tx(tx, wallet, mint)
    accts = sorted({keys[r["accountIndex"]] for r in rows("preTokenBalances") + rows("postTokenBalances")
                    if isinstance(r.get("accountIndex"), int) and r["accountIndex"] < len(keys)})
    return pre, int((fill or {}).get("d_raw") or 0), accts


# ---------------------------------------------------------------------------------------------- the fee configuration

def decode_fee_config(raw: bytes) -> dict | None:
    """pump_fees FeeConfig (pump-public-docs idl/pump_fees.json): discriminator, bump, admin, the flat fees (lp,
    protocol, creator bps), then the tiers (market cap threshold in lamports, u128, and their three fees). None when it
    doesn't read as one: it fails closed, and the fee checks then say "no config"."""
    try:
        if raw[:8] != FEE_CONFIG_DISC:
            return None
        flat = struct.unpack_from("<3Q", raw, 41)
        n = struct.unpack_from("<I", raw, 65)[0]
        if n > 64 or len(raw) < 69 + 40 * n:
            return None
        tiers = []
        for i in range(n):
            off = 69 + 40 * i
            lo, hi = struct.unpack_from("<QQ", raw, off)
            tiers.append((lo + (hi << 64),) + struct.unpack_from("<3Q", raw, off + 16))
    except struct.error:
        return None
    if any(x > 10_000 for x in flat) or any(x > 10_000 for t in tiers for x in t[1:]):
        return None
    if [t[0] for t in tiers] != sorted(t[0] for t in tiers):
        return None
    return {"flat": flat, "tiers": tiers}


def tier_bps(cfg: dict | None, mcap_lamports: float) -> int | None:
    """The total fee (lp + protocol + creator, bps) of the tier holding this market cap; None without a
    configuration."""
    if not cfg:
        return None
    if not cfg["tiers"]:
        return sum(cfg["flat"])
    row = cfg["tiers"][0]
    for t in cfg["tiers"]:
        if mcap_lamports >= t[0]:
            row = t
    return sum(row[1:])


def fee_config_addresses() -> dict[str, str]:
    return {venue: derive_pda([b"fee_config", program], PFEE_PROGRAM)
            for venue, program in (("curve", PUMP_PROGRAM), ("pool", PUMP_AMM_PROGRAM))}


async def fee_configs(src: Source) -> dict:
    """The curve's and PumpSwap's FeeConfig, decoded (rule 15), and when each of pump.fun's three programs was last
    deployed (memebot.data.pumpswap_config.read_program_slots; a block time, None if unknown)."""
    addrs = fee_config_addresses()
    accs = await src.accounts(list(addrs.values()))
    out: dict = {}
    for venue, acc in zip(addrs, accs):
        data = (acc or {}).get("data")
        cfg = None
        if isinstance(data, list) and data and isinstance(data[0], str):
            try:
                cfg = decode_fee_config(base64.b64decode(data[0]))
            except ValueError:
                cfg = None
        out[venue] = cfg
    slots = await read_program_slots(src)
    out["deployed"] = {name: await src.call("getBlockTime", [slot]) for name, slot in (slots or {}).items()}
    return out


# ---------------------------------------------------------------------------------------------- one sampled buy

def ref_price(x: float, y: float, earlier: list[Trade], venue: str) -> float | None:
    """The marginal price (SOL a token) at the end of the previous second: the trade's own pre-trade reserves (x SOL,
    y tokens) with the same-second trades before it undone, latest first (rule 14)."""
    k = x * y
    for e in reversed(earlier):
        if venue == "curve":
            x, y = (x - e.sol, y + e.tokens) if e.is_buy else (x + e.sol, y - e.tokens)
        else:
            y = y + e.tokens if e.is_buy else y - e.tokens
            x = k / y if y > 0 else 0.0
        if x <= 0 or y <= 0:
            return None
    return x / y


def record_of(coin: Coin, sig: str, wallet: str, ts: float) -> Trade | None:
    """pump.fun's record of this wallet's trade in this transaction (its first), from the records read near `ts`."""
    sec = math.floor(ts)
    mine = [t for t in coin.between(sec - 2, sec + 3) if t.tx == sig and t.wallet == wallet]
    return min(mine, key=lambda t: (t.slot, t.idx)) if mine else None


def same_second(coin: Coin, sig: str, wallet: str, ts: float) -> list[Trade] | None:
    """The coin's trades in the trade's own second (its record's) that came before it, or None when the trade isn't
    among the records read (its place unknown)."""
    first = record_of(coin, sig, wallet, ts)
    if first is None:
        return None
    s0 = math.floor(first.ts)
    return [t for t in coin.between(s0, s0 + 1) if (t.slot, t.idx) < (first.slot, first.idx) and t.tx != sig]


def window_of(t: float, g: float | None, buy_ts: float) -> str:
    """The first sale window holding time t, in the protocol's order."""
    for name, anchor, a, b in SALE_WINDOWS:
        base = g if anchor == "g" else buy_ts
        if base is not None and base + a <= t < base + b:
            return name
    return OTHER


def leg_costs(ev: dict, venue: str) -> dict:
    """One swap against the finite-size quote at that moment (rule 14), SOL: its pre-trade reserves and marginal
    price, the fee, the impact; the market cap for the fee tier; the reconstruction's own check (the constant product
    on the curve, the quote from the reserves against the fill on the pool)."""
    if venue == "curve":
        s, tok = ev["sol_raw"] / 1e9, ev["tokens_raw"] / 1e6
        fee = (ev["fee"] + ev["creator_fee"]) / 1e9
        if ev["is_buy"]:
            x, y = ev["v_sol"] / 1e9 - s, ev["v_tok"] / 1e6 + tok
            impact = s - tok * x / y if y > 0 else 0.0
            check = (x + s) * (y - tok) / (x * y) - 1 if x > 0 and y > 0 else None
        else:
            x, y = ev["v_sol"] / 1e9 + s, ev["v_tok"] / 1e6 - tok
            impact = tok * x / y - s if y > 0 else 0.0
            check = (x - s) * (y + tok) / (x * y) - 1 if x > 0 and y > 0 else None
        base, ev_bps = s, ev["fee_bps"] + ev["creator_fee_bps"]
        mcap = x / y * 1e9 * 1e9 if y > 0 else 0.0
    else:
        tok = ev["base_raw"] / 1e6
        x = ev["pool_quote_raw"] / 1e9 + (ev.get("virtual_quote") or 0.0)
        y = ev["pool_base_raw"] / 1e6
        gross, got = ev["quote_raw"] / 1e9, ev["user_quote_raw"] / 1e9
        fee = gross - got
        impact = tok * x / y - gross if y > 0 else 0.0
        model = x * tok / (y + tok) if y > 0 else 0.0
        check = gross / model - 1 if model > 0 else None
        base, ev_bps = gross, ev.get("lp_bps", 0) + ev.get("protocol_bps", 0) + ev.get("creator_bps", 0)
        mcap = x / y * (ev.get("base_supply") or 1e9) * 1e9 if y > 0 else 0.0
    return {"x": x, "y": y, "p": x / y if x > 0 and y > 0 else None, "tokens": tok, "fee": fee, "impact": impact,
            "check": check, "fee_bps": fee / base * 1e4 if base > 0 else None, "event_bps": ev_bps, "mcap": mcap}


def docs_check(costs: dict, venue: str) -> str:
    """The fee charged against pump.fun's published schedule as margin_study.tier reads it (1.25% on the curve; the
    PumpSwap tiers by market cap after the buyback's burns): a second check that doesn't depend on the FeeConfig
    layout. "n/a" past the tiers margin_study lists."""
    got = costs["fee_bps"]
    if got is None:
        return "unread"
    if venue == "curve":
        want = 125.0
    else:
        mcap_sol = costs["mcap"] / 1e9
        if mcap_sol >= ms.TIERS[-1][0]:
            return "n/a"
        want = ms.tier(mcap_sol)[1] * 1e4
    return "match" if abs(got - want) <= 0.5 else "other"


def fee_check(costs: dict, venue: str, fees: dict) -> str:
    """"match": the fee charged is its tier's; "tier": another tier's (a changed configuration, or a misread);
    "event": not even the event's own rates; "no config": the configuration couldn't be decoded."""
    got = costs["fee_bps"]
    if got is None:
        return "unread"
    if abs(got - costs["event_bps"]) > 0.5:
        return "event"
    want = tier_bps(fees.get(venue), costs["mcap"])
    if want is None:
        return "no config"
    return "match" if abs(got - want) <= 0.5 else "tier"


class Fifo:
    """First in, first out: [kind, tokens] lots; "prior" first, then "sampled", then whatever came later."""

    def __init__(self, prior: int, sampled: int) -> None:
        self.lots = deque(([["prior", prior]] if prior > 0 else []) + [["sampled", sampled]])

    def add(self, n: int) -> None:
        if n > 0:
            self.lots.append(["later", n])

    def take(self, n: int) -> int:
        """Take n tokens from the front; returns how many of them were the sampled buy's."""
        got = 0
        while n > 0 and self.lots:
            lot = self.lots[0]
            k = min(n, lot[1])
            lot[1] -= k
            n -= k
            if lot[0] == "sampled":
                got += k
            if lot[1] <= 0:
                self.lots.popleft()
        return got

    @property
    def sampled(self) -> int:
        return sum(n for kind, n in self.lots if kind == "sampled")


def match_buy(tx: dict | None, c: Cand) -> tuple[dict | None, str]:
    """The sampled buy's own TradeEvent in its transaction (this wallet, this coin, the record's tokens), or why not."""
    if not tx or not _complete(tx):
        return None, "transaction not found or incomplete"
    if (tx.get("meta") or {}).get("err") is not None:
        return None, "the transaction failed"
    evs = [e for e in pump_events(tx) if e["mint"] == c.mint and e["user"] == c.wallet and e["is_buy"]]
    if not evs:
        return None, "no TradeEvent of this wallet buying this coin"
    want = c.tokens * 1e6
    hit = [e for e in evs if abs(e["tokens_raw"] - want) <= max(1.0, want * 1e-6)]
    if not hit:
        return None, "no TradeEvent with the record's tokens"
    return hit[0], ""


def new_row(c: Cand) -> dict:
    return {"mint": c.mint, "wallet": c.wallet, "day": c.day, "band": c.band, "ts": c.ts, "tx": c.tx, "frac": c.frac,
            "status": "unreadable", "legs": [], "failed_buy": 0, "failed_sale": 0,
            "sale_tx": {"router": 0, "network": 0, "rent": 0}, "inflow": 0.0, "deposits": 0.0, "refunds": 0.0,
            "notes": Counter()}


async def measure(src: Source, coin: Coin, c: Cand, fees: dict, scan: Scan) -> dict:
    """One sampled buy: its own costs, then its tokens followed for FOLLOW_S, first in first out."""
    row = new_row(c)
    tx = await src.tx(c.tx)
    ev, why = match_buy(tx, c)
    if ev is None:
        row["why"] = why
        return row
    k = leg_costs(ev, "curve")
    rec = reconcile(tx, c.wallet)
    stake = (ev["sol_raw"] + ev["fee"] + ev["creator_fee"]) / 1e9
    await cover(src, coin, math.floor(c.ts) - 2, math.floor(c.ts) + 3, scan, clamp=False)
    earlier = same_second(coin, c.tx, c.wallet, c.ts)
    p_ref = ref_price(k["x"], k["y"], earlier, "curve") if earlier is not None and k["p"] else None
    v_rec = ms.curve_v({"sol": c.lamports / 1e9, "tokens": c.tokens, "is_buy": True})
    if tx.get("blockTime") is not None and abs(math.floor(c.ts) - int(tx["blockTime"])) >= 1:
        row["notes"]["record time and block time differ"] += 1
    row.update(status="ok", stake=stake,
               buy={"fee": k["fee"], "impact": k["impact"],
                    "drift": k["tokens"] * (k["p"] - p_ref) if p_ref is not None else None,
                    "router": rec["router"] / 1e9, "network": rec["network"] / 1e9, "rent": rec["rent"] / 1e9},
               inflow=rec["inflow"] / 1e9, deposits=rec["deposits"] / 1e9, refunds=rec["refunds"] / 1e9,
               chain_frac=(k["p"] / GRAD_PRICE_SOL) if k["p"] else None, recon=k["check"],
               record_v_err=(k["x"] / v_rec - 1) if v_rec and k["x"] > 0 else None,
               record_sol_err=(ev["sol_raw"] / c.lamports - 1) if c.lamports else None,
               fee_check=fee_check(k, "curve", fees), docs_check=docs_check(k, "curve"))
    pre, d_raw, accounts = token_change(tx, c.wallet, c.mint)
    fifo = Fifo(pre, ev["tokens_raw"])
    row["bought"], row["prior"] = ev["tokens_raw"], pre
    if not accounts:                    # no token balance owned by the wallet: nothing to follow, all unmatched
        row["notes"]["no token account in the buy"] += 1
    else:                               # anything else the buy's own transaction moved, first in first out
        rest = d_raw - ev["tokens_raw"]
        if rest > 0:
            fifo.add(rest)
        elif rest < 0:
            fifo.take(-rest)
    await follow(src, coin, c, row, fifo, accounts, fees, scan)
    return row


async def follow(src: Source, coin: Coin, c: Cand, row: dict, fifo: Fifo, accounts: list[str], fees: dict,
                 scan: Scan) -> None:
    """Rules 8-12: the transactions touching the buy's token accounts, oldest first, until its tokens are gone or
    FOLLOW_S has passed."""
    sampled0 = fifo.sampled
    deadline = c.ts + FOLLOW_S
    entries: dict[str, dict] = {}
    ordered: list[tuple] = []
    for acc in accounts:
        sigs, complete = await src.signatures(acc, c.ts - PRE_FAIL_S)
        if not complete:
            row["notes"]["token account history not read back to the buy"] += 1
        for pos, s in enumerate(reversed(sigs)):        # oldest first
            if s.get("signature") and s["signature"] not in entries:
                entries[s["signature"]] = s
                ordered.append((s.get("slot") or 0, pos, s["signature"]))
    chrono = [entries[sig] for _, _, sig in sorted(ordered)]
    at = next((i for i, s in enumerate(chrono) if s["signature"] == c.tx), None)
    if at is None:
        row["notes"]["the buy isn't in its token account's history"] += 1
        before = [s for s in chrono if (s.get("blockTime") or 0) <= c.ts]
        after = [s for s in chrono if (s.get("blockTime") or 0) > c.ts]
    else:
        before, after = chrono[:at], chrono[at + 1:]
    for s in before:                                   # rule 12: the buy's own failed attempts
        if s.get("err") and (s.get("blockTime") or 0) >= c.ts - PRE_FAIL_S:
            row["failed_buy"] += await failed_fee(src, s["signature"], c.wallet, row)
    failed_after: list[tuple[float, int]] = []
    sold = transferred = 0
    stopped_at = None
    row["unresolved"] = 0
    for s in after:
        t = float(s.get("blockTime") or 0)
        if t > deadline:
            break
        if s.get("err"):
            failed_after.append((t, await failed_fee(src, s["signature"], c.wallet, row)))
            continue
        tx = await src.tx(s["signature"])
        if not tx or not _complete(tx):
            row["unresolved"] = fifo.sampled
            row["notes"]["a followed transaction couldn't be read"] += 1
            break
        got_sold, got_moved = await sale_tx(src, coin, c, row, tx, s["signature"], t, fifo, fees, scan)
        sold += got_sold
        transferred += got_moved
        if fifo.sampled <= 0:
            stopped_at = t
            break
    row["failed_sale"] = sum(fee for t, fee in failed_after if stopped_at is None or t <= stopped_at)
    left = fifo.sampled
    row.update(sold=sold, transferred=transferred, unmatched=max(0, left - row["unresolved"]),
               matched=(sold / sampled0) if sampled0 else 0.0)


async def failed_fee(src: Source, sig: str, wallet: str, row: dict) -> int:
    """A failed attempt's fee, lamports, in full, when the wallet signed it; 0 otherwise or unreadable (counted)."""
    tx = await src.tx(sig)
    if not tx or not tx.get("meta"):
        row["notes"]["a failed attempt couldn't be read"] += 1
        return 0
    if wallet not in signers_of(tx):
        return 0
    row["notes"]["failed attempts"] += 1
    return int(tx["meta"].get("fee") or 0)


async def sale_tx(src: Source, coin: Coin, c: Cand, row: dict, tx: dict, sig: str, t: float, fifo: Fifo,
                  fees: dict, scan: Scan) -> tuple[int, int]:
    """One followed transaction: the wallet's sales of the coin (each a leg), its other outflows (transfers), its
    inflows (behind the queue). Returns (sampled tokens sold, sampled tokens transferred)."""
    pool = canonical_pool(c.mint)
    evs = [e for e in pump_events(tx) if e["mint"] == c.mint and e["user"] == c.wallet] + \
        [e for e in amm_events(tx) if e["pool"] == pool and e["user"] == c.wallet]
    _, d_raw, _ = token_change(tx, c.wallet, c.mint)
    sold = moved = net_events = 0
    for e in evs:
        venue = e["kind"]
        is_buy = e["is_buy"] if venue == "curve" else e["side"] == "buy"
        amount = e["tokens_raw"] if venue == "curve" else e["base_raw"]
        if is_buy:
            fifo.add(amount)
            net_events += amount
            continue
        net_events -= amount
        got = fifo.take(amount)
        if got <= 0:
            continue
        k = leg_costs(e, venue)
        share = got / amount if amount else 0.0
        drift = record_err = None
        if k["p"] is not None:
            await cover(src, coin, math.floor(t) - 2, math.floor(t) + 3, scan, clamp=False)
            earlier = same_second(coin, sig, c.wallet, t)
            p_ref = ref_price(k["x"], k["y"], earlier, venue) if earlier is not None else None
            drift = k["tokens"] * (p_ref - k["p"]) if p_ref is not None else None
            rec_t = record_of(coin, sig, c.wallet, t)
            if rec_t is not None:      # pump.fun's SOL for a pool trade is with or without the fee (margin_study)
                chain = (e["sol_raw"],) if venue == "curve" else (e["quote_raw"], e["user_quote_raw"])
                record_err = min(abs(rec_t.sol * 1e9 / x - 1) for x in chain if x > 0) if any(chain) else None
        row["legs"].append({"t": t, "window": window_of(t, coin.g, c.ts), "venue": venue, "share": share,
                            "tokens": got, "value": share * k["tokens"] * k["p"] if k["p"] else 0.0,
                            "fee": share * k["fee"], "impact": share * k["impact"],
                            "drift": share * drift if drift is not None else None, "recon": k["check"],
                            "record_err": record_err, "fee_check": fee_check(k, venue, fees),
                            "docs_check": docs_check(k, venue)})
        sold += got
    other = d_raw - net_events
    if other > 0:
        fifo.add(other)
    elif other < 0:
        moved = fifo.take(-other)
    if sold or moved:
        rec = reconcile(tx, c.wallet)
        for part in ("router", "network", "rent"):
            row["sale_tx"][part] += rec[part]
        row["inflow"] += rec["inflow"] / 1e9
        row["deposits"] += rec["deposits"] / 1e9
        row["refunds"] += rec["refunds"] / 1e9
    if moved:
        row["notes"]["tokens left by transfer or another venue"] += 1
    return sold, moved


# ---------------------------------------------------------------------------------------------- the book

def book_parts(exe, size: float, buy_prio: float | None, realistic: bool = False) -> dict:
    """SideCosts.from_model (or .realistic) split into its components, points: the buy side, the sale per venue (% of
    the sale), the sale's network fee and the account close (points of the stake)."""
    if realistic:
        exe = copy.copy(exe)
        exe.router, exe.priority_fee_sol = "build", REALISTIC_PRIORITY_FEE_SOL
        buy_prio = REALISTIC_PRIORITY_FEE_SOL
    cm = CostModel(exe)
    size = max(size, 1e-6)
    curve = {"fee": venue_fee_pct(Stage.CURVE, None), "router": cm.aggregator_fee_pct(Stage.CURVE, 0.0),
             "drift": REALISTIC_BUY_SLIPPAGE_PCT if realistic else 2.0, "impact": min(10.0, 100.0 * size / 60.0)}
    pool = {"fee": venue_fee_pct(Stage.MIGRATED, PUMP_GRADUATION_MCAP_SOL * 150.0, "pumpswap", 150.0),
            "router": cm.aggregator_fee_pct(Stage.MIGRATED, 0.0),
            "drift": REALISTIC_SELL_SLIPPAGE_PCT if realistic else 1.0,
            "impact": price_impact_pct(size, 2 * 85.0 * 150.0, 150.0)}
    return {"buy": dict(curve, network=cm.fixed_cost_sol(Stage.CURVE, buy_prio) / size * 100, rent=0.0, failed=0.0),
            "sale": {"curve": dict(curve), "pool": pool},
            "sale_tx": {"network": cm.fixed_cost_sol(Stage.MIGRATED) / size * 100,
                        "rent": cm.account_cost_sol() / size * 100, "failed": 0.0}}


def book_total(parts: dict) -> SideCosts:
    """The split put back together, to check it against SideCosts itself."""
    b, sc, tx = parts["buy"], parts["sale"], parts["sale_tx"]
    side = ("fee", "router", "drift", "impact")
    return SideCosts(sum(b[k] for k in side), sum(sc["pool"][k] for k in side), sum(sc["curve"][k] for k in side),
                     b["network"] + tx["network"] + tx["rent"])


# ---------------------------------------------------------------------------------------------- the numbers

def pts_row(row: dict, book: dict) -> dict:
    """A decoded buy's components in points (rule 16) beside the book's, and its extra drag (buy side; round trip when
    all its sampled tokens were sold)."""
    s = row["stake"]
    audit: dict = {}
    bk: dict = {}
    for k in ("fee", "impact", "drift", "router", "network", "rent"):
        v = row["buy"][k]
        audit[f"buy {k}"] = None if v is None else 100 * v / s
    audit["buy failed"] = 100 * row["failed_buy"] / 1e9 / s
    for k in BUY_PARTS:
        bk[f"buy {k}"] = book["buy"][k]
    by_venue: dict = defaultdict(lambda: {"value": 0.0, "fee": 0.0, "impact": 0.0, "drift": 0.0, "drift_ok": True})
    for leg in row["legs"]:
        v = by_venue[leg["venue"]]
        v["value"] += leg["value"]
        v["fee"] += leg["fee"]
        v["impact"] += leg["impact"]
        if leg["drift"] is None:
            v["drift_ok"] = False
        else:
            v["drift"] += leg["drift"]
    for venue, v in by_venue.items():
        if v["value"] <= 0:
            continue
        for k in SALE_TOKEN_PARTS:
            audit[f"sale {k} ({venue})"] = None if k == "drift" and not v["drift_ok"] else 100 * v[k] / v["value"]
            bk[f"sale {k} ({venue})"] = book["sale"][venue][k]
    if row["legs"] or row.get("transferred"):
        for k in ("router", "network", "rent"):
            audit[f"sale {k}"] = 100 * row["sale_tx"][k] / 1e9 / s
        audit["sale failed"] = 100 * row["failed_sale"] / 1e9 / s
        bk["sale router"] = book["sale"]["pool"]["router"]
        for k in ("network", "rent", "failed"):
            bk[f"sale {k}"] = book["sale_tx"][k]
    buy_keys = [f"buy {k}" for k in BUY_PARTS]
    buy_extra = None if any(audit[k] is None for k in buy_keys) else sum(audit[k] - bk[k] for k in buy_keys)
    rt = None
    full = row.get("sold", 0) >= row.get("bought", 0) > 0 and not row.get("transferred") and not row.get("unresolved")
    if buy_extra is not None and full:
        rt = buy_extra + sum(audit[f"sale {k}"] - bk[f"sale {k}"] for k in SALE_TX_PARTS)
        for venue, v in by_venue.items():
            if v["value"] <= 0:
                continue
            parts = [audit.get(f"sale {k} ({venue})") for k in SALE_TOKEN_PARTS]
            if any(p is None for p in parts):
                rt = None
                break
            rt += v["value"] / s * sum(p - bk[f"sale {k} ({venue})"] for p, k in zip(parts, SALE_TOKEN_PARTS))
    return {"audit": audit, "book": bk, "buy_extra": buy_extra, "rt_extra": rt}


def q(v: list[float], f: float) -> float:
    s = sorted(v)
    return s[min(len(s) - 1, int(f * len(s)))]


def boot_means(vals: list[float], keys: list[str], draws: int | None = None, seed: int = SEED) -> list[float]:
    """Means of `vals` resampling their clusters (keys) with replacement, sorted: margin_study.boot's method."""
    groups: dict[str, list[float]] = defaultdict(list)
    for v, k in zip(vals, keys):
        groups[k].append(v)
    sums = [(sum(g), len(g)) for g in groups.values()]
    rnd = random.Random(seed)
    out = []
    for _ in range(draws or DRAWS):
        tot = n = 0
        for _ in sums:
            a, b = sums[rnd.randrange(len(sums))]
            tot += a
            n += b
        out.append(tot / n if n else 0.0)
    return sorted(out)


def precision(vals: list[float], rows: list[dict]) -> dict:
    """The mean, its widest 95% interval and its 90% upper bound over coin, wallet and day clusters (rule 19)."""
    if not vals:
        return {"n": 0}
    m = st.mean(vals)
    if len(vals) < 2:
        return {"n": 1, "mean": m, "lo": m, "hi": m, "u90": m, "half": float("inf"), "by": "-"}
    lo, hi, u90, by = m, m, m, "-"
    for unit in ("mint", "wallet", "day"):
        bm = boot_means(vals, [r[unit] for r in rows])
        a, b, c = bm[int(0.025 * len(bm))], bm[int(0.975 * len(bm)) - 1], bm[int(0.90 * len(bm)) - 1]
        if b - a > hi - lo:
            lo, hi, by = a, b, unit
        u90 = max(u90, c)
    return {"n": len(vals), "mean": m, "lo": lo, "hi": hi, "u90": u90, "half": (hi - lo) / 2, "by": by}


def describe(vals: list[float]) -> str:
    if not vals:
        return "none"
    return (f"mean {st.mean(vals):+.2f}, median {st.median(vals):+.2f}, p95 {q(vals, 0.95):+.2f}, worst "
            f"{max(vals):+.2f} (n {len(vals)})")


def audit(rows: list[dict], exe, buy_prio: float | None, days: list[str], meta: dict,
          need: tuple[int, int] = (MIN_BUYS, MIN_DAYS)) -> tuple[str, list[str], dict]:
    """The verdict, the report and the record, from the sampled buys (decoded or not). `need` is only lowered by the
    smoke run, which is never a verdict."""
    ok = [r for r in rows if r["status"] == "ok"]
    band_n = Counter(r["band"] for r in rows)
    day_n = Counter(r["day"] for r in ok)
    lines = [f"  sampled {len(rows)} buys ("
             + ", ".join(f"{b} SOL: {band_n[b]} of {DAY_CAP * len(days)}" for b, *_ in BANDS)
             + f"); decoded {len(ok)}, unreadable {len(rows) - len(ok)}; days with a decoded buy {len(day_n)} of "
               f"{len(days)}"]
    short = [f"{d} {b} {n}" for d in days for b, *_ in BANDS
             if (n := sum(1 for r in rows if r["day"] == d and r["band"] == b)) < DAY_CAP]
    if short:
        lines.append(f"  bands short of {DAY_CAP} (they stay short): {', '.join(short[:28])}"
                     + (f" (+{len(short) - 28} more)" if len(short) > 28 else ""))
    why = Counter(r.get("why") for r in rows if r["status"] != "ok")
    if why:
        lines.append(f"  unreadable buys (counted, never replaced): {dict(why)}")
    by_hour = Counter(hour_block(r["ts"]) for r in rows)
    spread = {f"{a:02d}-{b:02d}": by_hour[f"{a:02d}-{b:02d}"] for a, b in HOUR_BLOCKS}
    lines.append("  the sample by UTC hour (reported only): " + ", ".join(f"{k} {v}" for k, v in spread.items()))
    record = {"sampled": len(rows), "decoded": len(ok), "days": len(day_n), "bands": dict(band_n),
              "unreadable": len(rows) - len(ok), "by_hour_utc": spread, **meta}
    if len(ok) < need[0] or len(day_n) < need[1]:
        verdict = (f"TOO FEW: {len(ok)} buys on {len(day_n)} days ({need[0]} buys and {need[1]} days needed); the "
                   f"window isn't extended and the book's costs stand")
        return verdict, lines, dict(record, verdict=verdict)
    per = {id(r): pts_row(r, book_parts(exe, r["stake"], buy_prio)) for r in ok}
    per_real = {id(r): pts_row(r, book_parts(exe, r["stake"], buy_prio, realistic=True)) for r in ok}
    comps = sorted({k for p in per.values() for k in p["audit"]}, key=lambda k: (not k.startswith("buy"), k))
    lines.append("  per component, points of the trade's size (the buy's and every transaction's: of the stake; the "
                 "sale's fee, impact and move: of the tokens' value): the audit's mean [95%], its 90% upper bound, the "
                 "book's and the realistic line's on the same trades; PRIMARY = the larger of the book's and the "
                 "audit's mean")
    primary, audit_mean, audit_u90, book_mean, raised = {}, {}, {}, {}, []
    for k in comps:
        rs = [r for r in ok if per[id(r)]["audit"].get(k) is not None]
        unread = sum(1 for r in ok if k in per[id(r)]["audit"] and per[id(r)]["audit"][k] is None)
        if not rs:
            continue
        p = precision([per[id(r)]["audit"][k] for r in rs], rs)
        bm = st.mean(per[id(r)]["book"][k] for r in rs)
        rm = st.mean(per_real[id(r)]["book"][k] for r in rs)
        primary[k], audit_mean[k], audit_u90[k], book_mean[k] = max(bm, p["mean"]), p["mean"], p["u90"], bm
        if p["mean"] > bm + 1e-9:
            raised.append(k)
        lines.append(f"    {k:<20} {p['mean']:+7.3f} [{p['lo']:+.3f}, {p['hi']:+.3f}] u90 {p['u90']:+7.3f} | book "
                     f"{bm:6.3f}, realistic {rm:6.3f} | PRIMARY {primary[k]:6.3f} (n {p['n']}"
                     + (f", unread {unread}" if unread else "") + ")")
    for name, fld in (("buy side, every decoded buy", "buy_extra"),
                      ("round trip, the buys whose sampled tokens all sold", "rt_extra")):
        for label, src in (("the book", per), ("the realistic line", per_real)):
            rs = [r for r in ok if src[id(r)][fld] is not None]
            vals = [src[id(r)][fld] for r in rs]
            p = precision(vals, rs)
            lines.append(f"  extra drag beyond {label}, {name}: {describe(vals)}"
                         + (f"; mean [{p['lo']:+.2f}, {p['hi']:+.2f}] (95%, widest resampling {p['by']}s: half-width "
                            f"{p['half']:.2f})" if p.get("n", 0) > 1 else ""))
            if fld == "rt_extra" and vals:
                base = "book" if label == "the book" else "realistic"
                record["extra_drag_" + base] = {"mean": p["mean"], "lo": p["lo"], "hi": p["hi"], "n": p["n"],
                                                "median": st.median(vals), "p95": q(vals, 0.95), "worst": max(vals)}
                lines.append("    the drag that erases " + ", ".join(
                    f"{n} ({b:.1f} points): {'reached' if p['mean'] >= b else 'not reached'}, "
                    f"{'inside' if p['lo'] <= b <= p['hi'] else 'outside'} the interval" for n, b in BREAK_EVEN[base]))
    lo_h, hi_h = TRADING_HOURS
    trading = [r for r in ok if lo_h <= datetime.fromtimestamp(r["ts"], tz=timezone.utc).hour < hi_h]
    record["reported_only_trading_hours"] = {}
    for name, fld in (("buy side", "buy_extra"), ("round trip", "rt_extra")):
        for label, src in (("the book", per), ("the realistic line", per_real)):
            rs = [r for r in trading if src[id(r)][fld] is not None]
            vals = [src[id(r)][fld] for r in rs]
            p = precision(vals, rs)
            lines.append(f"  reported only, {lo_h:02d}-{hi_h:02d} UTC (the bot's hours, night skip on): extra drag "
                         f"beyond {label}, {name}: {describe(vals)}"
                         + (f"; mean [{p['lo']:+.2f}, {p['hi']:+.2f}]" if p.get("n", 0) > 1 else ""))
            if vals:
                record["reported_only_trading_hours"][f"{name}, {label}"] = {
                    "mean": p["mean"], "lo": p["lo"], "hi": p["hi"], "n": p["n"], "median": st.median(vals),
                    "p95": q(vals, 0.95), "worst": max(vals)}
    for unit in ("band", "day", "wallet"):
        groups: dict = defaultdict(list)
        for r in ok:
            if per[id(r)]["rt_extra"] is not None:
                groups[r[unit]].append(per[id(r)]["rt_extra"])
        if not groups:
            continue
        lines.append(f"  round-trip extra drag beyond the book by {unit}:")
        if unit == "wallet":
            many = {k: v for k, v in groups.items() if len(v) >= 2}
            items = sorted(many.items(), key=lambda kv: -st.mean(kv[1]))[:10]
            lines.append(f"    {len(groups)} wallets, {len(many)} with 2+ round trips (the 10 of those with the "
                         f"highest mean below)")
        else:
            items = sorted(groups.items())
        for key, vals in items:
            lines.append(f"    {key[:12]:<12} {describe(vals)}")
    worst = sorted((r for r in ok if per[id(r)]["rt_extra"] is not None), key=lambda r: -per[id(r)]["rt_extra"])[:5]
    if worst:
        lines.append("  worst round trips: " + "; ".join(
            f"{r['mint'][:6]} {r['wallet'][:6]} {r['day']} {per[id(r)]['rt_extra']:+.1f}" for r in worst))
    win, venue = Counter(), Counter()
    for r in ok:
        for leg in r["legs"]:
            win[leg["window"]] += leg["tokens"] / max(1, r["bought"])
            venue[leg["venue"]] += 1
    lines.append("  where the sampled tokens were sold (in buys' worth): "
                 + ", ".join(f"{w} {win[w]:.1f}" for w in WINDOW_NAMES) + f"; legs by venue {dict(venue)}")
    for w in WINDOW_NAMES:
        legs = [leg for r in ok for leg in r["legs"] if leg["window"] == w and leg["value"] > 0]
        if legs:
            val = sum(x["value"] for x in legs)
            dr = [x for x in legs if x["drift"] is not None]
            lines.append(f"    {w:<9}: {len(legs)} legs, fee {100 * sum(x['fee'] for x in legs) / val:.2f}%, impact "
                         f"{100 * sum(x['impact'] for x in legs) / val:.2f}%, move "
                         + (f"{100 * sum(x['drift'] for x in dr) / sum(x['value'] for x in dr):+.2f}%" if dr else
                            "unread") + " of the tokens' value")
    full = sum(1 for r in ok if r.get("matched", 0) >= 1 - 1e-9)
    part = sum(1 for r in ok if 0 < r.get("matched", 0) < 1 - 1e-9)
    lines.append(f"  follow-up: all sold {full}, partly {part}, none {len(ok) - full - part}; tokens left by transfer "
                 f"on {sum(1 for r in ok if r.get('transferred'))} buys, unresolved (an unreadable transaction) on "
                 f"{sum(1 for r in ok if r.get('unresolved'))}, unmatched at the deadline on "
                 f"{sum(1 for r in ok if r.get('unmatched'))}")
    notes: Counter = Counter()
    for r in ok:
        notes.update(r["notes"])
    if notes:
        lines.append(f"  notes: {dict(notes)}")
    recon = [abs(r["recon"]) for r in ok if r.get("recon") is not None] + \
        [abs(x["recon"]) for r in ok for x in r["legs"] if x.get("recon") is not None]
    rec_v = [abs(r["record_v_err"]) for r in ok if r.get("record_v_err") is not None]
    rec_s = [x["record_err"] for r in ok for x in r["legs"] if x.get("record_err") is not None]
    fc = Counter([r["fee_check"] for r in ok] + [x["fee_check"] for r in ok for x in r["legs"]])
    dc = Counter([r.get("docs_check") for r in ok] + [x.get("docs_check") for r in ok for x in r["legs"]])
    nan = float("nan")
    lines.append(f"  the reconstruction against the decoded transactions: reserves vs fills, median |error| "
                 f"{st.median(recon) if recon else nan:.1e} (max {max(recon) if recon else nan:.1e}); the records' "
                 f"curve before each buy vs the chain's, median {st.median(rec_v) if rec_v else nan:.1e}; the records' "
                 f"SOL of each sale vs the chain's, median {st.median(rec_s) if rec_s else nan:.1e} (max "
                 f"{max(rec_s) if rec_s else nan:.1e}, {len(rec_s)} legs)")
    lines.append(f"  fees against the decoded configuration {dict(fc)}; against pump.fun's published schedule "
                 f"(margin_study.tier) {dict(dc)}")
    outside = sum(1 for r in ok if r.get("chain_frac") and not FRAC_LO - 0.005 <= r["chain_frac"] <= FRAC_HI + 0.005)
    lines.append(f"  on-chain curve outside 85-97% at the buy (sampled on the records, kept): {outside}; unexplained "
                 f"inflows on {sum(1 for r in ok if r.get('inflow', 0) > 0)} buys (never credited); rent into the "
                 f"wallets' own accounts {sum(r.get('deposits', 0) for r in ok):.4f} SOL, refunded "
                 f"{sum(r.get('refunds', 0) for r in ok):.4f} (not costs)")
    verdict = ("AUDITED: the scorer's primary costs are the larger of the book's and the audit's per component; the "
               "audit is higher on " + ", ".join(raised)) if raised else \
        "AUDITED: the book's costs hold on every component (the scorer's primary costs are the book's)"
    record.update(verdict=verdict, primary=primary, audit_mean=audit_mean, audit_u90=audit_u90, book=book_mean)
    return verdict, lines, record


# ---------------------------------------------------------------------------------------------- running it

async def gather(src: Source, coins: dict[str, Coin], day_starts: list[float],
                 salt: str) -> tuple[list[dict], Scan, Counter, dict]:
    """Check the coins, scan the days (in order, from the window's start), draw the sample, measure every buy."""
    kinds = await check_coins(src, coins)
    fees = await fee_configs(src)
    scan = Scan()
    for d0 in sorted(day_starts):
        await scan_day(src, coins, d0, scan)
    wanted = {day_of(d) for d in day_starts}
    rows = [await measure(src, coins[c.mint], c, fees, scan) for c in sample(scan.pool.values(), salt)
            if c.day in wanted]
    return rows, scan, kinds, fees


def pruned_days(scan: Scan, day_starts: list[float]) -> list[str]:
    return [day_of(d) for d in day_starts if len(scan.coins_by_day.get(day_of(d)) or ()) >= PRUNED_COINS
            and not scan.trades_by_day.get(day_of(d))]


def make_clients(cfg, a):
    """The real clients: the repo's PumpSwapApi and SolanaRpc, waiting out rate limits instead of failing fast."""
    from memebot.data.pumpfun import PumpSwapApi
    from memebot.data.solana_rpc import SolanaRpc

    class AuditApi(PumpSwapApi):
        max_retry_wait_s = 60.0

    class AuditRpc(SolanaRpc):
        max_retry_wait_s = 30.0

    api = AuditApi(rate_per_s=a.api_rate, timeout_s=max(cfg.api.timeout_s, 20.0))
    api.max_retries = 4
    rpc = AuditRpc(cfg.api.rpc_url, a.rpc_rate, timeout_s=max(cfg.api.timeout_s, 30.0), max_retries=4)
    return api, rpc


async def _run(a, cfg, db: str, api, rpc, days: list[float], start: float, salt: str, guard: bool = True,
               lock: Path | None = None):
    """(exit code, rows, scan, info): everything fetched and measured, or a NOT READ printed."""
    own = api is None or rpc is None
    if own:
        if PUBLIC_RPC_HOST in (urlparse(cfg.api.rpc_url).hostname or ""):
            print("NOT READ: the audit needs a private RPC (config api.rpc_url, or HELIUS_API_KEY): the public "
                  "endpoint's throttle and history limits would leave transactions unread")
            return 1, None, None, {}
        api, rpc = make_clients(cfg, a)
    src = Source(api, rpc, Cache(Path(a.cache) if a.cache else Path(db).resolve().parent / CACHE_DIR), lock)
    try:
        try:
            coins, up, missing = journal_coins(db, start, max(days) + DAY_S)
        except sqlite3.Error as exc:
            print(f"NOT READ: the journal couldn't be read ({exc}); nothing is kept")
            return 1, None, None, {}
        if not coins:
            print(f"NOT READ: the journal holds no coin between {utc(start)} and {utc(max(days) + DAY_S)} (the wrong "
                  f"journal?); nothing is kept")
            return 1, None, None, {}
        rows, scan, kinds, fees = await gather(src, coins, days, salt)
    except InfraError as exc:
        print(f"NOT READ: {exc}. Nothing is kept as a verdict; run it again (the answers so far are cached)")
        return 1, None, None, {}
    finally:
        if own:
            await api.close()
            await rpc.close()
    empty = pruned_days(scan, days)
    if empty and guard:
        print(f"NOT READ: pump.fun returned no trade at all for the coins of {', '.join(empty)} (history pruned?); "
              f"nothing is kept")
        return 1, None, None, {}
    info = {"coins": dict(kinds), "missing_tables": missing,
            "uptime_h": {day_of(d): round(up.get(day_of(d), 0.0) / 3600, 1) for d in days},
            "incomplete_pieces": len(scan.incomplete), "requests": dict(src.calls),
            "fee_config": {v: fees[v] is not None for v in ("curve", "pool")},
            "deployed": {k: utc(v) if v else None for k, v in fees["deployed"].items()},
            "redeployed_in_window": sorted(k for k, v in fees["deployed"].items() if v and v >= start)}
    return 0, rows, scan, info


def header(info: dict, scan: Scan) -> list[str]:
    up = info["uptime_h"]
    low = [d for d, h in up.items() if h < 12]
    coins = set().union(*scan.coins_by_day.values()) if scan.coins_by_day else set()
    return [f"  coins in the journal near the window, by what their curve says: {info['coins']}"
            + (f"; journal tables missing: {info['missing_tables']}" if info["missing_tables"] else ""),
            (f"  scanned {sum(scan.trades_by_day.values()):,} trades on {len(coins)} coins; candidates "
             f"{len(scan.pool)}; pieces whose pages couldn't all be read: {info['incomplete_pieces']}"),
            f"  the scanner's uptime: {sum(up.values()) / max(1, len(up)):.1f} h a day"
            + (f"; under 12 h on {', '.join(low)}" if low else "") + " (coins it missed can't be sampled)",
            ("  fee configuration decoded: " + ", ".join(f"{v} {'yes' if x else 'NO'}" for v, x in
                                                        info["fee_config"].items())
             + f"; programs last deployed {info['deployed']}"
             + (f"; REDEPLOYED during the window: {info['redeployed_in_window']}" if info["redeployed_in_window"]
                else "")),
            f"  requests: {info['requests']}"]


def _days(start: float, end: float) -> list[float]:
    return [start + i * DAY_S for i in range(int(round((end - start) / DAY_S)))]


def main(argv: list[str] | None = None, *, api=None, rpc=None, now: float | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", help="the journal (default: config's storage.db_path)")
    ap.add_argument("--config", help="config.yaml (default: the repo's); it must exist")
    ap.add_argument("--cache", help=f"raw answers kept here (default: {CACHE_DIR}/ next to the journal)")
    ap.add_argument("--collect", action="store_true", help="during the window: keep finished days' raw records only")
    ap.add_argument("--smoke", metavar="YYYY-MM-DD", help="one UTC day before the window: printed, never a verdict")
    ap.add_argument("--api-rate", type=float, default=3.0, help="pump.fun requests a second (default 3)")
    ap.add_argument("--rpc-rate", type=float, default=10.0, help="RPC calls a second (default 10)")
    a = ap.parse_args(argv)
    now = time.time() if now is None else now
    try:
        cfg = load_config(str(registry.config_file(a.config, ROOT / "config.yaml")))
    except registry.RegistryError as exc:
        print(f"NOT READ: {exc}. The audit needs the config even with --db: the book's costs come from it")
        return 1
    db = a.db or cfg.storage.db_path
    if not Path(db).exists():
        print(f"no journal at {db}")
        return 1
    record = Path(db).resolve().parent / VERDICT_FILE
    if a.smoke:
        return _smoke(a, cfg, db, now, api, rpc)
    try:
        start, end, deadline = window(FREEZE)
        salt = salt_of(SALT)
    except NotFrozen as exc:
        print(f"NOT READ: {exc}")
        return 1
    try:
        with registry.lock(record):
            if a.collect:
                return _collect(a, cfg, db, record, now, api, rpc, start, end, salt)
            return _read(a, cfg, db, record, now, api, rpc, start, end, deadline, salt)
    except registry.RegistryError as exc:
        print(f"NOT READ: {exc}")
        return 1


def _read(a, cfg, db, record, now, api, rpc, start, end, deadline, salt) -> int:
    first = registry.first(record, TEST)
    window_s = f"{day_of(start)} to {day_of(end - 1)}"
    if first:
        print(f"THE VERDICT (first decisive read, {first.get('run_utc')}, window {first.get('window')}): "
              f"{first['verdict']}")
        for k, v in sorted((first.get("primary") or {}).items()):
            print(f"  primary {k}: {v:.3f}")
        print("Kept: the audit is read once; nothing is read again.")
        return 0
    if now < deadline + SETTLE_S:
        print(f"NOT YET: the window {window_s} is followed up to {utc(deadline)}; it is read from "
              f"{utc(deadline + SETTLE_S)}. Nothing is read.")
        return 1
    days = _days(start, end)
    code, rows, scan, info = asyncio.run(_run(a, cfg, db, api, rpc, days, start, salt,
                                              lock=record.with_suffix(".lock")))
    if code:
        return code
    if registry.first(record, TEST):
        print("NOT WRITTEN: another reading kept a verdict while this one ran; run it again to see that verdict")
        return 1
    print(f"THE COST AUDIT (Ideas #341), window {window_s} (FREEZE {utc(FREEZE)})")
    print("\n".join(header(info, scan)))
    verdict, lines, entry = audit(rows, cfg.execution, cfg.strategies.boost.priority_fee_sol,
                                  [day_of(d) for d in days], {"window": window_s, "freeze": FREEZE, "salt": salt})
    print("\n".join(lines))
    print(f"  VERDICT: {verdict}")
    rows_file = record.with_name(ROWS_FILE)
    tmp = rows_file.with_suffix(".tmp")
    tmp.write_text(json.dumps({"window": window_s, "rows": [slim(r) for r in rows]}), encoding="utf-8")
    tmp.replace(rows_file)
    entry.update(run_utc=datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d %H:%M"), scan=info,
                 rows_file=ROWS_FILE)
    registry.save(record, TEST, entry)
    print(f"  written to {record} (every sampled buy in {ROWS_FILE}): later runs repeat it")
    return 0


def slim(r: dict) -> dict:
    """A sampled buy as the rows file keeps it (an outside check of every number)."""
    keep = {k: r.get(k) for k in ("mint", "wallet", "day", "band", "ts", "tx", "status", "why", "frac", "chain_frac",
                                  "stake", "buy", "failed_buy", "failed_sale", "sale_tx", "bought", "prior", "sold",
                                  "transferred", "unmatched", "unresolved", "inflow", "deposits", "refunds")}
    keep["legs"] = [{k: x[k] for k in ("t", "window", "venue", "share", "tokens", "value", "fee", "impact", "drift")}
                    for x in r.get("legs") or []]
    keep["notes"] = dict(r.get("notes") or {})
    return keep


def _collect(a, cfg, db, record, now, api, rpc, start, end, salt) -> int:
    """Rule 22: the raw answers of the window's days whose follow-up has ended go into the cache; counts only."""
    if registry.first(record, TEST):
        print("COLLECT: the audit has been read; nothing to collect")
        return 0
    days = [d for d in _days(start, end) if d + DAY_S + FOLLOW_S + SETTLE_S <= now]
    if not days:
        print("COLLECT: no day of the window has finished its follow-up yet")
        return 0
    code, rows, _, info = asyncio.run(_run(a, cfg, db, api, rpc, days, start, salt, guard=False,
                                           lock=record.with_suffix(".lock")))
    if code:
        return code
    print(f"COLLECT: the raw records of {len(days)} finished days ({day_of(days[0])} to {day_of(days[-1])}) are cached:"
          f" {len(rows)} sampled buys and their transactions, {info['requests']} requests. Nothing about costs is "
          f"shown before the read.")
    return 0


def _smoke(a, cfg, db, now, api, rpc) -> int:
    """One UTC day before the window, through the whole pipeline, printed only (the decoders checked on the home PC)."""
    try:
        d0 = datetime.strptime(a.smoke, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        print("SMOKE: give the day as YYYY-MM-DD")
        return 1
    if FREEZE is not None and d0 + DAY_S > window(FREEZE)[0]:
        print("SMOKE: only a day that ended before the window starts (the window is read once, at its deadline)")
        return 1
    if d0 + DAY_S + FOLLOW_S + SETTLE_S > now:
        print("SMOKE: that day's follow-up hasn't ended yet")
        return 1
    code, rows, scan, info = asyncio.run(_run(a, cfg, db, api, rpc, [d0], d0, SALT or SMOKE_SALT, guard=False))
    if code:
        return code
    print(f"SMOKE {a.smoke} (outside the window: never a verdict, nothing kept but the cache)")
    print("\n".join(header(info, scan)))
    _, lines, _ = audit(rows, cfg.execution, cfg.strategies.boost.priority_fee_sol, [a.smoke], {}, need=(1, 1))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
