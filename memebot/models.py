"""Core data types passed between the bot's modules."""

from __future__ import annotations

import enum
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable


class Stage(str, enum.Enum):
    CURVE = "curve"            # still on a launchpad bonding curve
    MIGRATED = "migrated"      # graduated recently (< a few hours) to an AMM
    ESTABLISHED = "established"  # older AMM pair
    UNKNOWN = "unknown"


@dataclass
class Candidate:
    """A token the discovery layer thinks is worth a look."""

    mint: str
    source: str
    symbol: str = ""
    name: str = ""
    stage: Stage = Stage.UNKNOWN
    creator: str | None = None
    created_at: float | None = None
    migrated_at: float | None = None
    first_seen: float = field(default_factory=time.time)
    launchpad: str | None = None
    dev_initial_buy_pct: float | None = None
    uri: str | None = None
    socials: dict[str, str] = field(default_factory=dict)
    tags: set[str] = field(default_factory=set)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class MarketSnapshot:
    """Point-in-time market data for one token. Missing values are None."""

    mint: str
    ts: float
    price_usd: float | None = None
    price_sol: float | None = None
    liquidity_usd: float | None = None
    market_cap_usd: float | None = None
    fdv_usd: float | None = None
    volume_5m: float | None = None
    volume_1h: float | None = None
    volume_6h: float | None = None
    volume_24h: float | None = None
    buys_5m: int | None = None
    sells_5m: int | None = None
    buys_1h: int | None = None
    sells_1h: int | None = None
    price_change_5m: float | None = None
    price_change_1h: float | None = None
    price_change_6h: float | None = None
    price_change_24h: float | None = None
    pair_address: str | None = None
    dex_id: str | None = None
    pair_created_at: float | None = None
    holder_count: int | None = None
    organic_score: float | None = None
    organic_buyers_1h: int | None = None
    net_buyers_1h: int | None = None
    traders_1h: int | None = None
    traders_24h: int | None = None
    curve_progress: float | None = None   # 0..1 for bonding curve tokens
    market_cap_sol: float | None = None
    sol_price_usd: float | None = None
    socials: dict[str, str] = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)

    def age_hours(self, now: float) -> float | None:
        if self.pair_created_at is None:
            return None
        return max(0.0, (now - self.pair_created_at) / 3600.0)

    def merge(self, other: "MarketSnapshot") -> "MarketSnapshot":
        """Fill our missing fields from another snapshot of the same token."""
        for name in self.__dataclass_fields__:
            if name in ("mint", "ts", "sources", "socials"):
                continue
            if getattr(self, name) is None and getattr(other, name) is not None:
                setattr(self, name, getattr(other, name))
        for k, v in other.socials.items():
            self.socials.setdefault(k, v)
        self.sources = sorted(set(self.sources) | set(other.sources))
        self.ts = max(self.ts, other.ts)
        return self


@dataclass
class SafetyReport:
    mint: str
    passed: bool
    hard_fails: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checks: dict[str, Any] = field(default_factory=dict)
    risk_points: float = 0.0  # soft risk, subtracted from the score
    ts: float = field(default_factory=time.time)

    def fail(self, reason: str) -> None:
        self.passed = False
        self.hard_fails.append(reason)

    def warn(self, reason: str, points: float = 0.0) -> None:
        self.warnings.append(reason)
        self.risk_points += points


@dataclass
class ScoreCard:
    total: float
    components: dict[str, float] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)


@dataclass
class Signal:
    mint: str
    symbol: str
    strategy: str
    score: float
    expected_move_pct: float
    reason: str
    stage: Stage
    snapshot: MarketSnapshot
    confidence: float = 0.5  # 0..1, scales position size
    slippage_bps: int | None = None
    ts: float = field(default_factory=time.time)


class Side(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"


@dataclass
class OrderRequest:
    mint: str
    side: Side
    stage: Stage
    sol_amount: float | None = None      # for buys
    token_amount: float | None = None    # for sells (UI units)
    slippage_bps: int = 300
    reason: str = ""
    urgent: bool = False
    reference_price_usd: float | None = None
    liquidity_usd: float | None = None
    market_cap_usd: float | None = None
    sol_price_usd: float | None = None
    token_age_hours: float | None = None
    decimals: int = 6
    priority_fee_sol: float | None = None  # PumpPortal priority fee for this order (None = execution default)
    dex_id: str | None = None              # where the token trades (venue fee tier)
    # Live: called with the transaction's signature just before it is first sent, so the journal holds it even if
    # the bot dies before the outcome comes back (outside review, live-path audit Oct 15, finding 2)
    on_send: Callable[[str], None] | None = field(default=None, repr=False, compare=False)
    # For the order's attempt record (execution/attempts.py; the eleventh review's timings): the engine's decision
    # (its clock, and time.monotonic() when it read one then), the position it belongs to (a buy's: the id its position
    # takes if it fills) and the strategy. `attempt` is the executor's record of the try in progress. Recording only.
    decided_at: float | None = field(default=None, repr=False, compare=False)
    decided_mono: float | None = field(default=None, repr=False, compare=False)
    position_id: str | None = field(default=None, repr=False, compare=False)
    strategy: str | None = field(default=None, repr=False, compare=False)
    attempt: Any = field(default=None, repr=False, compare=False)
    # a buy's round trip as the cost model estimated it at the decision (risk/costs.py, percent of the stake): the
    # first live stage's drag rule measures execution against it (risk/stage.py). Recording only
    model_cost_pct: float | None = field(default=None, repr=False, compare=False)


@dataclass
class Fill:
    success: bool
    side: Side
    mint: str
    sol_amount: float = 0.0          # SOL spent (buy) or received (sell), net of fees
    token_amount: float = 0.0        # tokens received (buy) or sold (sell), UI units
    price_usd: float | None = None   # effective fill price
    fees_sol: float = 0.0
    signature: str | None = None
    error: str | None = None
    ts: float = field(default_factory=time.time)
    simulated: bool = False
    # live: the SOL was taken from the order, not a transaction record (none came back in time); corrected later
    estimated: bool = False


class PositionStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"


@dataclass
class Position:
    mint: str
    symbol: str
    strategy: str
    stage: Stage
    entry_price_usd: float
    entry_sol: float
    tokens: float
    opened_at: float
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    remaining_tokens: float = 0.0
    realized_sol: float = 0.0
    fees_sol: float = 0.0
    high_price_usd: float = 0.0
    entry_liquidity_usd: float | None = None
    tp_levels_hit: list[int] = field(default_factory=list)
    status: PositionStatus = PositionStatus.OPEN
    closed_at: float | None = None
    exit_reason: str | None = None
    last_price_usd: float | None = None
    last_update: float | None = None
    score: float = 0.0
    creator: str | None = None
    decimals: int = 6
    failed_sells: int = 0
    first_failed_sell_at: float | None = None  # start of the current run of failed sells
    pair_address: str | None = None      # pool, for the trade feed
    entry_mcap_usd: float | None = None  # market cap at entry (take-profit walls)
    migrated_at: float | None = None     # set when a bonding-curve position graduates
    boost_sold: bool = False             # already sold into the post-graduation BOOST buys
    boost_mode: str | None = None        # pump.fun's buyback status for this coin: IN_PROGRESS / COMPLETED / NONE
    asleep_s: float = 0.0                # the computer slept, or the bot was off, this long while it was open
    code_version: str = ""               # the bot's git commit when it opened (Ideas #226)
    agent_buy_at: float | None = None    # last time pump.fun's buyback agent was seen buying (its burn; #263)
    boost_vault_sol: float | None = None  # SOL left in the pool's boost vault at the last pool read (#393)
    dead_since: float | None = None      # on the curve, below the dead-coin line since (#266; not persisted)
    hybrid_held: bool = False            # the hybrid exit looked and kept it for the normal sale (#265; restored
                                         # after a restart, so a kept coin isn't judged again)
    hybrid_sell: bool = False            # the hybrid exit looked and sold: a failed sale is retried, not judged
                                         # again on the retry's price (audit, Oct 10; restored too)
    # the hybrid's g+30 call as this bot made it (outside review, Oct 19: paper and the shadow replay can decide
    # differently; recorded so each coin can be compared): "sell", "hold" or "late" (no pool price by g+60, kept),
    # the price it judged (x the graduation price), seconds after graduation, and how far the pool lookup later moved
    # the graduation time back (the call was made on the clock as it stood then)
    hybrid_call: str = ""
    hybrid_x: float | None = None
    hybrid_s: float | None = None
    migrated_moved_s: float = 0.0
    hybrid_moved_s: float | None = None   # migrated_moved_s when the g+30 call was made (third review, Oct 20)
    pool_open_x: float | None = None     # the first on-chain PumpSwap price read after graduation, over the nominal
                                         # graduation price (#286: since Oct 8 the completing buy can keep buying into
                                         # the pool, so it can open above 1.0x; measured, not traded on)
    pool_open_s: float | None = None     # ...read this many seconds after graduation (the sampling delay)
    # Live bookkeeping (outside review, round 4, Oct 16): the signatures whose proceeds are in realized_sol (whichever
    # write saved them, a recovery never books one twice), and the buy that opened it (its cost estimated from the
    # order when no record came back in time, so a restart can still settle and correct it)
    booked_sigs: list[str] = field(default_factory=list)
    entry_sig: str | None = None
    entry_estimated: bool = False
    # recent (ts, price) observations for the volatility-adaptive trailing stop (not persisted)
    price_samples: deque = field(default_factory=lambda: deque(maxlen=120), repr=False)

    def __post_init__(self) -> None:
        if self.remaining_tokens == 0.0:
            self.remaining_tokens = self.tokens
        if self.high_price_usd == 0.0:
            self.high_price_usd = self.entry_price_usd

    @property
    def is_open(self) -> bool:
        return self.status == PositionStatus.OPEN

    def gain_pct(self, price_usd: float) -> float:
        if self.entry_price_usd <= 0:
            return 0.0
        return (price_usd / self.entry_price_usd - 1.0) * 100.0

    def unrealized_sol(self, price_usd: float, sol_price_usd: float) -> float:
        if sol_price_usd <= 0:
            return 0.0
        return self.remaining_tokens * price_usd / sol_price_usd

    def pnl_sol(self, price_usd: float | None = None, sol_price_usd: float | None = None) -> float:
        value = self.realized_sol
        if self.is_open and price_usd and sol_price_usd:
            value += self.unrealized_sol(price_usd, sol_price_usd)
        return value - self.entry_sol
