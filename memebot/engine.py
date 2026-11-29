"""The trading engine: discovery -> safety -> scoring -> strategy -> risk -> execution -> exits.

The same engine runs live, in paper mode, and inside the fast simulator.
Only the injected MarketData, Executor and Clock differ.
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable

from .analysis.flow import CreatorRegistry, EarlyBuyerRegistry, TradeTape, compute_flow
from .analysis.migration_curve import MigrationCurveRecorder
from .analysis.narrative import NarrativeRadar
from .analysis.outcomes import Obs, OutcomeTracker
from .analysis.regime import RegimeDetector
from .analysis.reputation import ReputationDB
from .analysis.scoring import score_token
from .data.metadata import MetadataFetcher
from .data.pool_price import POOL_BOOST_SOL, canonical_pool
from .ml.features import extract_features
from .ml.graduation import graduation_features
from .ml.model import MLScorer
from .portfolio.topups import note_paper_topup, since_start
from .portfolio.vault import ProfitVault
from .portfolio.capacity import compound_target_sol, size_cap_sol
from .portfolio.capacity import summary_line as money_line
from .config import Config
from .constants import (PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL, PUMP_TOKEN_DECIMALS, PUMP_TOTAL_SUPPLY_TOKENS, SOL_MINT,
                        USDC_MINT)
from .strategy.boost import (BREAK_EVEN_GRAD, GRAD_PRICE_SOL, PACE_MAX_GAP_S, BoostTrigger, decision_class,
                             pace_features, plain_pump_coin, row_num)
from .data.provider import MarketData
from .data.pumpportal import PumpCreate, PumpEvent, PumpMigration, PumpPortalStream, PumpTrade
from .discovery.sources import AMM_DEXES, candidate_from_create, candidate_from_migration, resolve_stage
from .execution.base import Executor
from .models import Candidate, Fill, MarketSnapshot, OrderRequest, Position, SafetyReport, Side, Signal, Stage
from .notify.popup import popup
from .notify.telegram import Notifier
from .utils.net import NetHealth, probe
from .utils.usage import budget_tight
from .portfolio.exits import HYBRID_LATE_S, crowd_walls_usd, curve_price_free, decide_exit
from .portfolio.portfolio import Portfolio
from .portfolio.store import THREADED_BACKUP, Store, backup_journal, unwatched, why_unwatched
from .risk import stage as live_stage
from .risk.costs import CostModel
from .risk.manager import RiskManager
from .strategy.base import EvalContext
from .strategy.copyguard import STORE_KEY as LEADERS_KEY
from .strategy.copyguard import LeaderBook
from .strategy.followup import followups_once
from .strategy.strategies import build_strategies
from .utils.clock import Clock

log = logging.getLogger(__name__)

# Hard-fail reasons that can never change for a token, so stop watching it.
PERMANENT_FAIL_MARKERS = (
    "mint authority", "freeze authority", "Token-2022", "transfer hook", "frozen", "transfer tax",
    "serial launcher", "previously dumped", "isSus", "rugged", "dev bought", "creator already sold",
)
SAFETY_TTL_S = 180.0


@dataclass
class WatchItem:
    cand: Candidate
    added_at: float
    next_eval: float
    evals: int = 0
    peak_price: float | None = None
    first_price: float | None = None
    min_price: float | None = None
    safety: SafetyReport | None = None
    safety_at: float = 0.0
    last_decision: str = ""
    signal_streak: dict[str, int] = field(default_factory=dict)
    pair_address: str | None = None
    pool_created_at: float | None = None
    last_score: float = 0.0


@dataclass
class EngineStats:
    candidates: int = 0
    evaluations: int = 0
    safety_rejects: int = 0
    signals: int = 0
    entries: int = 0
    exits: int = 0
    failed_orders: int = 0
    skipped: dict[str, int] = field(default_factory=dict)

    last_skip: str = ""

    def skip(self, why: str) -> None:
        key = why.split(" (")[0].split(":")[0][:40]
        self.skipped[key] = self.skipped.get(key, 0) + 1
        self.last_skip = why


CURVE_FALLBACK_S = 30.0  # curve positions: indexer prices only after this long without an on-chain read
BOOST_RETRY_S = 10.0     # a failed sell into the BOOST window is retried this often
CRASH_PREV_MAX_AGE_S = 300.0  # an older last price doesn't make a drop a "crash in one update"
QUIET_SCANNER_S = 2 * 3600.0   # no BOOST trigger for this long: something is probably blocked
STUCK_RESOLVER_S = 3600.0      # no shadow trade resolved for this long while some are overdue
PAPER_TOPUP_KEY = "paper_topup_request"   # `memebot paper-topup` while the bot runs: {"to": SOL, "at": ts}
TICKS_KEEP_S = 7 * 86_400   # held coins' price ticks for the dashboard (#305)
EXIT_PASS_WAIT_S = 1.0   # a pass waits this long at most for its exits; a sale still settling goes on by itself
CLIMB_READ_TIMEOUT_S = 5.0   # the most a BOOST buy waits for the climb read (#203)
PROBE_EVERY_S = 30.0          # how often a blocked site is asked directly whether it answers again
PENDING_CHAIN_EVERY_S = 10.0  # how often watched BOOST coins missing from the scan are read on-chain...
# ...but only once a minute while the scan works and each was last seen 10+ points under the buy level (RPC budget,
# Oct 26: those reads only label the coins that dumped off the board; research/RPC_BUDGET_OCT26.md)
PENDING_CHAIN_SLOW_S, PENDING_NEAR_FRAC = 60.0, 0.10
# a BOOST coin held on the curve and last read under this share of its graduation price is read every
# CURVE_LOW_EVERY_S, not at every fast pass: none of its exits there reads a price (RPC budget, Oct 26)
CURVE_LOW_FRAC, CURVE_LOW_EVERY_S = 0.5, 10.0
# a graduated BOOST coin between the hybrid's verdict and the buyback agent's window is priced from its pool every
# POOL_QUIET_EVERY_S, not at every fast pass: none of its exits there acts on a price (RPC budget, Nov 8). The 2 s
# reads resume POOL_QUIET_MARGIN_S before the window, so the agent's buy is caught against a fresh supply read
POOL_QUIET_EVERY_S, POOL_QUIET_MARGIN_S = 10.0, 10.0
# a watched coin the feed shows quiet is the chain's state (a curve changes only when someone trades on it): with
# feed_reads on it is read on-chain only this often, in case the websocket dropped a notification (Nov 8)
PENDING_FEED_BACKSTOP_S = 300.0
TESTS_READY_KV = "tests_ready_told"   # the registered tests already announced as READY (tests_ready_once)
TIGHT_INSIDER_S = 60.0        # the insider watch's poll in watch mode while the RPC budget is tight (utils/usage.py)
RECORDERS_EVERY_S = 5.0       # the report-only recorders' pass (strategy/recorders.py): their writes and joins
SCAN_CURVE_RETRY_S = 60.0    # a scanned coin whose curve the chain didn't confirm is read again after this
SCAN_NONSTD_SKIP_S = 24 * 3600.0   # ...and one it answered as for good not the standard SOL curve (Nov 23)
# the opportunity ledger's layout ("opp" events, kept forever; fifth review, Part B). 2 (sixth review, Oct 21): "up"
# records carry ok_s (the seconds between scans that worked) and are written every OPP_UPTIME_S; "decide" carries
# decided_at and the rule's own check; watches a restart cut short are restored or ended, never left open
OPP_VERSION = 2
OPP_UPTIME_S = 600.0         # the BOOST scanner's uptime goes into the ledger this often (a crash loses at most this)
OPP_GAP_S = 120.0            # no scan for this long: the scanner wasn't up (asleep, stalled), and its hour is cut there
OPP_PRICE_AFTER_S = (0.0, 7.0)   # the ledger's on-chain curve reads after a look: at it, and when a fill would land
OPP_FAIL_WARN_S = 3600.0     # a ledger write that fails is warned about at most this often (with the count)
# the mint check's answers that say the RPC didn't answer, not that the mint is unsafe (pool_price.mint_problem)
MINT_UNREAD = ("mint not read", "mint unreadable", "mint account not found", "mint account unreadable")
POOL_WATCH_N, POOL_WATCH_TOL = 5, 0.10   # #241: 3 of the last 5 held pools 10%+ off the usual BOOST: say so


def _iso_ts(s) -> float | None:
    try:
        from datetime import datetime

        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp() if s else None
    except ValueError:
        return None


UNKNOWN_OUTCOME = "unknown outcome"   # execution.live: a sent order we couldn't settle (it may have landed)
BUYS_IN_FLIGHT_KEY = "buys_in_flight"   # live buys sent and not settled: what's needed to manage one that landed
ZERO_CONFIRM_S = 30.0       # a sale that reads no tokens closes the position only if they still read none this later
LOOKUP_GRACE_S = 3600.0     # a missing position whose sales can't be looked up waits this long before a write-off
ADOPT_WAIT_S = 120.0        # a landed buy without its record yet: looked up again for this long, then the order's SOL
LATE_SALES_KEY = "late_sales"          # written-off positions with sales whose records may still turn up
ENTRY_FIXES_KEY = "entry_corrections"  # positions whose entry cost was estimated from the order, not its record
CORRECTION_KEEP_S = 7 * 86_400.0       # how long a correction is looked for
UNSAFE_ROUTE = "unsafe route"         # execution.live: a swap refused before signing (it could move our funds)
RECONCILE_KEY = "reconcile"           # kv: the last reconciliation's orphans (memebot doctor) and alerted mints
RECONCILE_SELL_TRIES = 3              # orphan sales tried per coin before leaving it to the owner
SLIPPAGE_MARKERS = ("slippage", "0x1771", "6001", "6002", "6003", "6004", "too little", "too much sol",
                    "price impact", "no route", "could not find any route")


def _slippage_failure(error: str | None) -> bool:
    """A failed order that wider slippage (or another route) could fix, as opposed to an RPC or network hiccup
    (live audit, Oct 6): only these widen the next attempt's slippage."""
    e = (error or "").lower()
    return any(m in e for m in SLIPPAGE_MARKERS)


class LedgerUnread(Exception):
    """The opportunity ledger couldn't be read, which isn't the same as "it holds nothing" (ninth review)."""


def _decision(why: str) -> str:
    """A short, groupable reason for not buying a BOOST trigger (Ideas #154)."""
    w = (why or "").lower()
    for key, label in (("warming up", "switch warming up"), ("shadow trades averaged", "switch off"),
                       ("shadow trades graduated", "switch off"),
                       ("not ready for real money", "not ready for real money"), ("max positions", "slots full"),
                       ("position", "slots full"), ("exposure", "exposure limit"), ("edge", "edge too small"),
                       ("size", "size too small"), ("paused", "paused"), ("kill", "kill switch"),
                       ("daily", "daily loss limit"), ("cooldown", "cooldown"), ("order failed", "order failed"),
                       ("small-buy climb", "small-buy climb"), ("skipped hour", "skipped hour"),
                       ("slow market", "slow market")):
        if key in w:
            return label
    return w[:40] or "not bought"


class Engine:
    def __init__(
        self,
        cfg: Config,
        market: MarketData,
        executor: Executor,
        store: Store,
        clock: Clock | None = None,
        notifier: Notifier | None = None,
        stream: PumpPortalStream | None = None,
        discovery_pollers: list[Callable[[], Awaitable[list[Candidate]]]] | None = None,
        wallet_balance: Callable[[], Awaitable[float]] | None = None,
        creators: CreatorRegistry | None = None,
        reputation: ReputationDB | None = None,
        ml: MLScorer | None = None,
        metadata: MetadataFetcher | None = None,
        net: NetHealth | None = None,
        pool_feed: Any = None,
        pool_prices: Any = None,
    ) -> None:
        self.cfg = cfg
        self.market = market
        self.executor = executor
        if hasattr(executor, "requote"):   # paper: its fill price is read again after its latency (finding 4)
            executor.requote = self._paper_requote
        if hasattr(executor, "on_attempt"):   # each order attempt's steps into the journal (execution/attempts.py)
            executor.on_attempt = self._record_attempt
        self.store = store
        self.clock = clock or Clock()
        self.notifier = notifier or Notifier()
        self.stream = stream
        self.pollers = discovery_pollers or []
        self.wallet_balance = wallet_balance

        self.portfolio = Portfolio(cfg.risk.starting_balance_sol)
        self.risk = RiskManager(cfg.risk)
        self.risk.ignore_pauses = executor.simulated and cfg.risk.paper_ignores_pauses
        self.risk.stage_enforced = not executor.simulated   # the live stage's rules: paper only reports them
        self.costs = CostModel(cfg.execution)
        self.regime = RegimeDetector(cfg.regime)
        self.strategies = [s for s in build_strategies(cfg.strategies) if s.enabled]
        self.creators = creators or CreatorRegistry()
        self.snipers = EarlyBuyerRegistry()
        self.watchlist: dict[str, WatchItem] = {}
        self.tapes: dict[str, TradeTape] = {}
        self.copy_buys: dict[str, dict[str, float]] = {}
        self.copy_wallets = set(cfg.strategies.copytrade.wallets) if cfg.strategies.copytrade.enabled else set()
        self.leaders = LeaderBook()  # what each copied wallet does, and how our copies of it went
        self.stats = EngineStats()
        self.sol_price: float | None = None
        self._stop = asyncio.Event()
        self._curve_enabled = any(s.name == "curve" for s in self.strategies)
        self.paused_strategies: dict[str, str] = {}
        self._closed_pnls: dict[str, list[float]] = {}
        self._summary_day = ""
        self.manual_pause = False
        self.reputation = reputation
        self.ml = ml
        self.metadata = metadata
        self.outcomes = OutcomeTracker(store, on_labeled=self._on_labeled) if cfg.ml.record_observations else None
        self.vault = ProfitVault(cfg.profit_sweep, store)
        self.cold = None   # Oct 26, round 4: the bankroll above cold_sweep.keep_sol to the owner's cold wallet
        if cfg.cold_sweep.enabled:
            from .execution.cold_sweep import ColdSweep

            self.cold = ColdSweep(cfg.cold_sweep, store)
        self.start_equity: float | None = None
        self._bg_tasks: set[asyncio.Task] = set()
        self._exit_tasks: set[asyncio.Task] = set()   # sales running past their pass: awaited at stop (audit Oct 11)
        self._sweep_lock = asyncio.Lock()             # one profit sweep at a time (concurrency audit, Oct 11)
        self._ticks: list[tuple] = []                 # held coins' prices waiting to be written (dashboard, #305)
        self._tick_at: dict[str, float] = {}          # mint -> last tick kept (one a second at most)
        self.review_hook: Callable[[], Awaitable[Any]] | None = None
        self.extra_runners: list[Callable[[], Awaitable[Any]]] = []
        self.telegram = None       # the command reader (notify/telegram_bot.TelegramCommander), when it runs
        self.telegram_out = None   # the Telegram message sender (notify/telegram.TelegramNotifier), when it runs
        self._last_review_day = ""
        # unattended operation
        self.net = net
        self.offline_since: float | None = None
        self.entries_blocked_until = 0.0
        self.outages_today = 0
        self.offline_s_today = 0.0
        self._last_awake_check: float | None = None
        self._last_probe = 0.0
        self._pending_chain_at = 0.0
        self._pending_read_at = 0.0   # the last of those 10 s slots that read the chain (PENDING_CHAIN_SLOW_S)
        self._scan_curve_skip: dict[str, float] = {}   # mint -> when its curve may be read again (Oct 16)
        self.probe_host = probe            # (host) -> None if it answered, else the error
        self.sleeps_today = 0
        self.asleep_s_today = 0.0
        self.heartbeat_file: str | None = None  # touched every minute for the supervisor's stall check
        # whether HEARTBEAT_URL (the outside dead man's switch) is set; None when not known (tests, other runners)
        self.heartbeat_alarm: bool | None = None
        self.config_path: str | None = None     # the config file it was started with (Telegram /switch)
        self.exit_code = 0                       # what `memebot run` exits with (4: restart me)
        self.restart_note: str | None = None    # why the supervisor restarted us, if it did
        self.check_updates = False               # look for a newer version with git (the real run only)
        self.updates_behind: int | None = None
        self.pool_feed = pool_feed  # GeckoTerminal: free trade tape for graduated tokens
        self.pool_prices = pool_prices  # on-chain pool reserves for held tokens (fast exits)
        self._pos_locks: dict[str, asyncio.Lock] = {}
        self._fast_price_at: dict[str, float] = {}
        self._curve_low: dict[str, float] = {}   # mint -> last curve read of a BOOST coin held far below graduation
        self._slip_fails: dict[str, int] = {}   # failed sells a wider slippage could fix, per mint
        # live reconciliation (reconcile_once): buys in flight, sweeps in a row a position read no tokens, and coins
        # held without a position (sweeps in a row seen, alerted, sale attempts)
        self._buying: set[str] = set()
        self._missing: dict[str, int] = {}
        self._zero_since: dict[str, float] = {}       # a sale first read no tokens of this coin at (finding 3)
        self._lookup_failed_since: dict[str, float] = {}   # its sales' look-ups first failed at (finding 3)
        self._lookup_retry_at: dict[str, float] = {}       # ...and are looked up again from
        self._adopt_lock = asyncio.Lock()                  # one adopter of in-flight buys at a time
        self._adopt_zero_seen: dict[str, float] = {}       # an in-flight buy's wallet first read empty at
        self._cash_dirty = False   # a wallet sync was skipped: risk equity waits for the next clean read
        # settlement writes the journal refused (a locked database): retried every minute until they hold, each one
        # rebuilding its journal records then (round 4: a position saved by a later write without its settlement)
        self._unsaved: list[Callable[[], None]] = []
        # live-path audit Oct 15, finding 7: every order out bumps the epoch as it starts and ends, so a wallet read
        # that spanned one isn't taken for the cash (a buy landing during the read was deducted twice)
        self._trade_epoch = 0
        self._orders_out = 0
        self._orphan_seen: dict[str, int] = {}
        self._orphan_alerted: set[str] | None = None   # loaded from the journal on the first sweep
        self._orphan_sells: dict[str, int] = {}
        self._unsafe_alerted: set[str] = set()
        self._price_src: dict[str, str] = {}  # mint -> feed of the last price used for exits
        self._kill_reset_seen = 0.0
        self.swing = None  # SwingPlanner (strategy/swing.py), set by the CLI when strategies.swing is on
        # BOOST strategy (strategy/boost.py), set by the CLI when strategies.boost is on
        self.boost_scanner = None
        self.boost_api = None      # PumpFunApi: recently traded curve coins
        self.shadow = None         # ShadowBook: every trigger, resolved from candles; gates real entries
        self._boost_pending: dict = {}      # mint -> (trigger, shadow trade, since): watched until buy_frac
        self._boost_above: dict[str, float] = {}   # mint -> first scan at buy_frac or more (Ideas #182)
        self._boost_check_due: dict[str, float] = {}   # mint -> when to look again (buy_check_s)
        self._boost_slot_wait: dict[str, float] = {}   # mint -> when its look found every slot taken
        self._mint_supply: dict[str, int] = {}   # mint -> its supply at the last pool read (#263)
        self._pool_base: dict[str, float] = {}   # mint -> its pool's tokens at that read
        self._boost_refused = ""   # why the last _boost_buy's order was refused ("slots full", ...)
        self._boost_rule_check = ""   # the last order's rule check: "pass", "unchecked" (no on-chain read), "refused"
        self._boost_times: dict[str, float] = {}   # the last order's clocks: scan_at, validated_at, submitted_at
        self._buy_sent_at: dict[str, float] = {}   # when a buy went to the executor, by mint (eighth review)
        # the order attempt records (execution/attempts.py): a BOOST buy's decision (the rule's checks done: its clock
        # and time.monotonic()) handed to try_enter, and the id try_enter gave the order it sent (its position's, if
        # it fills), which the opportunity ledger's "decide" carries
        self._buy_decided: dict[str, tuple[float, float]] = {}
        self._buy_ids: dict[str, str] = {}
        self._boost_order_id = ""
        # watch ends whose ledger write failed, retried at each scan until one is on record (eighth review)
        self._ends_unwritten: dict[str, tuple] = {}
        self._reconcile_due = False   # the restart's ledger reconciliation couldn't read the ledger: again next scan
        self._boost_seen: dict[str, float] = {}   # mint -> last scan that saw the watched coin (board or chain)
        self._boost_frac: dict[str, float] = {}   # mint -> its share of the graduation market cap then
        self._opp_failed, self._opp_warned_at = 0, -1e18   # ledger writes that failed, and when that was last said
        self.boost_switched_off = False   # pump.fun's BOOST buyback is off on-chain (Ideas #194)
        self.buyback_watch = None   # BuybackWatch: the buyback read from the chain (strategy/buyback_watch.py)
        self.crowd_watch = None     # CrowdWatch: who else sells into the buyback (strategy/crowd_watch.py)
        # the registered paper tests' drivers (Nov 15; strategy/late_curve.py): their own
        # books, no executor, no wallet. Nothing in BOOST reads them
        self.paper_tests: list = []
        # Nov 21: paper test SD300 (strategy/sd300.py; research/PAPER_TEST_SD300_NOV21.md), a flag on BOOST's buys:
        # told of each look the rule passed, it reads and scores in tasks of its own. Nothing in BOOST reads it
        self.sd300 = None
        # Nov 21: the report-only recorders (strategy/recorders.py; research/quant/RECORDERS_NOV21.md, Part 1): told of
        # what the bot already sees (scans, looks, fills, held curves, the insider watch's polls) through _rec, which
        # never lets one of their failures reach a trade. Nothing reads them back
        self.recorders = None
        if cfg.recorders.part1:
            from .strategy.recorders import Recorders

            self.recorders = Recorders(cfg.recorders, cfg.strategies.boost, store)
        self._rec_failed = 0
        self.pump_channel = None    # PumpChannelWatch: pump.fun's developer channel (strategy/pump_channel_watch.py)
        self._boost_pending_restored = False
        self.pumpswap = None       # PumpSwapApi: finds a graduated position's new pool at once
        self.insider_alarm = None  # InsiderAlarm: sells a BOOST coin whose biggest holders start selling (#179)
        self._boost_fails, self._boost_resume_at, self._boost_warned_at = 0, 0.0, -1e18
        self._opp_up: dict = {}   # this hour's BOOST scans for the opportunity ledger: "from" and counts by outcome
        self._up_unwritten: list[dict] = []   # "up" records whose write failed, written at the next flush
        self._boost_retry_at: dict[str, float] = {}
        self._boost_gate_on: bool | None = None       # last known switch state (alert when it flips)
        self._grad_warned = False   # #232: told that the graduation share is under break-even
        self._pool_warned = False   # #241: told that the pools' BOOST changed size
        self._last_trigger_at: float | None = None    # last BOOST trigger seen (quiet-scanner alert)
        self._sol_seen: list[tuple[float, float]] = []   # (time, SOL/USD) the bot fetched, last ~2 h (Ideas #290)
        self._quiet_warned_at = -1e18
        self._stuck_warned_at = -1e18
        self._health_started: float | None = None
        self._swing_tried: set[tuple[str, int]] = set()  # (mint, day): one entry attempt per signal
        self.migration_curves = (MigrationCurveRecorder(store, minutes=cfg.crowd.migration_curve_minutes)
                                 if cfg.crowd.record_migration_curves else None)
        self._tape_polled: dict[str, float] = {}
        nc = cfg.narrative
        self.narratives = NarrativeRadar(window_s=nc.window_minutes * 60, min_launches=nc.min_launches,
                                         min_heat=nc.min_heat) if nc.enabled else None

    # ------------------------------------------------------------------ state
    def restore_state(self) -> None:
        """Reload cash, risk state and open positions after a restart."""
        if self.shadow is not None:   # the outside review's certification test (#315): started or renewed here
            from .strategy.certify import START_GRACE_S

            self._certify_after = self.clock.now() + START_GRACE_S   # the replays of the gap catch up first
            self._certify_once(self.clock.now(), write=False)
        cash = self.store.kv_get("cash_sol")
        if cash is not None and self.executor.simulated:  # live mode reads cash from the wallet
            self.portfolio.cash_sol = float(cash)
        # a reset made while the bot was stopping (its last save wrote the old pauses back) still applies: compare
        # with the last reset this bot applied, not with the newest request (review, Oct 10)
        self._kill_reset_seen = float(self.store.kv_get("kill_switch_reset_seen") or 0.0)
        rs = self.store.kv_get("risk_state")
        if rs:
            s = self.risk.state
            s.peak_equity = rs.get("peak_equity", 0.0)
            s.kill_switch = rs.get("kill_switch", False)
            s.kill_reason = rs.get("kill_reason")
            s.halted_until_day = rs.get("halted_until_day")
            s.halt_reason = rs.get("halt_reason")
            s.limit_days = list(rs.get("limit_days") or [])
            s.blacklist = set(rs.get("blacklist", []))
            # the daily loss limit counts from the day's first equity, across restarts (engine audit, Oct 6)
            s.day = rs.get("day", "") or s.day
            s.day_start_equity = rs.get("day_start_equity", 0.0) or s.day_start_equity
            # a live stage rule's pause holds across restarts until the owner's reset (risk/stage.py)
            s.stage_pause, s.stage_since = rs.get("stage_pause"), float(rs.get("stage_since") or 0.0)
        self.paused_strategies = self.store.kv_get("paused_strategies") or {}
        self.manual_pause = bool(self.store.kv_get("manual_pause"))
        self.leaders = LeaderBook.from_dict(self.store.kv_get(LEADERS_KEY))
        self.start_equity = self.store.kv_get("start_equity")
        self._last_review_day = self.store.kv_get("last_review_day") or ""
        # rebuild closed history for strategy reviews
        for row in self.store.closed_positions()[-500:]:
            self._closed_pnls.setdefault(row["strategy"], []).append(row["pnl_sol"] or 0.0)
        for row in self.store.open_positions():
            try:
                d = json.loads(row["data"])
                pos = Position(
                    mint=d["mint"], symbol=d["symbol"], strategy=d["strategy"], stage=Stage(d["stage"]),
                    entry_price_usd=d["entry_price_usd"], entry_sol=d["entry_sol"], tokens=d["tokens"],
                    opened_at=d["opened_at"], id=d["id"], remaining_tokens=d["remaining_tokens"],
                    realized_sol=d["realized_sol"], fees_sol=d["fees_sol"], high_price_usd=d["high_price_usd"],
                    entry_liquidity_usd=d.get("entry_liquidity_usd"), tp_levels_hit=d.get("tp_levels_hit", []),
                    last_price_usd=d.get("last_price_usd"), score=d.get("score", 0), creator=d.get("creator"),
                    decimals=d.get("decimals", 6), failed_sells=d.get("failed_sells", 0),
                    pair_address=d.get("pair_address"), entry_mcap_usd=d.get("entry_mcap_usd"),
                    migrated_at=d.get("migrated_at"), boost_sold=d.get("boost_sold", False),
                    boost_mode=d.get("boost_mode"), asleep_s=d.get("asleep_s", 0.0),
                    code_version=d.get("code_version", ""), hybrid_held=d.get("hybrid_held", False),
                    first_failed_sell_at=d.get("first_failed_sell_at"),
                    hybrid_sell=d.get("hybrid_sell", False), pool_open_x=d.get("pool_open_x"),
                    pool_open_s=d.get("pool_open_s"), booked_sigs=list(d.get("booked_sigs") or []),
                    entry_sig=d.get("entry_sig"), entry_estimated=d.get("entry_estimated", False),
                    hybrid_call=d.get("hybrid_call", ""), hybrid_x=d.get("hybrid_x"), hybrid_s=d.get("hybrid_s"),
                    migrated_moved_s=d.get("migrated_moved_s", 0.0), hybrid_moved_s=d.get("hybrid_moved_s"),
                )
                pos.last_update = self.clock.now()   # the restart gap isn't "no price data" (engine audit, Oct 6)
                # the on-chain curve read decides first whether a curve coin graduated while the bot was off: the
                # positions loop runs first at start-up, and an indexer quote naming no AMM (Jupiter's fallback) left
                # a graduate on the curve, so the time stop sold it ("time stop (1390m, +1220%)", no graduation kept)
                self._fast_price_at[pos.mint] = self.clock.now()
                self.portfolio.positions[pos.mint] = pos
            except Exception as exc:
                log.warning("could not restore position %s: %s", row["id"], exc)
        if self.portfolio.positions:
            log.info("restored %d open positions", len(self.portfolio.positions))
            last = self.store.kv_get("last_alive") or self.store.last_equity_ts()
            off = self.clock.now() - last if last is not None else 0.0
            if off >= self.cfg.resilience.sleep_gap_s + 60:   # state is saved once a minute and on a clean stop
                for pos in self.portfolio.positions.values():   # nobody watched them while the bot was off
                    pos.asleep_s += off
                    self.store.upsert_position(pos)

    def persist_state(self) -> None:
        s = self.risk.state
        self.store.kv_set("last_alive", self.clock.now())
        self.store.kv_set("cash_sol", self.portfolio.cash_sol)
        self.store.kv_set(
            "risk_state",
            {
                "peak_equity": s.peak_equity,
                "kill_switch": s.kill_switch,
                "kill_reason": s.kill_reason,
                "halted_until_day": s.halted_until_day,
                "halt_reason": s.halt_reason,
                "limit_days": s.limit_days,
                "blacklist": sorted(s.blacklist),
                "day": s.day,
                "day_start_equity": s.day_start_equity,
                "stage_pause": s.stage_pause,
                "stage_since": s.stage_since,
            },
        )
        self.store.kv_set("mode", self.cfg.mode)   # a live run refuses a paper journal (engine audit, Oct 6)
        self.store.kv_set("paused_strategies", self.paused_strategies)
        self.store.kv_set("manual_pause", self.manual_pause)
        if self.copy_wallets or self.leaders.copies:
            self.store.kv_set(LEADERS_KEY, self.leaders.to_dict())
        if self.start_equity is not None:
            self.store.kv_set("start_equity", self.start_equity)
        self.store.kv_set("kill_switch_reset_seen", self._kill_reset_seen)

    # ------------------------------------------------------------- discovery
    async def add_candidate(self, cand: Candidate) -> None:
        if not self.strategies:
            return  # nothing would evaluate it
        now = self.clock.now()
        if cand.mint in self.watchlist:
            item = self.watchlist[cand.mint].cand
            item.socials.update(cand.socials)
            if cand.stage == Stage.MIGRATED and item.stage != Stage.MIGRATED:
                item.stage, item.migrated_at = Stage.MIGRATED, cand.migrated_at
            return
        if self.portfolio.has_position(cand.mint) or cand.mint in self.risk.state.blacklist:
            return
        if cand.creator is None and self.reputation is not None:
            cand.creator = self.reputation.creator_of(cand.mint)
        if len(self.watchlist) >= self.cfg.discovery.max_watchlist:
            oldest = min(self.watchlist.values(), key=lambda w: w.added_at)
            await self._unwatch(oldest.cand.mint)
        delay = 0.0
        if cand.stage == Stage.CURVE:
            delay = self.cfg.strategies.curve.min_age_s  # let some flow develop first
        self.watchlist[cand.mint] = WatchItem(cand=cand, added_at=now, next_eval=now + delay)
        self.stats.candidates += 1
        if cand.stage == Stage.CURVE and self.stream and self.cfg.discovery.pumpportal_token_trades:
            self.tapes.setdefault(cand.mint, TradeTape(cand.mint, cand.created_at, cand.creator))
            await self.stream.subscribe_tokens([cand.mint])

    def _watch_expired(self, w: WatchItem, now: float) -> bool:
        if now - w.added_at <= self.cfg.discovery.watch_minutes * 60:
            return False
        # A graduated token stays watched for the migration strategy's whole entry window.
        mig = self.cfg.strategies.migration
        if w.cand.stage == Stage.MIGRATED and mig.enabled:
            start = w.cand.migrated_at or w.added_at
            return now - start > mig.max_minutes_after_migration * 60
        return True

    async def _unwatch(self, mint: str) -> None:
        self.watchlist.pop(mint, None)
        if mint in self.tapes and not self.portfolio.has_position(mint):
            self.tapes.pop(mint, None)
            if self.stream:
                await self.stream.unsubscribe_tokens([mint])

    async def on_pump_event(self, ev: PumpEvent) -> None:
        if isinstance(ev, PumpCreate):
            self.creators.record_launch(ev.creator, ev.ts)
            if self.narratives is not None:
                for nar in self.narratives.on_launch(ev.mint, ev.name, ev.symbol, ev.ts):
                    msg = (f"Hot narrative '{nar.keyword}': {nar.launches} launches in "
                           f"{self.cfg.narrative.window_minutes:.0f} min ({nar.heat:.0f}x its normal rate)")
                    log.info(msg)
                    self.store.event("narrative", msg, nar.first_mint, ts=ev.ts)
            self.regime.record_launch(ev.ts)
            if self.reputation is not None:
                self.reputation.record_launch(ev.mint, ev.creator, ev.ts, ev.symbol)
            if self._curve_enabled:
                self._spawn(self._consider_launch(ev))
        elif isinstance(ev, PumpMigration):
            self.regime.record_migration(ev.ts)
            self._rec("on_migration", ev)
            self.store.event("graduation", mint=ev.mint, ts=ev.ts)   # #249: how many the BOOST scanner caught
            try:   # every graduation kept for its 24 h follow-up (memebot/strategy/followup.py; Oct 22)
                self.store.graduate_put(ev.mint, ev.ts, {"pool": ev.pool})
            except Exception as exc:
                log.debug("graduates table: %s", exc)
            held = self.portfolio.positions.get(ev.mint)
            if held is not None and self.pool_prices is None:
                self._mark_graduated(held, ev.ts)
            elif held is not None:   # a feed's word: the curve account decides (security audit)
                self._spawn(self._confirm_graduation(held, ev.ts))
            if self.migration_curves is not None:
                self.migration_curves.on_migration(ev.mint, ev.ts)
            if self.reputation is not None:
                self.reputation.record_graduation(ev.mint, ev.ts)
            if self.cfg.discovery.pumpportal_migrations:
                await self.add_candidate(candidate_from_migration(ev))
        elif isinstance(ev, PumpTrade):
            tape = self.tapes.get(ev.mint)
            if tape is not None:
                tape.add(ev)
                self.snipers.observe(ev, tape.created_at)
            if ev.trader in self.copy_wallets:
                await self._on_leader_trade(ev)

    async def _on_leader_trade(self, ev: PumpTrade) -> None:
        """A copied wallet traded. Buys: copy at once through the guards (fast path), or put the coin on
        the watchlist. Sells: sell ours too (mirror_sells)."""
        ct = self.cfg.strategies.copytrade
        first = self.leaders.is_first_buy(ev.trader, ev.mint)
        self.leaders.on_trade(ev.trader, ev.mint, ev.is_buy, ev.ts, ev.price_sol)
        if not ev.is_buy:
            held = self.portfolio.positions.get(ev.mint)
            if ct.mirror_sells and held is not None and held.is_open and held.strategy == "copytrade" \
                    and self.leaders.positions.get(ev.mint, ev.trader) == ev.trader:
                self._spawn(self._mirror_sell(held, ev))
            return
        if ct.mode == "fade":  # never buy right after a tracked wallet: every buy counts, adds too
            self.copy_buys.setdefault(ev.mint, {})[ev.trader] = ev.ts
            return
        if ct.only_first_buy and not first:
            return
        self.copy_buys.setdefault(ev.mint, {})[ev.trader] = ev.ts
        if ct.fast_path and ev.pool in ("pump", "pump-amm"):
            self._spawn(self._copy_buy(ev))
        elif ev.mint not in self.watchlist:
            await self.add_candidate(Candidate(mint=ev.mint, source="copytrade", first_seen=ev.ts,
                                               stage=Stage.CURVE if ev.pool == "pump" else Stage.UNKNOWN))

    async def _copy_buy(self, ev: PumpTrade) -> None:
        lock = self._pos_locks.setdefault(ev.mint, asyncio.Lock())
        if lock.locked():
            return  # another leader's buy of the same coin is being copied right now
        async with lock:
            await self._copy_buy_locked(ev)

    async def _copy_buy_locked(self, ev: PumpTrade) -> None:
        ct, now, w = self.cfg.strategies.copytrade, self.clock.now(), ev.trader

        def skip(why: str) -> None:
            log.info("copy of %s on %s skipped: %s", w[:6], ev.mint[:6], why)
            self.store.event("skip", f"copy {w[:6]}: {why}", ev.mint, ts=now)

        ok, why = self.leaders.allows(w, ct)
        if not ok:
            return skip(why)
        if self.portfolio.has_position(ev.mint) or ev.mint in self.risk.state.blacklist:
            return
        can, halt = self.risk.can_trade(now)
        if not can or self.manual_pause or self.offline_since is not None or now < self.entries_blocked_until:
            return skip(halt or "entries paused")
        leaders = [x for x, t in self.copy_buys.get(ev.mint, {}).items() if now - t <= ct.window_minutes * 60]
        if len(leaders) < ct.min_distinct_wallets:
            return  # waiting for more tracked wallets to buy it
        self.sol_price = self.sol_price or await self.market.sol_price()
        if not self.sol_price or not ev.price_sol:
            return
        stage = Stage.CURVE if ev.pool == "pump" else Stage.MIGRATED
        price_sol, v_sol, src = None, None, "pumpportal"
        if stage == Stage.CURVE and self.pool_prices is not None:
            try:
                cp = (await self.pool_prices.curve_prices([ev.mint])).get(ev.mint)
            except Exception as exc:
                log.debug("curve price for copy failed: %s", exc)
                cp = None
            if cp is not None and cp.complete:
                return skip("graduated before the copy")
            if cp is not None:
                price_sol, v_sol, src = cp.price_sol, cp.v_sol, "onchain-curve"
            if cp is not None and self.cfg.mode == "live" and (problem := await self._mint_problem(ev.mint)):
                return skip(problem)
        snap = None
        if price_sol is None:
            snap = (await self.market.snapshots([ev.mint], enrich=False)).get(ev.mint)
            if snap is not None and snap.price_usd:
                price_sol = snap.price_sol or snap.price_usd / self.sol_price
        if not price_sol:
            return skip("no current price")
        move = (price_sol / ev.price_sol - 1) * 100
        if move > ct.max_price_move_pct:
            return skip(f"price already {move:+.0f}% past the leader's buy")
        if snap is None:
            mcap_sol = price_sol * PUMP_TOTAL_SUPPLY_TOKENS
            snap = MarketSnapshot(mint=ev.mint, ts=now, price_sol=price_sol, price_usd=price_sol * self.sol_price,
                                  liquidity_usd=2 * (v_sol or ev.v_sol or 0) * self.sol_price,
                                  market_cap_sol=mcap_sol, market_cap_usd=mcap_sol * self.sol_price,
                                  sol_price_usd=self.sol_price, dex_id="pumpfun", sources=[src])
        snap.sol_price_usd = snap.sol_price_usd or self.sol_price
        sig = Signal(mint=ev.mint, symbol=ev.mint[:6], strategy="copytrade", score=100.0,
                     expected_move_pct=ct.expected_move_pct, stage=stage, snapshot=snap, ts=now,
                     reason=f"copy {w[:6]}: bought {move:+.0f}% from its price")
        if await self.try_enter(sig) is not None:
            self.leaders.positions[ev.mint] = w
            self._price_src[ev.mint] = snap.sources[0] if snap.sources else ""

    async def _mirror_sell(self, pos: Position, ev: PumpTrade) -> None:
        """The leader sold: get out right behind it, at about its price."""
        now = self.clock.now()
        lock = self._pos_locks.setdefault(pos.mint, asyncio.Lock())
        price = (ev.price_sol * self.sol_price) if (ev.price_sol and self.sol_price) else (
            pos.last_price_usd or pos.entry_price_usd)
        async with lock:
            if pos.is_open:
                await self._sell(pos, 1.0, f"copied wallet {ev.trader[:6]} sold", True, now, price)

    def _mark_graduated(self, pos: Position, ts: float) -> None:
        """A bonding-curve position graduated: it now trades on the AMM (routing switches to Jupiter)."""
        if pos.stage != Stage.CURVE:
            return
        pos.stage = Stage.MIGRATED
        pos.migrated_at = ts
        # the curve's address isn't the new pool: the canonical PumpSwap pool is derived, never taken from a feed
        try:
            pos.pair_address = canonical_pool(pos.mint)
        except ValueError:   # not a real address (tests)
            pos.pair_address = None
        if self.pool_prices is not None:
            self.pool_prices.forget(pos.mint)
        self.store.upsert_position(pos)   # a crash right after must not restore it as a curve position
        if self.pumpswap is not None:
            self._spawn(self._find_pool(pos))
        log.info("%s graduated while held", pos.symbol)

    async def _mint_problem(self, mint: str) -> str | None:
        """Why the mint isn't a plain pump.fun mint, read on-chain (pool_price.mint_problem); unreadable fails closed."""
        try:
            return (await self.pool_prices.mint_problems([mint])).get(mint, "mint not read")
        except Exception as exc:
            return f"mint unreadable ({exc})"

    async def _confirm_graduation(self, pos: Position, ts: float) -> None:
        """A graduation a feed reported (PumpPortal, an indexer's pair) is refused only when the curve account reads
        not complete: anyone can open a pool for a curve coin. When the chain can't be read the feed's word stands,
        as before: missing a real graduation (held through the dump ~6 min later) costs far more than a fake one."""
        try:
            cp = (await self.pool_prices.curve_prices([pos.mint])).get(pos.mint)
        except Exception as exc:
            log.debug("graduation check for %s failed: %s", pos.symbol, exc)
            cp = None
        if not pos.is_open or pos.stage != Stage.CURVE:
            return
        if cp is not None and not cp.complete:
            log.info("%s: a feed reported a graduation the curve account doesn't show; ignored", pos.symbol)
            return
        self._mark_graduated(pos, min(ts, self.clock.now()))

    async def _find_pool(self, pos: Position) -> None:
        """Ask pump.fun for a just-graduated position's PumpSwap pool, so on-chain pricing picks it up
        within seconds instead of waiting for the indexers."""
        for attempt in range(5):
            try:
                pool = await self.pumpswap.pool(pos.mint)
            except Exception as exc:
                log.debug("pool lookup for %s failed: %s", pos.symbol, exc)
                pool = None
            addr = (pool or {}).get("address")
            if addr:
                if pos.is_open and not pos.pair_address:
                    pos.pair_address = addr
                # the 300 s clock starts at the real graduation, not when we noticed it (a restart, a sleep, an
                # outage or failed curve reads would push the sale towards the dump: engine audit, Oct 6)
                g = _iso_ts((pool or {}).get("timestamp"))
                if g is not None and pos.is_open and pos.migrated_at is not None and g < pos.migrated_at - 1:
                    log.info("%s graduated %.0f s before we noticed: sale clock moved back", pos.symbol,
                             pos.migrated_at - g)
                    if pos.pool_open_s is not None:   # a pool read before this (#286) counts from the real moment too
                        pos.pool_open_s = round(pos.pool_open_s + pos.migrated_at - g, 1)
                    pos.migrated_moved_s = round(pos.migrated_moved_s + pos.migrated_at - g, 1)
                    pos.migrated_at = g
                    self.store.upsert_position(pos)
                return
            await asyncio.sleep(2.0 * (attempt + 1))

    def _spawn(self, coro) -> None:
        task = asyncio.ensure_future(coro)
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)

    async def _consider_launch(self, ev: PumpCreate) -> None:
        """Curve strategy intake: enrich a new launch with its metadata, then keep it only
        if the graduation model (when trained) rates it well above the base rate."""
        cand = candidate_from_create(ev)
        meta = None
        if self.metadata is not None and self.cfg.ml.fetch_launch_metadata:
            meta = await self.metadata.fetch(ev.uri)
            if meta:
                cand.socials.update({k: meta[k] for k in ("twitter", "telegram", "website") if meta.get(k)})
                cand.extra["description"] = meta.get("description")
        if self.ml is not None and self.ml.has("graduation"):
            rep = self.reputation.get(ev.creator) if self.reputation is not None else None
            rec = {
                "ts": ev.ts, "creator": ev.creator, "dev_buy_tokens": ev.initial_buy_tokens,
                "dev_buy_sol": ev.sol_amount, "name": ev.name, "symbol": ev.symbol,
                "description": (meta or {}).get("description"), "mcap_sol": ev.market_cap_sol,
                "twitter": cand.socials.get("twitter"), "telegram": cand.socials.get("telegram"),
                "website": cand.socials.get("website"),
                "creator_prior_launches": max(0, (rep.launches - 1) if rep else 0),
                "creator_prior_grads": rep.graduated if rep else 0,
            }
            p = self.ml.predict_graduation(graduation_features(rec))
            base = self.ml.models["graduation"].base_rate or 0.002
            if p is not None:
                cand.extra["p_graduate"] = p
                if p < base * self.cfg.ml.min_graduation_lift:
                    return
        await self.add_candidate(cand)

    def _on_labeled(self, obs: Obs, rug: int | None, pump: int | None) -> None:
        if rug and self.reputation is not None:
            self.reputation.record_rug(obs.mint, obs.creator)

    def _tape_snapshot(self, mint: str, now: float) -> MarketSnapshot | None:
        tape = self.tapes.get(mint)
        if not tape or not tape.trades or not self.sol_price:
            return None
        last = tape.trades[-1]
        if last.price_sol is None:
            return None
        s = MarketSnapshot(mint=mint, ts=last.ts, price_sol=last.price_sol, price_usd=last.price_sol * self.sol_price,
                           market_cap_sol=last.market_cap_sol, sol_price_usd=self.sol_price,
                           curve_progress=last.progress, sources=["pumpportal"])
        if last.market_cap_sol:
            s.market_cap_usd = last.market_cap_sol * self.sol_price
        if last.v_sol:
            s.liquidity_usd = 2 * last.v_sol * self.sol_price  # virtual depth, both sides
        return s

    # ------------------------------------------------------------ evaluation
    async def evaluate_once(self) -> list[Signal]:
        now = self.clock.now()
        for mint, w in list(self.watchlist.items()):
            if self._watch_expired(w, now):
                await self._unwatch(mint)
        due = [w for w in self.watchlist.values() if w.next_eval <= now]
        if not due:
            return []
        # While trading is halted we keep evaluating (the outcome tracker keeps learning),
        # but no signal is acted on.
        ok, why = self.risk.can_trade(now)
        can_enter = ok and not self.manual_pause and self.offline_since is None and now >= self.entries_blocked_until
        if not can_enter and self.outcomes is None:
            for w in due:
                w.next_eval = now + self.cfg.discovery.reevaluate_every_s
            return []
        due.sort(key=lambda w: w.next_eval)
        due = due[:60]
        self.sol_price = await self.market.sol_price() or self.sol_price
        snaps = await self.market.snapshots([w.cand.mint for w in due])
        signals: list[Signal] = []
        sem = asyncio.Semaphore(max(1, self.cfg.discovery.eval_concurrency))

        async def one(w: WatchItem) -> Signal | None:
            async with sem:
                try:
                    return await self._evaluate_item(w, snaps.get(w.cand.mint), now)
                except Exception:
                    log.exception("evaluation failed for %s", w.cand.mint)
                    return None

        for w in due:
            w.next_eval = now + self.cfg.discovery.reevaluate_every_s
        # Safety checks spend most of their time waiting on the network: check several at once.
        for sig in await asyncio.gather(*(one(w) for w in due)):
            if sig:
                signals.append(sig)
        signals.sort(key=lambda s: s.score, reverse=True)
        if can_enter:
            for sig in signals:
                await self.try_enter(sig)
        return signals

    async def _evaluate_item(self, w: WatchItem, snap: MarketSnapshot | None, now: float) -> Signal | None:
        cand = w.cand
        tape_snap = self._tape_snapshot(cand.mint, now)
        if snap is None:
            snap = tape_snap
        elif tape_snap is not None and cand.stage == Stage.CURVE:
            snap = tape_snap.merge(snap)
        if snap is None or not snap.price_usd:
            return None
        if snap.sol_price_usd is None:
            snap.sol_price_usd = self.sol_price
        cand.stage = resolve_stage(cand, snap, now)
        if not cand.symbol:
            cand.symbol = snap.mint[:6]
        cand.socials.update({k: v for k, v in snap.socials.items() if k not in cand.socials})
        w.pair_address = snap.pair_address or w.pair_address
        w.pool_created_at = snap.pair_created_at or w.pool_created_at
        w.first_price = w.first_price or snap.price_usd
        w.peak_price = max(w.peak_price or 0.0, snap.price_usd)
        w.min_price = min(w.min_price or snap.price_usd, snap.price_usd)
        cand.extra["min_vs_first_price"] = w.min_price / w.first_price if w.first_price else None
        if self.outcomes is not None:
            self.outcomes.observe(cand.mint, snap.price_usd, snap.liquidity_usd, now)
        w.evals += 1
        self.stats.evaluations += 1

        tape = self.tapes.get(cand.mint)
        flow = None
        if tape:
            window = None if cand.stage == Stage.CURVE else self.cfg.crowd.flow_window_minutes * 60
            flow = compute_flow(tape, now=now, snipers=self.snipers, window_s=window)

        if w.safety is None or now - w.safety_at > SAFETY_TTL_S:
            w.safety = await self.market.safety(cand, snap, flow)
            w.safety_at = now
        safety = w.safety
        if not safety.passed:
            self.stats.safety_rejects += 1
            permanent = any(m.lower() in r.lower() for r in safety.hard_fails for m in PERMANENT_FAIL_MARKERS)
            decision = "reject: " + "; ".join(safety.hard_fails[:3])
            self._record_observation(cand, snap, now, safety, None, flow, decision)
            self._journal_eval(now, cand, safety, None, decision, snap, w)
            if permanent:
                await self._unwatch(cand.mint)
            return None

        extra = self._narrative_component(cand, now)
        score = score_token(snap, cand.stage, self.cfg.scoring, safety, flow, cand.socials, extra=extra or None)
        w.last_score = score.total
        feats = self._record_observation(cand, snap, now, safety, score, flow, "watch")
        if self.ml is not None and feats is not None:
            preds = self.ml.predict(feats)
            if preds:
                cand.extra["ml"] = preds
                if preds.get("rug", 0.0) >= self.cfg.ml.rug_block_threshold:
                    decision = f"reject: ML rug risk {preds['rug']:.0%}"
                    self._journal_eval(now, cand, safety, score, decision, snap, w)
                    return None
                comp = self.ml.score_component(preds)
                if comp is not None:
                    score = score_token(snap, cand.stage, self.cfg.scoring, safety, flow, cand.socials,
                                        extra={**extra, "ml": comp})
        ctx = EvalContext(
            cand=cand, snap=snap, safety=safety, score=score, now=now, flow=flow,
            peak_price_usd=w.peak_price, first_price_usd=w.first_price, min_price_usd=w.min_price,
            copy_buyers=self.copy_buys.get(cand.mint, {}),
        )
        best: Signal | None = None
        pending: str | None = None
        for strat in self.strategies:
            try:
                sig = strat.evaluate(ctx)
            except Exception:
                log.exception("strategy %s crashed on %s", strat.name, cand.mint)
                continue
            if sig is None:
                w.signal_streak.pop(strat.name, None)
                continue
            pc5 = snap.price_change_5m
            if pc5 is not None and pc5 > strat.cfg.max_chase_5m_pct:
                w.signal_streak.pop(strat.name, None)
                pending = f"chase:{strat.name}"
                continue
            streak = w.signal_streak.get(strat.name, 0) + 1
            w.signal_streak[strat.name] = streak
            if streak < strat.cfg.confirmations:
                pending = f"confirming:{strat.name}"
                continue
            if best is None or sig.score > best.score:
                best = sig
        decision = f"signal:{best.strategy}" if best else (pending or "watch")
        self._journal_eval(now, cand, safety, score, decision, snap, w)
        if best:
            self.stats.signals += 1
            if self.outcomes is not None and feats is not None:
                self.outcomes.record("signal", cand, snap, now, feats, decision)
        return best

    async def record_migration_curves_once(self) -> int:
        if self.migration_curves is None or self.offline_since is not None:
            return 0
        return await self.migration_curves.update(self.market, self.clock.now())

    async def refresh_pool_tapes_once(self) -> int:
        """Pull the latest trades of graduated tokens' pools (open positions first, then the
        best-scoring candidates) into their trade tapes. Returns the number of pools polled."""
        if self.pool_feed is None or not self.cfg.crowd.pool_trades or self.offline_since is not None:
            return 0
        c = self.cfg.crowd
        now = self.clock.now()
        jobs: list[tuple[str, str, float | None, str | None]] = []
        for p in self.portfolio.open_positions():
            if p.stage != Stage.CURVE and p.pair_address and now - self._tape_polled.get(p.mint, 0.0) >= c.position_poll_s:
                jobs.append((p.mint, p.pair_address, None, p.creator))
        cands = [w for w in self.watchlist.values()
                 if w.cand.stage != Stage.CURVE and w.pair_address and w.safety is not None and w.safety.passed
                 and w.last_score >= c.min_score_to_poll and now - self._tape_polled.get(w.cand.mint, 0.0) >= c.candidate_poll_s]
        cands.sort(key=lambda w: -w.last_score)
        jobs += [(w.cand.mint, w.pair_address, w.pool_created_at or w.cand.migrated_at, w.cand.creator) for w in cands]
        polled = 0
        for mint, pool, created_at, creator in jobs[: c.max_polls_per_cycle]:
            try:
                trades = await self.pool_feed.pool_trades(pool, mint, self.sol_price)
            except Exception as exc:
                log.debug("pool trades for %s failed: %s", mint, exc)
                continue
            self._tape_polled[mint] = now
            polled += 1
            tape = self.tapes.get(mint)
            if tape is None:
                tape = self.tapes[mint] = TradeTape(mint, created_at, creator)
            tape.add_many(trades)
        for m in [m for m in self._tape_polled if m not in self.watchlist and not self.portfolio.has_position(m)]:
            self._tape_polled.pop(m, None)
        return polled

    def _narrative_component(self, cand: Candidate, now: float) -> dict[str, float]:
        """Tag the token with its narrative heat (ML features) and, when the `narrative` score
        weight is above 0, give tokens riding a hot narrative a score component."""
        if self.narratives is None:
            return {}
        symbol = cand.symbol if cand.symbol and cand.symbol != cand.mint[:6] else None
        nar = self.narratives.features(cand.mint, cand.name, symbol, now)
        cand.extra["narrative"] = nar
        if self.cfg.scoring.narrative > 0 and nar["narrative_launches"] >= self.cfg.narrative.min_launches:  # NaN-safe
            return {"narrative": min(1.0, nar["narrative_heat_now"] / 10.0)}
        return {}

    def _record_observation(self, cand: Candidate, snap: MarketSnapshot, now: float, safety: SafetyReport | None,
                            score: Any, flow: Any, decision: str) -> dict | None:
        """Save the token's features the first time we evaluate it (ML training data)."""
        try:
            feats = extract_features(cand, snap, now, safety, score, flow)
        except Exception:
            log.exception("feature extraction failed for %s", cand.mint)
            return None
        if self.outcomes is not None:
            if not self.outcomes.has(cand.mint, "first"):
                self.outcomes.record("first", cand, snap, now, feats, decision)
            elif decision.startswith("reject"):
                self.outcomes.set_decision(cand.mint, decision)
        return feats

    def _journal_eval(self, now: float, cand: Candidate, safety: SafetyReport | None, score: Any,
                      decision: str, snap: MarketSnapshot | None, w: WatchItem) -> None:
        # Journal the first evaluation, every decision change, and every signal (keeps the DB small).
        if w.evals <= 1 or decision != w.last_decision or decision.startswith("signal"):
            self.store.evaluation(now, cand, safety, score, decision, snap)
        w.last_decision = decision

    # --------------------------------------------------------------- entries
    async def try_enter(self, sig: Signal) -> Position | None:
        now = self.clock.now()
        # the decision, for the order's attempt record: a BOOST buy's rule checks done (its caller's), else now
        decided_at, decided_mono = self._buy_decided.pop(sig.mint, None) or (now, time.monotonic())
        sol_price = sig.snapshot.sol_price_usd or self.sol_price
        equity = self.portfolio.equity_sol(sol_price)
        if sig.strategy in self.paused_strategies:
            self.stats.skip(f"strategy paused: {sig.strategy}")
            return None
        ct = self.cfg.strategies.copytrade
        if ct.enabled and ct.mode == "fade":
            recent = [t for t in self.copy_buys.get(sig.mint, {}).values() if now - t <= ct.fade_minutes * 60]
            if recent:
                self.stats.skip("fade: tracked wallet bought recently")
                self.store.event("skip", f"fade mode: {len(recent)} tracked wallet(s) bought in the last "
                                         f"{ct.fade_minutes:.0f} min", sig.mint, ts=now)
                return None
        max_per = getattr(self.cfg.strategy_config(sig.strategy), "max_positions", None)
        ok, why = self.risk.can_open(sig, self.portfolio, equity, now, max_per)
        if not ok:
            self.stats.skip(why)
            return None
        exits = self.cfg.exits_for(sig.strategy)
        buy_fee = getattr(self.cfg.strategy_config(sig.strategy), "priority_fee_sol", None)
        sizing_stop = getattr(self.cfg.strategy_config(sig.strategy), "sizing_stop_pct", None) or exits.stop_loss_pct
        size, binding = self.risk.size_position(
            sig, equity, self.portfolio.cash_sol, sizing_stop,
            self.regime.state.multiplier if getattr(self.cfg.strategy_config(sig.strategy), "regime_sizing", True) else 1.0,
            sol_price, self.portfolio.exposure_sol(), floor_to_min=self.risk.ignore_pauses,
            cap_sol=size_cap_sol(self.cfg) if sig.strategy == "boost" else None,
        )
        if size <= 0:
            self.stats.skip("size too small")
            self.store.event("skip", binding, sig.mint, ts=now)
            return None
        snap = sig.snapshot
        age_h = snap.age_hours(now)
        cost = self.costs.round_trip(size, sig.stage, snap.liquidity_usd, sol_price, snap.market_cap_usd,
                                     snap.dex_id, age_h, buy_priority_fee_sol=buy_fee)
        if not self.costs.edge_ok(sig.expected_move_pct, cost, self._edge_multiple(now)):
            why = f"edge too small: cost {cost.total_pct:.1f}% vs target {sig.expected_move_pct:.0f}%"
            self.stats.skip("edge too small")
            self.store.event("skip", why, sig.mint, ts=now)
            return None
        cand = self.watchlist[sig.mint].cand if sig.mint in self.watchlist else None
        if cand is not None:
            ok, why = await self.market.pretrade_check(cand, snap, size)
            if not ok:
                self.stats.skip("pretrade: " + why)
                self.store.event("skip", why, sig.mint, ts=now)
                if "honeypot" in why:
                    self.risk.state.blacklist.add(sig.mint)
                    await self._unwatch(sig.mint)
                return None
        slippage = sig.slippage_bps or (
            self.cfg.execution.curve_slippage_bps if sig.stage == Stage.CURVE else self.cfg.execution.default_slippage_bps
        )
        req = OrderRequest(
            mint=sig.mint, side=Side.BUY, stage=sig.stage, sol_amount=size, slippage_bps=slippage,
            reason=sig.reason, reference_price_usd=snap.price_usd, liquidity_usd=snap.liquidity_usd,
            market_cap_usd=snap.market_cap_usd, sol_price_usd=sol_price, token_age_hours=age_h,
            priority_fee_sol=buy_fee, dex_id=snap.dex_id,
            # its attempt records' links: the position takes this id if it fills
            decided_at=decided_at, decided_mono=decided_mono, position_id=uuid.uuid4().hex[:12],
            strategy=sig.strategy, model_cost_pct=cost.total_pct,   # the live stage's drag rule measures against it
        )
        creator = self.watchlist[sig.mint].cand.creator if sig.mint in self.watchlist else None

        def journal_send(signature: str) -> None:
            """Before the buy goes out: its row, and what's needed to manage it if it lands while the bot is down."""
            self.store.trade_in_flight(now, None, sig.mint, sig.symbol, sig.strategy, "buy", signature, size, None,
                                       sig.reason)
            info = self.store.kv_get(BUYS_IN_FLIGHT_KEY) or {}
            info[signature] = {"mint": sig.mint, "symbol": sig.symbol, "strategy": sig.strategy,
                               "stage": getattr(sig.stage, "value", str(sig.stage)), "sol": size, "ts": now,
                               "reason": sig.reason, "creator": creator, "decimals": req.decimals,
                               "pair_address": sig.snapshot.pair_address, "score": sig.score,
                               "price_usd": snap.price_usd, "liquidity_usd": snap.liquidity_usd}
            self.store.kv_set(BUYS_IN_FLIGHT_KEY, info)
        req.on_send = journal_send
        t0 = time.monotonic()
        self._buying.add(sig.mint)   # its tokens land before its position opens: not an orphan meanwhile
        self._buy_sent_at[sig.mint] = self.clock.now()   # the order goes to the executor now (eighth review)
        self._buy_ids[sig.mint] = req.position_id
        try:
            with self._order_out():
                fill = await self.executor.buy(req)
        except Exception as exc:
            log.exception("buy failed for %s", sig.mint)
            self.stats.failed_orders += 1
            self.store.event("error", f"buy exception: {exc}", sig.mint, ts=now)
            return None
        finally:
            self._buying.discard(sig.mint)
        latency_ms = (time.monotonic() - t0) * 1000
        if not fill.success:
            self._journal(lambda: self.store.trade(now, None, sig.symbol, sig.strategy, fill, sig.reason,
                                                   latency_ms=latency_ms, sol_usd=self.sol_price))
            if not (fill.error or "").startswith(UNKNOWN_OUTCOME):
                self._settled_buy(fill.signature)     # it can't have landed: nothing to adopt later
            self.portfolio.cash_sol -= fill.fees_sol
            self.stats.failed_orders += 1
            self.store.event("order_failed", fill.error or "", sig.mint, ts=now)
            if (fill.error or "").startswith(UNSAFE_ROUTE):
                await self._unsafe_route(sig.symbol, fill, now)
            if (fill.error or "").startswith(UNKNOWN_OUTCOME):
                # it may have landed: never buy this coin again, and tell the owner to look (live audit, Oct 6)
                self.risk.state.blacklist.add(sig.mint)
                msg = (f"A buy of {sig.symbol} was sent but its outcome is unknown ({fill.error}). The tokens may "
                       f"be in the wallet without the bot tracking them: check the wallet (signature "
                       f"{fill.signature}). The bot won't buy this coin again.")
                log.error(msg)
                await self.notifier.send("error", msg)
            return None
        # the position first: a journal write that fails (a locked database) must not lose a filled buy. The trade and
        # the position are one write, so a stop between them can't keep one without the other (finding 2)
        pos = self.portfolio.open_from_fill(sig, fill, now, creator=creator, decimals=req.decimals,
                                            pos_id=req.position_id)
        # the buy's recovery record goes in the same commit as its position (until then a restart adopts it), and an
        # estimated cost (no record in time) registers its correction there too (fix review, round 3)
        live = not self.executor.simulated
        self._settle_write(lambda: self.store.trade(now, pos.id, sig.symbol, sig.strategy, fill, sig.reason,
                                                    latency_ms=latency_ms, sol_usd=self.sol_price, position=pos,
                                                    kv=self._settle_buy_kv(fill, pos, now) if live
                                                    else self._paper_cash_kv()))
        self.stats.entries += 1
        # the report-only recorders' item 4 (the fill against its decision) and item 5 (its curve watch)
        self._rec("on_fill", "buy", req, fill, self.clock.now(), latency_ms)   # their fields read inside the guard
        if self.outcomes is not None:
            self.outcomes.set_decision(sig.mint, f"traded:{sig.strategy}", traded=True)
        self.watchlist.pop(sig.mint, None)
        tag = "PAPER " if fill.simulated else ""
        at = f"${fill.price_usd:.8g}" if fill.price_usd else "an unknown price"
        await self.notifier.send(
            "buy",
            f"{tag}BUY {sig.symbol} [{sig.strategy}] {fill.sol_amount:.3f} SOL @ {at}\n"
            f"score {sig.score:.0f} | {sig.reason} | cost est {cost.total_pct:.1f}%",
        )
        return pos

    def _record_attempt(self, att) -> None:
        """An order attempt's record (execution/attempts.py), from the executor once its outcome is known: one journal
        write. A write that fails is logged and dropped, never retried on the order's path (the executor guards it).
        The live stage's rules read it then, before the engine can send another order."""
        self.store.attempt(att.row())
        if (msg := self._stage_check()) is not None:
            self._spawn(self.notifier.send("halt", msg))

    def _stage_check(self, now: float | None = None) -> str | None:
        """The first live stage's pause rules on the order record (risk/stage.py; Oct 26, round 4): the owner's
        message when one just broke, else None. Saved at once, so a restart keeps it. Never in a trade's way."""
        try:
            now = self.clock.now() if now is None else now
            msg = live_stage.fire(self.risk, self.store, self.executor.simulated, now, self.costs.account_cost_sol())
        except Exception as exc:
            log.warning("the live stage's rules couldn't be checked: %s", exc)
            return None
        if msg is not None:
            s = self.risk.state
            log.warning(msg)
            self._journal(lambda: self.store.kv_set("risk_state", {**(self.store.kv_get("risk_state") or {}),
                                                                   "stage_pause": s.stage_pause,
                                                                   "stage_since": s.stage_since}))
            self._journal(lambda: self.store.event("halt", msg, ts=now))
        return msg

    def _paper_cash_kv(self) -> dict | None:
        """Paper mode: the cash, for the trade's own commit. It was saved apart from the trade, once a minute
        (persist_state), so a hard stop within that minute restored the old cash next to the new position: a buy's
        stake counted twice, a sale's proceeds gone (the Oct 26 chaos test). Live reads cash from the wallet."""
        return {"cash_sol": self.portfolio.cash_sol} if self.executor.simulated else None

    def _rec(self, hook: str, *args, **kw) -> None:
        """Tell the report-only recorders (strategy/recorders.py) what the bot just saw. Their hooks only add to memory;
        whatever one raises stays here (counted, never logged with a value): a recorder never touches a trade."""
        rec = self.recorders
        if rec is None:
            return
        try:
            getattr(rec, hook)(*args, **kw)
        except Exception as exc:
            self._rec_failed += 1
            try:
                rec.failed(hook, exc, self.clock.now())
            except Exception:
                pass

    def _recorders_attach(self) -> None:
        """The recorders' feeds: the on-chain curve feed's writes and the shadow book's decision paths."""
        if self.recorders is None:
            return
        try:
            self.recorders.attach(feed=getattr(self.boost_api, "feed", None), shadow=self.shadow)
        except Exception as exc:
            log.warning("report-only recorders not attached (%s); trading is unaffected", type(exc).__name__)

    async def recorders_once(self) -> int:
        """The recorders' own pass (their journal writes, joins and pruning: never on a trade's path). Returns the rows
        written."""
        rec = self.recorders
        if rec is None:
            return 0
        held = {p.mint: p.id for p in self.portfolio.open_positions()
                if p.strategy == "boost" and p.stage == Stage.CURVE}
        alarm = self.insider_alarm
        watches = getattr(alarm, "watches", None)
        return rec.once(self.clock.now(), held_curve=held, insider=set(watches) if watches is not None else None,
                        trades=self.shadow.trades if self.shadow is not None else None)

    def _journal(self, write) -> bool:
        """A journal write that must not interrupt trading (a database locked by a report in another window).
        Returns whether it was written."""
        try:
            write()
        except Exception as exc:
            log.error("journal write failed: %s", exc)
            return False
        return True

    def _settle_write(self, write: Callable[[], None]) -> bool:
        """A settlement write (a trade with its position and journal records): if the journal refuses it, it is kept
        and tried again every minute until it holds."""
        if self._journal(write):
            return True
        self._unsaved.append(write)
        return False

    def _retry_unsaved(self) -> None:
        pending, self._unsaved = self._unsaved, []
        for write in pending:
            if not self._journal(write):
                self._unsaved.append(write)
        if pending and not self._unsaved:
            log.warning("%d settlement write(s) the journal refused earlier are saved now", len(pending))

    def _order_out(self):
        """Around every order the executor sends: counts it out and bumps the trade epoch at both ends (finding 7)."""
        from contextlib import contextmanager

        @contextmanager
        def out():
            self._trade_epoch += 1
            self._orders_out += 1
            try:
                yield
            finally:
                self._orders_out -= 1
                self._trade_epoch += 1
        return out()

    def _settle_buy_kv(self, fill: Fill, pos: Position, now: float) -> dict:
        """The journal records a settled buy changes, for the commit that saves its position: its recovery record
        gone, and its entry registered for a correction when its cost was estimated. Read and built with no await in
        between, so nothing else changes them meanwhile."""
        kv: dict = {}
        info = self.store.kv_get(BUYS_IN_FLIGHT_KEY) or {}
        if fill.signature in info:
            info.pop(fill.signature)
            kv[BUYS_IN_FLIGHT_KEY] = info
        if fill.estimated:
            fixes = self.store.kv_get(ENTRY_FIXES_KEY) or {}
            fixes[pos.id] = {"mint": pos.mint, "sigs": [fill.signature], "ts": now, "recorded": fill.sol_amount,
                             "recorded_fees": fill.fees_sol}
            kv[ENTRY_FIXES_KEY] = fixes
        return kv

    def _settled_buy(self, signature: str | None) -> None:
        """A buy's outcome is known: it needs no adopting after a restart."""
        if not signature or self.executor.simulated:
            return
        try:
            info = self.store.kv_get(BUYS_IN_FLIGHT_KEY) or {}
            if info.pop(signature, None) is not None:
                self.store.kv_set(BUYS_IN_FLIGHT_KEY, info)
        except Exception as exc:
            log.error("couldn't clear the in-flight buy %s: %s", signature, exc)

    def _edge_multiple(self, now: float) -> float:
        r = self.cfg.risk
        if r.quiet_hours_edge_multiple > 0 and len(r.quiet_hours_utc) == 2:
            from datetime import datetime, timezone

            hour = datetime.fromtimestamp(now, tz=timezone.utc).hour
            start, end = r.quiet_hours_utc
            quiet = start <= hour < end if start <= end else (hour >= start or hour < end)
            if quiet:
                return max(r.min_edge_multiple, r.quiet_hours_edge_multiple)
        return r.min_edge_multiple

    # ----------------------------------------------------------------- exits
    async def manage_positions_once(self) -> None:
        self._flush_ticks()
        positions = self.portfolio.open_positions()
        if not positions or self.offline_since is not None:
            # Offline: prices are stale and orders can't land. Stale data must not trigger the
            # "no price for 10 minutes" emergency, and paper mode must not fill at old prices.
            return
        now = self.clock.now()
        self.sol_price = await self.market.sol_price() or self.sol_price
        # Positions priced on-chain moments ago are left to the fast loop: mixing a lagging
        # indexer price with the live one would fake "crashes" between the two.
        fresh = 3 * self.cfg.exits.fast_price_interval_s
        # a pool read deliberately slow (_pool_quiet) isn't a missing one: the indexer only after CURVE_FALLBACK_S
        positions = [p for p in positions if now - self._fast_price_at.get(p.mint, -1e18) > fresh
                     and not (self._pool_quiet(p, now)
                              and now - self._fast_price_at.get(p.mint, -1e18) <= CURVE_FALLBACK_S)]
        if self.pool_prices is not None and self.cfg.exits.fast_price:
            # Curve coins move fast and indexers lag them by many seconds. While the curve account
            # can be read on-chain, the indexer price is only a fallback after 30 s without it.
            positions = [p for p in positions if p.stage != Stage.CURVE or
                         (now - p.opened_at > CURVE_FALLBACK_S
                          and now - self._fast_price_at.get(p.mint, -1e18) > CURVE_FALLBACK_S)]
        if not positions:
            return
        snaps = await self.market.snapshots([p.mint for p in positions], enrich=False)
        # All positions in parallel: one slow sell must not delay another position's exit.
        await self._run_exit_jobs([self._manage_locked(p, snaps.get(p.mint), now) for p in positions])

    async def _manage_locked(self, pos: Position, snap: MarketSnapshot | None, now: float) -> None:
        lock = self._pos_locks.setdefault(pos.mint, asyncio.Lock())
        if lock.locked():
            return  # already being handled (e.g. a sell in flight); never queue a second decision
        async with lock:
            try:
                await self._manage_position(pos, snap, now)
            except Exception:
                log.exception("position management failed for %s", pos.symbol)

    async def swing_once(self) -> int:
        """Daily swing strategy: sell holdings whose close fell below their average, then buy coins
        that crossed above theirs. Runs hourly; the planner only fetches new candles once a day.
        Returns the number of orders attempted."""
        if self.swing is None or self.offline_since is not None:
            return 0
        now = self.clock.now()
        if not await self.swing.refresh(now):
            return 0
        day = self.swing.last_day
        orders = 0
        held = [p for p in self.portfolio.open_positions() if p.strategy == "swing"]
        if held:
            snaps = await self.market.snapshots([p.mint for p in held], enrich=False)
            for pos in held:
                why = self.swing.exit_reason(pos.mint)
                lock = self._pos_locks.setdefault(pos.mint, asyncio.Lock())
                if why is None or lock.locked():
                    continue
                snap = snaps.get(pos.mint)
                price = (snap.price_usd if snap else None) or pos.last_price_usd or pos.entry_price_usd
                async with lock:
                    if pos.is_open:
                        await self._sell(pos, 1.0, why, False, now, price, snap)
                        orders += 1
        holding = {p.mint for p in self.portfolio.open_positions()}
        todo = [(m, sym, why) for m, sym, why in self.swing.entries()
                if m not in holding and (m, day) not in self._swing_tried]
        if not todo or now < self.entries_blocked_until:
            return orders
        cfg = self.cfg.strategies.swing
        snaps = await self.market.snapshots([m for m, _, _ in todo], enrich=False)
        for mint, symbol, why in todo:
            self._swing_tried.add((mint, day))
            snap = snaps.get(mint)
            if snap is None or not snap.price_usd:
                continue
            if snap.sol_price_usd is None:
                snap.sol_price_usd = self.sol_price
            sig = Signal(mint=mint, symbol=symbol, strategy="swing", score=100.0,
                         expected_move_pct=cfg.expected_move_pct, reason=why, stage=Stage.ESTABLISHED, snapshot=snap)
            await self.try_enter(sig)
            orders += 1
        return orders

    async def boost_once(self) -> int:
        """BOOST strategy scan: record every trigger as a shadow trade; buy it while the shadow
        trades of the last day are in profit. Returns the number of entries."""
        if self.boost_scanner is None or self.boost_api is None:
            return 0
        now = self.clock.now()
        if self.offline_since is not None:
            self._opp_scan(now, "offline")
            return 0
        if now < self._boost_resume_at:
            # backing off pump.fun: the watched coins still get their look and buy from on-chain curve prices
            self._opp_scan(now, "backoff")
            self._rec("on_scan", [], now)   # the recorders' looks still take the feed's state
            return await self._boost_pending_check([], now)
        try:
            coins, source = await self.boost_api.scan_coins()
        except Exception as exc:
            # Usually HTTP 429: pump.fun rate-limits shared IPs (VPNs, cloud). Back off, and say so,
            # because a scanner that can't see coins makes the strategy silently idle.
            self._opp_scan(now, "failed")
            self._boost_fails += 1
            if self._boost_fails >= 5:
                self._boost_resume_at = now + min(120.0, 5.0 * self._boost_fails)
            if self._boost_fails == 20 or (self._boost_fails > 20 and now - self._boost_warned_at > 3600):
                self._boost_warned_at = now
                msg = (f"BOOST scanner: pump.fun refused {self._boost_fails} scans in a row ({exc}). If you use a "
                       f"VPN, its shared IP may be rate-limited; the strategy sees no coins until this clears.")
                log.warning(msg)
                self.store.event("error", msg, ts=now)
            else:
                log.debug("boost scan failed: %s", exc)
            self._rec("on_scan", [], now)
            return await self._boost_pending_check([], now)
        self._boost_fails = 0
        self._opp_scan(now, "scans")
        src_key = f"scans_{source}" if source in ("board", "chain", "list") else "scans_other"
        self._opp_up[src_key] = self._opp_up.get(src_key, 0) + 1   # Nov 22: where the scans' coins came from (counts)
        coins = [c for c in coins if isinstance(c, dict)]   # a null row broke every scan it sat on (Oct 26 chaos test)
        self._rec("on_scan", coins, now)   # before this scan's looks: a look's path starts at the next scan
        entries = await self._boost_pending_check(coins, now)
        await self._scan_curves(coins, now)
        triggers = self.boost_scanner.scan(coins, now)
        for key, n in self.boost_scanner.skips.items():   # the scanner's own cuts, counted in the ledger's "up" records
            self._opp_up[key] = self._opp_up.get(key, 0) + n
        self.boost_scanner.skips.clear()
        if not triggers:
            return entries
        self._last_trigger_at = now
        self._opp_up["triggers"] = self._opp_up.get("triggers", 0) + len(triggers)
        for t in triggers:
            t.features["scan_source"] = source   # "board" (from Oct 16) or the old "list"
        ok, why = self._boost_can_buy(now)
        self.sol_price = await self.market.sol_price() or self.sol_price
        sol_1h = self._sol_move_1h(now)
        pace = self.regime.pace(now) if self.stream is not None else {}
        cfg = self.cfg.strategies.boost
        for t in triggers:
            if sol_1h is not None:
                t.features["sol_1h_pct"] = sol_1h   # a market-wide risk-off hour shouldn't pass for a BOOST change
            t.features.update(pace)                 # Ideas #157: launches and graduations in the last hour
            st = None
            if self.shadow is not None:
                st = self.shadow.record(t, traded=ok)
                if cfg.record_trigger_context:
                    if self.shadow.rpc is not None:
                        self._spawn(self.shadow.holders_at_trigger(st))
                    creator = t.features.get("creator")
                    if self.reputation is not None and creator:  # Ideas #109: what the bot saw them do before
                        try:
                            rep = self.reputation.get(creator)
                        except Exception as exc:
                            log.debug("creator history for %s: %s", t.symbol, exc)
                            rep = None
                        if rep is not None:
                            self.shadow.add_features(st, {"creator_launches_seen": rep.launches,
                                                          "creator_graduated_seen": rep.graduated,
                                                          "creator_rugged_seen": rep.rugged})
            at_level = cfg.buy_frac is not None and t.frac >= cfg.buy_frac
            delay = cfg.buy_check_s or cfg.buy_confirm_s
            waiting = cfg.buy_frac is not None and (not at_level or delay > 0)
            if at_level and waiting:
                self._mark_above(t.mint, st, now)
            action = (f"watching until {cfg.buy_frac:.0%}" if waiting and not at_level
                      else f"at {cfg.buy_frac:.0%}, buying if it's still there in {delay:.0f}s" if waiting
                      else "buying" if ok else f"shadow only, {why}")
            note = (f"{t.symbol} reached {t.frac:.0%} of the graduation market cap "
                    f"({t.below_peak_pct:.0f}% below its high): {action}")
            log.info("BOOST trigger: %s", note)
            # best effort, like the ledger's writes: one refused write raised out of this loop and lost the scan's
            # other triggers for good, the scanner having marked them seen (the Oct 26 chaos test)
            self._journal(lambda: self.store.event("boost_trigger", note, t.mint, ts=now))
            self._opp("watch", t.mint, now, symbol=t.symbol, frac=round(t.frac, 4),
                      below_peak_pct=round(t.below_peak_pct, 1), waits=waiting, gate=ok, gate_why=why)
            if waiting:
                # bought when it has reached (and held) buy_frac, checked on every scan, unless it graduates first
                self._boost_pending[t.mint] = (t, st, now)
                if st is not None:
                    self.shadow.set_decision(st, f"waiting for {cfg.buy_frac:.0%}")
                continue
            self._opp("look", t.mint, now, frac=round(t.frac, 4), held_s=0.0, watched_s=0.0)
            bought = await self._boost_buy(t, st, ok, why, now)
            self._end_watch(t.mint, st, now, why="decided", bought=bool(bought))
            entries += bought
        return entries

    def _opp(self, stage: str, mint: str | None, now: float, **data) -> bool:
        """The opportunity ledger (fifth outside review, Part B, Oct 20): each BOOST trigger's stages as they
        happen, never overwritten. "watch" (the trigger), "look" (its look passed: the coin was buyable by the rule),
        "decide" (the gate's and the order's answer: bought, or why not), "end" (it left the watch, and why); "restore"
        (watched again after a restart), "price" (the curve on-chain at the look and when a fill would land) and "up"
        (the scanner's hour: scans that worked, failed, backed off, offline).
        The shadow book keeps one decision a coin, the last (a coin that passed its look and found no slot reads
        "slots full" whatever ended its watch); this keeps them all, so the coins the bot's own rule could buy are
        counted apart from the replay's and from what it did buy. Recording only: it changes no decision."""
        try:
            self.store.event("opp", stage, mint, data={"v": OPP_VERSION, "stage": stage, **data}, ts=now)
            return True
        except Exception as exc:
            # a lost record is a gap in the ledger the certification can't see: said out loud (sixth review, finding 5)
            self._opp_failed += 1
            if now - self._opp_warned_at >= OPP_FAIL_WARN_S:
                self._opp_warned_at = now
                log.warning("opportunity ledger: %d write(s) failed so far, the latest: %s", self._opp_failed, exc)
            return False

    async def _opp_prices(self, mint: str, at: float) -> None:
        """The look's own prices for the ledger: the curve read on-chain at the look and OPP_PRICE_AFTER_S later, as
        shares of the graduation price (1.0: graduated by then). A scorer anchored at the bot's decision
        (research/EDGE_TEST.md, item 2) needs an entry price for every coin the look passed, bought or not; paper
        fills only the ones it buys. Recording only."""
        out: dict[str, float | None] = {}
        for d in OPP_PRICE_AFTER_S:
            wait = at + d - self.clock.now()
            if wait > 0:
                await asyncio.sleep(wait)   # as _price_after_buy: real seconds, whatever clock the engine runs on
            try:
                cp = (await self.pool_prices.curve_prices([mint])).get(mint)
            except Exception as exc:
                log.debug("ledger price for %s: %s", mint, exc)
                cp = None
            out[f"{d:g}"] = (None if cp is None else 1.0 if cp.complete
                             else round(cp.price_sol * PUMP_TOTAL_SUPPLY_TOKENS / PUMP_GRADUATION_MCAP_SOL, 5))
        self._opp("price", mint, self.clock.now(), look_at=round(at, 1), frac=out)

    def _opp_scan(self, now: float, outcome: str) -> None:
        """Count one BOOST scan for the ledger's "up" records: from the first scan to the last, written every
        OPP_UPTIME_S or when the scans stopped for a while (a sleep, a stall, a restart), so a gap is never counted up.
        ok_s (sixth review, finding 6): only the time between two scans that both worked counts as seeing coins; a
        scan that failed, backed off or ran offline breaks it, so failing for an hour isn't an hour up. It measures the
        coin list's scans, not every read behind a decision (seventh review, finding 5): the on-chain curve reads that
        failed after a good scan are counted apart (curve_failed; those coins are read again at the next scan)."""
        up = self._opp_up
        if up and (now - up["from"] >= OPP_UPTIME_S or now - up["last"] > OPP_GAP_S):
            gap = now - up["last"] > OPP_GAP_S
            last, ok_last = up["last"], up.get("ok_last")
            self._opp_flush(now)
            if not gap:   # a record full of time: the next goes on from its end, the chain of scans unbroken
                up.update({"from": last, "last": last, "ok_last": ok_last})
        up.setdefault("from", now)
        up["last"] = now
        up[outcome] = up.get(outcome, 0) + 1
        if outcome == "scans":
            if up.get("ok_last") is not None:
                up["ok_s"] = up.get("ok_s", 0.0) + now - up["ok_last"]
            up["ok_last"] = now
        else:
            up["ok_last"] = None

    def _opp_flush(self, now: float) -> None:
        """Write the scans since the last "up" record and start afresh (also at a clean stop: seventh review,
        finding 5, the last interval was lost). A record whose write fails is kept and written, in order, at the
        next flush (eighth review: a failed write dropped the interval)."""
        while self._up_unwritten and self._opp("up", None, now, **self._up_unwritten[0]):
            self._up_unwritten.pop(0)
        up = self._opp_up
        if up.get("from") is None:
            return
        rec = {"from": round(up.pop("from"), 1), "to": round(up.pop("last"), 1)}
        up.pop("ok_last", None)
        rec.update(up, ok_s=round(up.get("ok_s", 0.0), 1))
        # the market's pace with it, a time series every ~10 min apart from the triggers (Oct 22): launches and
        # graduations in the last hour, and the SOL price
        rec.update(self.regime.pace(now), sol_usd=round(self.sol_price, 2) if self.sol_price else None)
        up.clear()
        if self._up_unwritten or not self._opp("up", None, now, **rec):
            self._up_unwritten = (self._up_unwritten + [rec])[-1000:]

    async def _scan_curves(self, coins: list[dict], now: float) -> None:
        """pump.fun's coin records stopped carrying the curve's reserves on Oct 16, so the scanner's standard-curve
        check would pass nothing. Each coin the scanner is about to judge (at the trigger level, not judged yet) has
        its bonding curve read on-chain, all in one request: the reserves and the Mayhem flag come from the chain. A
        curve the chain doesn't confirm (not pump.fun's standard SOL curve, or not readable yet) is left without them
        and read again after SCAN_CURVE_RETRY_S. Without an on-chain reader, pump.fun's own fields stand in."""
        cfg = self.cfg.strategies.boost
        # only plain pump.fun coins: another launchpad's coins on the board (Meteora DBC) never have a pump.fun
        # curve, and the scanner skips them anyway (Oct 22 smoke run: re-read every minute, they made most of the
        # "curve reads that didn't answer")
        need = [c for c in coins if c.get("mint") and c.get("virtual_sol_reserves") is None and not c.get("complete")
                and plain_pump_coin(c) and c["mint"] not in self.boost_scanner.seen
                and row_num(c.get("market_cap")) / PUMP_GRADUATION_MCAP_SOL >= cfg.entry_frac
                and now >= self._scan_curve_skip.get(c["mint"], 0.0)][:100]
        if not need:
            return
        if self.pool_prices is None:
            for c in need:
                if c.get("program") in (None, "pump") and row_num(c.get("total_supply")) == 10**15:
                    v_sol = (row_num(c.get("market_cap")) / PUMP_TOTAL_SUPPLY_TOKENS * PUMP_CURVE_K) ** 0.5
                    if v_sol > 0:
                        c["virtual_sol_reserves"], c["virtual_token_reserves"] = v_sol * 1e9, PUMP_CURVE_K / v_sol * 1e6
            return
        failed = False
        try:
            curves = await self.pool_prices.curve_prices([c["mint"] for c in need])
        except Exception as exc:
            log.debug("scan curves on-chain: %s", exc)
            self._opp_up["curve_failed"] = self._opp_up.get("curve_failed", 0) + 1
            curves, failed = {}, True
        # every coin whose curve didn't come back, a failed batch's included (eighth review: only thrown batches
        # were counted). A failed batch is read again at the next scan; a coin the chain answered without is read
        # again after SCAN_CURVE_RETRY_S (below; the Oct 22 smoke run found an empty answer re-read every scan)
        missing = sum(1 for c in need if curves.get(c["mint"]) is None)
        if missing:
            self._opp_up["curve_missing"] = self._opp_up.get("curve_missing", 0) + missing
            # Nov 22, counts only: which of them the RPC didn't answer (a batch that raised) and which it answered
            # without pump.fun's standard SOL curve (re-read every SCAN_CURVE_RETRY_S while on the board)
            key = "curve_missing_failed" if failed else "curve_missing_answered"
            self._opp_up[key] = self._opp_up.get(key, 0) + missing
        if failed:
            return
        # Nov 23: a coin the chain answered with a curve that is for good not the standard SOL one (pool_price's
        # nonstandard_curve: another quote, another constant product) is never judged by the scanner (standard_curve);
        # it isn't read again every minute for its life on the board (18,465 re-reads on Nov 23's doctor)
        nonstd = getattr(self.pool_prices, "nonstandard", None)
        nonstd = nonstd if isinstance(nonstd, dict) else {}
        for c in need:
            cp = curves.get(c["mint"])
            if cp is None or cp.v_sol <= 0:
                self._scan_curve_skip[c["mint"]] = now + (SCAN_NONSTD_SKIP_S if c["mint"] in nonstd
                                                          else SCAN_CURVE_RETRY_S)
                continue
            if cp.complete:
                c["complete"] = True
                continue
            c["virtual_sol_reserves"], c["virtual_token_reserves"] = cp.v_sol * 1e9, PUMP_CURVE_K / cp.v_sol * 1e6
            if cp.mayhem and not c.get("mayhem"):
                c["mayhem"] = True
        for m in [m for m, t in self._scan_curve_skip.items() if t < now - 3600]:
            del self._scan_curve_skip[m]

    async def _boost_pending_onchain(self, seen: dict, now: float) -> dict[str, dict]:
        """Watched coins missing from the scan: pump.fun's recently-traded list spans only ~15 s of trading (a
        coin near 85% is in it on ~80% of scans) and drops a coin once it graduates, so a coin that graduated
        unseen used to time out as "never reached 85%". Read their bonding curves on-chain instead, all in one
        request, at most every PENDING_CHAIN_EVERY_S. While the scan works and none of them needs it (_pending_near),
        only every PENDING_CHAIN_SLOW_S (RPC budget, Oct 26); the 10 s slots stay where they were, so a coin near the
        buy level, or any coin once the scan fails, is read when it always was."""
        if self.pool_prices is None or now - self._pending_chain_at < PENDING_CHAIN_EVERY_S:
            return {}
        missing = [m for m in self._boost_pending if m not in seen][:100]
        if not missing:
            return {}
        self._pending_chain_at = now
        if seen and now - self._pending_read_at < PENDING_CHAIN_SLOW_S and not self._pending_near(missing, now):
            return {}
        self._pending_read_at = now
        try:
            curves = await self._curve_read(missing, PENDING_FEED_BACKSTOP_S)
        except Exception as exc:
            log.debug("pending curves on-chain: %s", exc)
            return {}
        return {m: {"mint": m, "market_cap": cp.price_sol * PUMP_TOTAL_SUPPLY_TOKENS, "complete": cp.complete,
                    "virtual_sol_reserves": cp.v_sol * 1e9} for m, cp in curves.items()}

    def _pending_near(self, missing: list[str], now: float) -> bool:
        """Whether a watched coin missing from a working scan still needs the 10 s read: last seen within
        PENDING_NEAR_FRAC of the buy level (its look or buy can hang on that read: the board's fallback, the old
        recently-traded list, misses a coin at 85% on ~1 scan in 5), or unseen since before the last slow read (it
        failed: a coin unseen for OPP_GAP_S when its wait runs out is "unobserved", not "never reached")."""
        near = self.cfg.strategies.boost.buy_frac - PENDING_NEAR_FRAC
        for m in missing:
            t, _, since = self._boost_pending[m]
            if self._boost_frac.get(m, getattr(t, "frac", 1.0)) >= near \
                    or now - self._boost_seen.get(m, since) > PENDING_CHAIN_SLOW_S:
                return True
        return False

    async def _onchain_price_usd(self, pos: Position) -> float | None:
        """A held coin's price read now from its curve or pool on-chain, or None (no reader, no pool, a failed read)."""
        if self.pool_prices is None or not self.sol_price:
            return None
        try:
            if pos.stage == Stage.CURVE:
                cp = (await self.pool_prices.curve_prices([pos.mint])).get(pos.mint)
                return cp.price_sol * self.sol_price if cp is not None and not cp.complete and cp.price_sol else None
            if pos.pair_address:
                pp = (await self.pool_prices.prices([(pos.mint, pos.pair_address)])).get(pos.mint)
                return pp.price_sol * self.sol_price if pp is not None and pp.price_sol else None
        except Exception as exc:
            log.debug("on-chain price of %s: %s", pos.symbol, exc)
        return None

    async def _paper_requote(self, req: OrderRequest) -> float | None:
        """Paper's fill price after its latency (outside review, finding 4): the curve's or the pool's price read
        again on-chain, so a move while the order is on its way costs paper what it would cost a real one. None (the
        decision's price stands) without an on-chain reader, a SOL price, or the coin's pool."""
        if self.pool_prices is None or not self.sol_price:
            return None
        if req.stage == Stage.CURVE:
            cp = (await self.pool_prices.curve_prices([req.mint])).get(req.mint)
            if cp is None or (not cp.complete and not cp.price_sol):
                # the chain answered without this coin's curve: no price, as live would have no route (fix review)
                raise LookupError(f"no curve price for {req.mint}")
            if cp.complete:
                # completed while the order was on its way: the curve takes no more trades, buys or sales, until the
                # migration (pump.fun's own documentation), so live's order fails; paper's mustn't fill at the
                # decision's price (seventh review, finding 14, for buys; eighth review, for sales: the sale is
                # tried again and goes through the pool once the position has moved there)
                raise LookupError("the curve completed before the fill")
            return cp.price_sol * self.sol_price
        pos = self.portfolio.positions.get(req.mint)
        if pos is None or not pos.pair_address:
            return None
        pp = (await self.pool_prices.prices([(req.mint, pos.pair_address)])).get(req.mint)
        if pp is None or not pp.price_sol:
            raise LookupError(f"no pool price for {req.mint}")
        return pp.price_sol * self.sol_price

    def _boost_can_buy(self, now: float) -> tuple[bool, str]:
        """(may buy a BOOST coin now, why not): the shadow switch, the live readiness gate, risk halts."""
        ok, why = self.shadow.gate(now) if self.shadow is not None else (True, "")
        if not ok and self.executor.simulated and self.cfg.strategies.boost.paper_ignores_switch:
            ok, why = True, f"switch off ({why}), paper buys anyway"
        if self.boost_switched_off:   # no buyback, no strategy: paper too
            ok, why = False, "pump.fun's BOOST buyback is switched off on-chain"
        if ok and not self.executor.simulated and self.cfg.strategies.boost.live_gate and self.shadow is not None:
            ready, reason = self.shadow.readiness(now)
            if not ready:
                ok, why = False, f"not ready for real money: {reason}"
        can, halt = self.risk.can_trade(now)
        if not can or self.manual_pause or now < self.entries_blocked_until:
            ok, why = False, halt or "entries paused"
        elif ok and (pause := self.risk.pause(now)):
            why = f"{pause}, paper buys anyway" + (f"; {why}" if why else "")
        # the rule's own refusals run whatever the account said, and win over it (ninth review: a paused account
        # hid them, so a coin the night skip refuses was recorded as an account refusal of a passing coin)
        hour = time.gmtime(now).tm_hour
        if hour in self.cfg.strategies.boost.skip_hours_utc:   # #285: the shadow book still records it
            return False, f"skipped hour: {hour:02d}:00 UTC is in strategies.boost.skip_hours_utc (#285)"
        cut = self.cfg.strategies.boost.slow_market_max_grads
        if cut > 0:   # #157: only with the feeds up the whole hour; without them (or the journal) it buys
            try:
                pace = self.store.market_pace(now)
            except Exception as exc:
                log.warning("market pace read failed, buying without the slow-market check: %s", exc)
                pace = {"g": cut + 1, "gap_s": float("inf")}
            if pace["gap_s"] <= PACE_MAX_GAP_S and pace["g"] <= cut:
                return False, f"slow market: {pace['g']} graduations in the last hour, {cut} or fewer (#157)"
        return ok, why

    def _mark_above(self, mint: str, st, now: float) -> None:
        """The first scan at buy_frac, also kept in the shadow trade, so a restart carries the look's clock on."""
        if mint not in self._boost_above:
            self._boost_above[mint] = now
            if st is not None and self.shadow is not None:
                self.shadow.add_features(st, {"above_at": round(now, 1)})

    def _watch_ended(self, st, now: float) -> None:
        """The shadow trade's mark that its watch has its end in the ledger (a restart doesn't end it again)."""
        if st is not None and self.shadow is not None:
            self.shadow.add_features(st, {"watch_ended": round(now, 1)})

    def _drop_pending(self, mint: str, st, decision: str) -> None:
        self._boost_pending.pop(mint, None)
        self._boost_above.pop(mint, None)
        self._boost_check_due.pop(mint, None)
        self._boost_seen.pop(mint, None)
        self._boost_frac.pop(mint, None)
        waited = self._boost_slot_wait.pop(mint, None)
        now = self.clock.now()
        self._end_watch(mint, st, now, why=decision, slot_wait_since=waited)
        if waited is not None:
            decision = "slots full"   # it passed its look but never got a slot: that's why it wasn't bought
        if st is not None and self.shadow is not None:
            self.shadow.set_decision(st, decision)

    def _end_watch(self, mint: str, st, now: float, since: float | None = None, until: float | None = None,
                   **data) -> bool:
        """A watch's one end in the ledger (eighth and ninth reviews). Written only when the ledger, read first,
        holds no end of this watch (since its trigger); a read that fails defers it, never writes blind. The trade
        is marked ended only once its end is on record. A deferred or failed end is kept and tried again at every
        scan (_retry_ends); after a restart the ledger itself is read for watches without an end (_reconcile_ends),
        whatever the trade's decision says by then."""
        since = since if since is not None else (st.ts if st is not None else now) - 1.0
        try:
            if self._ledger_end(mint, since, until) is not None:
                self._ends_unwritten.pop(mint, None)
                self._watch_ended(st, now)
                return True
        except LedgerUnread as exc:
            log.debug("%s", exc)
            self._ends_unwritten[mint] = (st, since, until, data)
            return False
        if until is not None:   # an earlier watch's end, written after a later watch: dated just before that one
            data = {**data, "for_watch_at": round(since + 1.0, 1)}
        at = now if until is None else min(now, until - 0.1)
        # never before its own watch (since + 1): a clock stepped back between the two (an NTP correction after a
        # resume) put the end first in time order, so the restart's reconciliation read the watch as open and
        # _ledger_end, looking from the watch on, missed the end: a second one was written (the Oct 26 chaos test)
        if self._opp("end", mint, max(at, since + 1.0), **data):
            self._ends_unwritten.pop(mint, None)
            self._watch_ended(st, now)
            return True
        self._ends_unwritten[mint] = (st, since, until, data)
        return False

    def _retry_ends(self, now: float) -> None:
        """The watch ends deferred or failed, tried again (one each, never two: the ledger is read first). Never
        stops the scan it runs in (ninth review: a second failure raised TypeError there, every scan)."""
        for mint, (st, since, until, data) in list(self._ends_unwritten.items()):
            try:
                self._end_watch(mint, st, now, since=since, until=until, **{**data, "retried": True})
            except Exception as exc:
                log.warning("watch end for %s: %s", mint, exc)
        if self._reconcile_due:
            self._reconcile_ends(now)

    def _reconcile_ends(self, now: float) -> int:
        """After a restart, every watch in the ledger without an end after it (before the same mint's next watch)
        gets one, unless it is being watched again: a terminal decision whose end write failed, a crash between a
        watch and its end, a trade older than the shadow book's 30 days in memory. The ledger decides, not the
        trade's decision. A ledger it can't read is tried again at the next scan (ninth review: it was given up on
        until the next restart). Returns how many ends it wrote."""
        try:
            rows = self.store.query("SELECT mint, message, ts FROM events WHERE kind = 'opp' AND message IN "
                                    "('watch', 'end') AND mint IS NOT NULL ORDER BY mint, ts, id", ())
        except Exception as exc:
            log.debug("ledger reconciliation: %s", exc)
            self._reconcile_due = True
            return 0
        self._reconcile_due = False
        trades = {st.mint: st for st in self.shadow.trades} if self.shadow is not None else {}
        open_watches: list[tuple[str, float, float | None]] = []   # (mint, its watch, the mint's next watch)
        last: dict[str, float | None] = {}     # each mint's latest watch still without an end
        for r in rows:
            m, msg, ts = r["mint"], r["message"], r["ts"]
            if msg == "watch":
                if last.get(m) is not None:    # a second watch while the first had no end: that one is open
                    open_watches.append((m, last[m], ts))
                last[m] = ts
            elif last.get(m) is not None:      # the end of the watch before it
                last[m] = None
        open_watches += [(m, ts, None) for m, ts in last.items() if ts is not None]
        n = 0
        for mint, ts, nxt in open_watches:
            if mint in self._boost_pending or mint in self._ends_unwritten:
                continue
            st = trades.get(mint)
            st = st if st is not None and abs(st.ts - ts) < 3600 else None   # this watch's trade, not a later one
            why = "the watch's end was lost" + (f" ({st.decision})" if st is not None and st.decision else "")
            n += self._end_watch(mint, st, now, since=ts - 1.0, until=nxt, why=why, lost=True)
        return n

    def _clear_due(self, mint: str, st) -> None:
        """The look passed: no look scheduled, here and in the shadow trade (a restart then schedules none either)."""
        self._boost_check_due.pop(mint, None)
        if st is not None and self.shadow is not None and st.features.get("look_due") is not None:
            self.shadow.add_features(st, {"look_due": None})

    def _set_due(self, mint: str, st, due: float) -> None:
        """The next look's time, also kept in the shadow trade, so a restart restores it exactly (seventh review)."""
        self._boost_check_due[mint] = due
        if st is not None and self.shadow is not None and st.features.get("look_due") != round(due, 1):
            self.shadow.add_features(st, {"look_due": round(due, 1)})

    def _ledger_end(self, mint: str, since: float, until: float | None = None) -> dict | None:
        """The watch's end already in the ledger, if any (a restart after a crash mustn't write a second one): from
        `since` (its trigger) up to `until` (the same mint's next watch, if any: that one's end isn't this one's). A
        read that fails raises LedgerUnread (ninth review: it read as "no end", and a second end followed)."""
        try:
            rows = self.store.query("SELECT data FROM events WHERE kind = 'opp' AND message = 'end' AND mint = ? "
                                    "AND ts >= ? AND ts < ? ORDER BY ts LIMIT 1",
                                    (mint, since, until if until is not None else 1e18))
        except Exception as exc:
            raise LedgerUnread(f"ledger read for {mint}: {exc}") from exc
        if not rows:
            return None
        try:
            return json.loads(rows[0]["data"]) or {}
        except (TypeError, ValueError):
            return {}

    def _restore_watches(self, now: float) -> None:
        """After a restart, every watch the last run left open (sixth outside review, finding 5; seventh and eighth
        reviews, finding 2). A watch the ledger already ended (a crash after its end, before its decision was saved)
        isn't restored: it takes the end's reason. One within its wait (the running loop's test: more than the wait
        since its trigger ends it) is watched again with the running loop's own state, kept in its shadow trade: the
        first scan at the buy level, the next look's time if one is scheduled (look_due: a passed look clears it, a
        look that found the coin out of range sets the next; slot waits included), and its wait for a slot. A look
        that fell due while the bot was down is made at the first scan in range, as the running loop makes an
        overdue one. Past its wait it gets its end. Then every watch in the ledger still without an end gets one
        (_reconcile_ends), so no watch is left open, whatever its trade says and however old it is. A watch whose
        wait ran out while the bot was down wasn't seen to never reach the level, and isn't called that."""
        cfg = self.cfg.strategies.boost
        wait = cfg.buy_wait_minutes * 60
        try:
            row = self.store.query("SELECT MIN(ts) AS t FROM events WHERE kind = 'opp'", ())
            first = row[0]["t"] if row and row[0]["t"] is not None else now
        except Exception as exc:
            log.debug("ledger start: %s", exc)
            first = now - 2 * 86400
        for st in self.shadow.trades:
            f = st.features
            if f.get("watch_ended") or st.ts < first - 60:
                continue                       # ended, or older than the ledger (it never had a watch there)
            slot = st.decision.startswith("slots full") and f.get("slot_wait_since") is not None
            if not (st.decision.startswith("waiting for") or slot) or st.mint in self._boost_pending:
                continue
            try:
                end = self._ledger_end(st.mint, st.ts - 1.0)
            except LedgerUnread as exc:        # can't tell: neither restored nor ended now; reconciled later
                log.debug("%s", exc)
                self._reconcile_due = True
                continue
            if end is not None:                # ended before the crash: its decision from the end, not watched again
                why = end.get("why")
                if why and why != "decided" and not slot:
                    self.shadow.set_decision(st, why)
                self._watch_ended(st, now)
                continue
            if now - st.ts > wait:
                if not slot:
                    self.shadow.set_decision(st, "wait ran out unobserved")
                self._end_watch(st.mint, st, now, why="the wait ran out while the bot was down",
                                slot_wait_since=f.get("slot_wait_since"))
                continue
            t = BoostTrigger(st.mint, st.symbol, st.ts, st.price_sol * PUMP_TOTAL_SUPPLY_TOKENS, st.frac,
                             float(f.get("below_peak_pct") or 0.0), st.created_at, 0.0)
            self._boost_pending[st.mint] = (t, st, st.ts)
            above = f.get("above_at")
            if above is not None:
                self._boost_above[st.mint] = above
            if cfg.buy_check_s > 0 and f.get("look_due") is not None:
                self._boost_check_due[st.mint] = f["look_due"]
            if slot:
                self._boost_slot_wait[st.mint] = f["slot_wait_since"]
            self._opp("restore", st.mint, now, since=round(st.ts, 1), above_at=above,
                      look_due=self._boost_check_due.get(st.mint), slot_wait_since=f.get("slot_wait_since"))
        self._reconcile_ends(now)

    async def _boost_pending_check(self, coins: list[dict], now: float) -> int:
        """Watched triggers that have reached the buy level since: buy them (if the switch allows)."""
        cfg = self.cfg.strategies.boost
        if not self._boost_pending_restored and self.shadow is not None and cfg.buy_frac is not None:
            self._boost_pending_restored = True  # after a restart, keep watching what was being watched
            self._restore_watches(now)
        if self._ends_unwritten or self._reconcile_due:
            self._retry_ends(now)
        if not self._boost_pending or cfg.buy_frac is None:
            return 0
        if now < self.entries_blocked_until:
            return 0   # fresh prices first after an outage or a sleep: the watched coins wait, they aren't dropped
        by_mint = {c.get("mint"): c for c in coins}
        by_mint.update(await self._boost_pending_onchain(by_mint, now))
        entries = 0
        for mint, (t, st, since) in list(self._boost_pending.items()):
            c = by_mint.get(mint)
            if now - since > cfg.buy_wait_minutes * 60:
                seen = self._boost_seen.get(mint)
                # seen at the level but no look in range isn't "never reached" (seventh review, finding 2)
                why = ("wait ran out unobserved" if seen is None or now - seen > OPP_GAP_S
                       else "no look in range before the wait ran out" if mint in self._boost_above
                       else f"never reached {cfg.buy_frac:.0%}")
                self._drop_pending(mint, st, why)
                continue
            if c is None:
                continue
            self._boost_seen[mint] = now
            if c.get("complete"):
                first = self._boost_above.pop(mint, None)
                if first is not None and st is not None and self.shadow is not None:
                    self.shadow.add_features(st, {"grad_after_buy_level_s": round(now - first, 1)})
                self._drop_pending(mint, st, f"graduated during the {cfg.buy_check_s or cfg.buy_confirm_s:.0f}s "
                                             f"wait at {cfg.buy_frac:.0%}" if first is not None
                                   else f"graduated before {cfg.buy_frac:.0%}")
                continue
            mcap = row_num(c.get("market_cap"))
            frac = mcap / PUMP_GRADUATION_MCAP_SOL
            self._boost_frac[mint] = frac
            if frac >= cfg.buy_frac:
                self._mark_above(mint, st, now)
            if cfg.buy_check_s > 0:
                first = self._boost_above.get(mint)
                if first is None:
                    continue
                due = self._boost_check_due.setdefault(mint, first + cfg.buy_check_s)
                if now < due:
                    continue
                if not cfg.buy_frac <= frac <= cfg.max_buy_frac:
                    while due <= now:   # not at the level at the look (a spike that fell back): again in a minute
                        due += 60.0
                    self._set_due(mint, st, due)
                    continue
                self._clear_due(mint, st)
            elif cfg.buy_confirm_s > 0:
                first = self._boost_above.get(mint)
                # wait until it has held the buy level for buy_confirm_s, then buy at the first scan in range
                if first is None or now - first < cfg.buy_confirm_s or not cfg.buy_frac <= frac <= cfg.max_buy_frac:
                    continue
            elif frac < cfg.buy_frac:
                continue
            first = self._boost_above.get(mint)
            if frac > cfg.max_buy_frac:
                self._drop_pending(mint, st, f"past {cfg.max_buy_frac:.0%} before the bot saw it")
                continue
            # its look found every slot taken: it stays watched and is bought once one frees, while it still
            # passes the look; the climb read and the buy point's recordings were done then
            again = mint in self._boost_slot_wait
            if not again:
                self._opp("look", mint, now, frac=round(frac, 4), mcap_sol=round(mcap, 2),
                          held_s=None if first is None else round(now - first, 1), watched_s=round(now - since, 1))
                if self.pool_prices is not None:
                    self._spawn(self._opp_prices(mint, now))
            if again and self.risk.slots_full("boost", self.portfolio, cfg.max_positions):
                continue
            if st is not None and self.shadow is not None and not again:
                # the market's pace at the bot's own decision (#157), bought or not; the replay's count comes later
                try:
                    feats = pace_features(self.store.market_pace(now), "pace_live")
                    feats["pace_live_at"] = round(now, 1)
                except Exception as exc:
                    log.debug("market pace read failed: %s", exc)
                    feats = {}
                if first is not None:
                    feats["held_buy_level_s"], feats["held_obs_at"] = round(now - first, 1), round(now, 1)
                self.shadow.add_features(st, feats)
            ok, why = self._boost_can_buy(now)
            if first is not None and st is not None and self.shadow is not None and cfg.record_trigger_context \
                    and not again:
                if cfg.min_climb_avg_buy_sol > 0:   # the rule's own check, whatever the account says (finding 1)
                    # how it climbed to 85% decides the buy (#203): wait for the request or two it takes, but
                    # never long; without an answer it buys
                    read = "failed"
                    try:
                        await asyncio.wait_for(self.shadow.climb_at_buy(st, first), CLIMB_READ_TIMEOUT_S)
                    except asyncio.TimeoutError:
                        log.info("BOOST %s: climb read timed out, buying without it", t.symbol)
                        read = "timeout"
                    if "climb_type" not in st.features:   # the small-buy check can't run: leave a trace of why
                        self.shadow.add_features(st, {"climb_read": read})
                    f = st.features
                    if f.get("climb_seen") and f.get("climb_avg_buy", 1e9) < cfg.min_climb_avg_buy_sol:
                        ok, why = False, (f"small-buy climb: average buy {f['climb_avg_buy']:.2f} SOL from 75% to "
                                          f"85%, under {cfg.min_climb_avg_buy_sol:g}")
                else:
                    self._spawn(self.shadow.climb_at_buy(st, first))   # recorded for the report (#198)
            if not self.sol_price:
                self.sol_price = await self.market.sol_price() or self.sol_price
            # the board carries no reserves (Oct 16): the standard curve's virtual SOL at this market cap stands in
            v_sol = (row_num(c.get("virtual_sol_reserves")) / 1e9
                     or (mcap / PUMP_TOTAL_SUPPLY_TOKENS * PUMP_CURVE_K) ** 0.5)
            live = BoostTrigger(mint, t.symbol, now, mcap, frac, t.below_peak_pct, t.created_at, v_sol)
            log.info("BOOST %s reached %.0f%%: %s", t.symbol, frac * 100, "buying" if ok else f"not buying, {why}")
            bought = await self._boost_buy(live, st, ok, why, now, again)
            if not bought and self._boost_refused == "slots full":
                if mint not in self._boost_slot_wait:
                    self._boost_slot_wait[mint] = now
                    if st is not None and self.shadow is not None:
                        self.shadow.add_features(st, {"slot_wait_since": round(now, 1)})
                continue
            waited = self._boost_slot_wait.get(mint)
            if bought and waited is not None and st is not None and self.shadow is not None:
                self.shadow.add_features(st, {"waited_for_slot_s": round(now - waited, 1)})
            self._boost_slot_wait.pop(mint, None)
            self._boost_pending.pop(mint, None)
            self._boost_above.pop(mint, None)
            self._boost_check_due.pop(mint, None)
            self._boost_seen.pop(mint, None)
            self._boost_frac.pop(mint, None)
            self._end_watch(mint, st, now, why="decided", bought=bool(bought), slot_wait_since=waited)
            entries += bought
        return entries

    async def _boost_buy(self, t, st, ok: bool, why: str, now: float, again: bool = False) -> int:
        """Buy a BOOST coin at the live curve price. Returns 1 if bought. `again`: a coin back after waiting for
        a slot, whose buy point was recorded the first time. The opportunity ledger gets the answer."""
        self._boost_rule_check, self._boost_times, self._boost_order_id = "", {}, ""
        bought, error = 0, None
        held_before = self.portfolio.has_position(t.mint)
        try:
            bought = await self._boost_order(t, st, ok, why, now, again)
        except Exception as exc:   # still answered in the ledger, then raised (eighth review)
            error = f"{type(exc).__name__}: {exc}"
            # a position the order opened before the exception is a buy (ninth review: it read as not bought)
            bought = int(not held_before and self.portfolio.has_position(t.mint))
            raise
        finally:
            f = st.features if st is not None and bought else {}
            # the decision's clocks (seventh review, finding 3): the scan that saw it, the rule's checks done, the
            # order sent (if one was), and the answer (outcome_at, also the event's time), never earlier than the one
            # before; rule: the rule's own checks, apart from the account's answer (sixth review, finding 1)
            times = {"scan_at": round(now, 1), **self._boost_times}
            done = round(max([self.clock.now()] + list(times.values())), 1)
            decision = (f"error: {error}" if error else st.decision if st is not None
                        else "bought" if bought else self._boost_refused or "no")
            # position_id, when an order was sent: its attempt records' (order_attempts) and, bought, its position's
            self._opp("decide", t.mint, done, bought=bool(bought), again=again, gate=ok, gate_why=why,
                      decision=decision, rule=self._boost_rule_check or None, **times, outcome_at=done,
                      decided_frac=f.get("buy_decided_frac"), fill_frac=f.get("buy_fill_frac"),
                      price_src=f.get("buy_price_src"),
                      **({"position_id": self._boost_order_id} if self._boost_order_id else {}))
            if st is not None and self.shadow is not None:   # every decision's clocks on the trade too
                self.shadow.add_features(st, {"decision_clocks": {**times, "outcome_at": done}})
            # the report-only recorders' item 1: the curve after each look decision, bought or not
            self._rec("on_look", t, now, {**times, "outcome_at": done}, bool(bought), decision,
                      self._boost_rule_check or None, again, f.get("buy_decided_frac"))
        return bought

    async def _boost_order(self, t, st, ok: bool, why: str, now: float, again: bool = False) -> int:
        cfg = self.cfg.strategies.boost
        feats = st.features if st is not None else t.features
        self._boost_refused = ""
        if self.insider_alarm is not None and not (cfg.skip_mayhem and feats.get("mayhem")) \
                and t.mint not in self.insider_alarm.watches and not again:
            self._spawn(self._arm_insider_alarm(t.mint, t.symbol, st, now))   # bought or not (watch mode)
        if st is not None and self.shadow is not None and cfg.record_trigger_context and not again:
            self._spawn(self.shadow.crowd_at_buy(st, now))   # the BOOST-farmer crowd at the buy point (#180)
            if self.shadow.rpc is not None:
                # who holds it, as wallet clusters (#320), timed from this decision on the bot's own clock
                self._spawn(self.shadow.entities_at_buy(st, decided_at=now, clock=self.clock.now))
        # the rule's own checks on the coin first, then the account's (sixth outside review, finding 1, Oct 21): an
        # account refusal (paused, switch off, no SOL price, ...) then means the coin passed the whole rule, read
        # fresh on-chain, so the certification may count it; before, those refusals came ahead of the fresh read
        skip = ("Mayhem coin (no BOOST)" if cfg.skip_mayhem and feats.get("mayhem")
                else "blacklisted" if t.mint in self.risk.state.blacklist else None)
        price_sol, v_sol, src = t.price_sol, t.v_sol, "pumpfun"
        unread = False   # the mint check didn't answer: live would refuse it, paper buys on (seventh review, 1)
        if skip is None and self.pool_prices is not None:
            # pump.fun's list is a few seconds old: buy at (and paper-fill at) the live curve price
            try:
                cp = (await self.pool_prices.curve_prices([t.mint])).get(t.mint)
            except Exception as exc:
                log.debug("curve price for %s failed: %s", t.symbol, exc)
                cp = None
            if cp is not None and cp.complete:
                self.store.event("skip", "BOOST: graduated before the buy", t.mint, ts=now)
                skip = "graduated before the buy"
            elif cp is not None and cp.creator_fee_bps > cfg.max_creator_fee_bps:
                self.store.event("skip", f"BOOST: creator fee {cp.creator_fee_bps / 100:.1f}% a side", t.mint, ts=now)
                if st is not None and self.shadow is not None:
                    self.shadow.add_features(st, {"creator_fee_bps": cp.creator_fee_bps})
                skip = "creator fee too high"
            elif cp is not None:
                price_sol, v_sol, src = cp.price_sol, cp.v_sol, "onchain-curve"
                # only a plain pump.fun mint: the API's list isn't the authority (security audit). Paper checks it too
                # (sixth review, finding 1: paper bought what live would refuse); a mint it can't read fails closed
                # for real money only, since that's the RPC's state, not the coin's
                problem = await self._mint_problem(t.mint)
                if problem and (self.cfg.mode == "live" or not problem.startswith(MINT_UNREAD)):
                    self.store.event("skip", f"BOOST: {problem}", t.mint, ts=now)
                    skip = "unsafe mint"
                elif problem:
                    unread = True
                    if st is not None and self.shadow is not None:
                        self.shadow.add_features(st, {"mint_check": "unread"})
        # "unchecked": the rule couldn't be checked in full, so the certification doesn't count it: the curve read
        # failed (paper went on with the list's price), the mint check didn't answer, or the small-buy rule is on and
        # its climb read never came (seventh review, finding 1)
        rule_check = "unchecked"
        if skip is None:
            mcap_sol = price_sol * PUMP_TOTAL_SUPPLY_TOKENS
            live_frac = mcap_sol / PUMP_GRADUATION_MCAP_SOL
            if self.cfg.mode == "live" and src != "onchain-curve":
                # real money doesn't buy on pump.fun's list price, seconds old (data audit, Oct 6)
                skip = "no on-chain price at the buy"
            elif cfg.buy_frac is not None and src == "onchain-curve" and live_frac < cfg.buy_frac:
                # the look saw 85%+ on the list, the chain says it fell back: the spike the look exists to avoid
                skip = f"back under {cfg.buy_frac:.0%} at the buy"
            elif cfg.buy_frac is not None and live_frac > cfg.max_buy_frac:
                skip = f"past {cfg.max_buy_frac:.0%} at the buy"
            elif (src == "onchain-curve" and not unread
                  and not (cfg.min_climb_avg_buy_sol > 0 and "climb_type" not in feats)):
                rule_check = "pass"
                if cfg.min_climb_avg_buy_sol > 0 and not feats.get("climb_seen"):
                    # the climb read came back but didn't reach the climb's start: the small-buy check couldn't
                    # judge, and the rule (live too) buys without it (eighth review): said, not hidden
                    if st is not None and self.shadow is not None:
                        self.shadow.add_features(st, {"climb_check": "incomplete"})
        # the decision's clocks (seventh review, finding 3): the scan that saw it (`now`), the rule's checks done
        # (validated_at: a decision-anchored scorer's anchor), the order sent, its answer. Never earlier than the one
        # before (eighth review: the clock is the wall clock, which can step back)
        validated = max(self.clock.now(), now)
        validated_mono = time.monotonic()   # the same moment for the order's attempt record (immune to clock steps)
        self._boost_times = {"scan_at": round(now, 1), "validated_at": round(validated, 1)}
        if skip is None:
            skip = (_decision(why) if not ok else "no SOL price" if not self.sol_price
                    else "already holding it" if self.portfolio.has_position(t.mint) else None)
            if st is not None and self.shadow is not None:
                f = {"rule_check": rule_check, "scan_at": round(now, 1), "validated_at": round(validated, 1),
                     "decided_at": round(validated, 1)}
                # every full pass kept, never overwritten: the collector reads these. A pass only once every
                # refusal is known (eighth review: a rule refusal the caller passed in, the small-buy climb, the
                # skipped hours, a slow market, was recorded as a pass); the account's refusals still count
                if rule_check == "pass" and (skip is None or decision_class(skip) == "account"):
                    f["rule_passes"] = list(st.features.get("rule_passes") or []) + [round(validated, 1)]
                self.shadow.add_features(st, f)
        self._boost_rule_check = rule_check if skip is None or decision_class(skip) == "account" else "refused"
        if self.sd300 is not None and st is not None and not again and (skip is None
                                                                        or decision_class(skip) == "account"):
            # the look's verdict is "bought" (the rule passed, whatever the account says): SD300 is told and
            # returns at once (its read and score are a task of their own), so the buy below never waits on it
            try:
                self.sd300.on_look(t.mint, validated, st.ts, symbol=t.symbol, look_at=now, rule_check=rule_check,
                                   decision=skip or "buying")
            except Exception:
                log.exception("paper test SD300: the look")
        if skip:
            # _boost_refused stays "": a gate reason _decision reads as "slots full" mustn't start a wait for a slot
            if st is not None and self.shadow is not None:
                self.shadow.set_decision(st, skip)
            return 0
        sol = self.sol_price
        snap = MarketSnapshot(mint=t.mint, ts=now, price_sol=price_sol, price_usd=price_sol * sol,
                              liquidity_usd=2 * v_sol * sol, market_cap_sol=mcap_sol,
                              market_cap_usd=mcap_sol * sol, sol_price_usd=sol, dex_id="pumpfun",
                              pair_created_at=t.created_at, sources=[src])
        sig = Signal(mint=t.mint, symbol=t.symbol, strategy="boost", score=100.0,
                     expected_move_pct=cfg.expected_move_pct,
                     reason=f"BOOST: {t.frac:.0%} of graduation, {why}", stage=Stage.CURVE, snapshot=snap, ts=now,
                     slippage_bps=cfg.buy_slippage_bps)
        skips = sum(self.stats.skipped.values())
        self._buy_sent_at.pop(t.mint, None)
        self._buy_ids.pop(t.mint, None)
        self._buy_decided[t.mint] = (validated, validated_mono)
        try:
            entered = await self.try_enter(sig)
        finally:
            # the order's own send time, stamped where the executor is called (eighth review: it was stamped before
            # the account's checks, which can refuse without sending anything); none when nothing was sent; kept
            # when something after the send raised (ninth review)
            sent = self._buy_sent_at.pop(t.mint, None)
            order_id = self._buy_ids.pop(t.mint, None)
            self._buy_decided.pop(t.mint, None)
            if sent is not None:
                self._boost_times["submitted_at"] = round(max(sent, validated), 1)
                self._boost_order_id = order_id or ""
        if entered is not None:
            self._price_src[t.mint] = src
            decision, bought = ("bought, switch off" if why.startswith("switch off") else "bought, real money paused"
                                if "paper buys anyway" in why else "bought"), 1
            pos = next((p for p in self.portfolio.open_positions() if p.mint == t.mint), None)

            if st is not None and self.shadow is not None and pos is not None and sol:
                # Ideas / task #67: how far past the buy level the buy actually filled
                self.shadow.add_features(st, {
                    "buy_price_src": src,   # "pumpfun" (the list, seconds old) when the on-chain read failed
                    "buy_decided_frac": round(mcap_sol / PUMP_GRADUATION_MCAP_SOL, 4),
                    "buy_fill_frac": round(pos.entry_price_usd / sol * PUMP_TOTAL_SUPPLY_TOKENS
                                           / PUMP_GRADUATION_MCAP_SOL, 4),
                    # from the coin's trigger to the rule's checks done, and that time itself (sixth review, finding
                    # 5; seventh review, finding 3: the scan's time came before the awaited reads)
                    "buy_delay_s": round(validated - (st.ts if st is not None else t.ts), 1),
                    "buy_decided_at": round(validated, 1),
                    "buy_submitted_at": self._boost_times.get("submitted_at")})
                if self.pool_prices is not None:
                    self._spawn(self._price_after_buy(st, t.mint))
        else:
            reason = self.stats.last_skip if sum(self.stats.skipped.values()) > skips else "order failed"
            log.info("BOOST %s not bought: %s", t.symbol, reason)
            self.store.event("skip", f"BOOST: {reason}", t.mint, ts=now)
            decision, bought = _decision(reason), 0
            self._boost_refused = decision
        if st is not None and self.shadow is not None:
            self.shadow.set_decision(st, decision)
        return bought

    async def _price_after_buy(self, st, mint: str, delay_s: float = 5.0) -> None:
        """Ideas #192: the live curve price a few seconds after a BOOST buy. A paper buy fills at the price read
        just before it, but a real transaction lands seconds later: on a spike the price has crashed by then,
        on a fast climb it has run. `memebot report` sets the two side by side."""
        await asyncio.sleep(delay_s)
        try:
            cp = (await self.pool_prices.curve_prices([mint])).get(mint)
        except Exception as exc:
            log.debug("price after buy for %s: %s", mint, exc)
            return
        if cp is not None and self.shadow is not None:
            frac = 1.0 if cp.complete else cp.price_sol * PUMP_TOTAL_SUPPLY_TOKENS / PUMP_GRADUATION_MCAP_SOL
            self.shadow.add_features(st, {"price_5s_after_buy_frac": round(frac, 4)})

    async def _maybe_weekly(self, now: float) -> bool:
        """The weekly research summary (Ideas #139), once 7 days have passed since the last one."""
        if self.shadow is None or not self.cfg.notify.weekly_research:
            return False
        last = self.store.kv_get("weekly_research_at")
        if last is not None and now - float(last) < 7 * 86400 - 3600:
            return False
        if last is None:  # first run: start the clock, the first summary comes a week later
            self.store.kv_set("weekly_research_at", now)
            return False
        try:
            store = self.shadow.store
            if store is not None and store.path != ":memory:":
                # seconds of reading: in a worker thread, through its own connection (this one is the loop's)
                text = await asyncio.to_thread(self.shadow.weekly_research_from, store.path, now)
            else:
                text = self.shadow.weekly_research(now)   # an in-memory journal has no second connection
        except Exception as exc:
            log.warning("weekly research summary failed: %s", exc)
            return False
        self.store.kv_set("weekly_research_at", now)
        await self.notifier.send("weekly", text)
        return True

    async def boost_watch_once(self) -> bool:
        """Ideas #194: read PumpSwap's global config (the BOOST switch, the pool fees, the buyback's share) and
        alert on any change; BOOST stops buying while pump.fun has the buyback switched off. Returns whether
        anything changed."""
        from .data.pumpswap_config import read_config

        if self.pool_prices is None:
            return False
        try:
            conf = await read_config(self.pool_prices.rpc)
        except Exception as exc:
            log.debug("PumpSwap config read failed: %s", exc)
            return False
        if conf is None:
            return False
        self.boost_switched_off = not conf["boost_enabled"]
        before = self.store.kv_get("pumpswap_config")
        if before == conf:
            return False
        self.store.kv_set("pumpswap_config", conf)
        if before is None:
            return False   # first read: nothing to compare with
        # a field the bot only started reading (boost_authority, Oct 26) isn't a change
        diff = ", ".join(f"{k} {before.get(k)} -> {v}" for k, v in conf.items() if k in before and before[k] != v)
        if not diff:
            return False
        msg = f"pump.fun changed PumpSwap's settings: {diff}."
        if self.boost_switched_off:
            msg += " The BOOST buyback is OFF: BOOST stops buying until it's back."
        await self.notifier.send("error", msg)
        return True

    async def program_watch_once(self) -> bool:
        """Alert when pump.fun redeploys one of the programs BOOST depends on (Ideas #310): its ProgramData slot moves.
        The settings check above can't see an upgrade that keeps the settings (pump_fees, Oct 12 2026). Nothing in
        the trading changes; it's the cue to watch the next trades and re-run `memebot live-check --swap` before
        real money. Returns whether a program changed."""
        from .data.pumpswap_config import read_program_slots

        if self.pool_prices is None:
            return False
        try:
            slots = await read_program_slots(self.pool_prices.rpc)
        except Exception as exc:
            log.debug("program slot read failed: %s", exc)
            return False
        if not slots:
            return False
        before = self.store.kv_get("pump_program_slots")
        if before == slots:
            return False
        self.store.kv_set("pump_program_slots", slots)
        if not before:
            return False   # first read: nothing to compare with
        changed = [f"{name} (slot {before.get(name)} -> {slot})" for name, slot in slots.items() if before.get(name) != slot]
        if not changed:
            return False
        msg = (f"pump.fun redeployed {', '.join(changed)}. The bot trades on; check the next few BOOST trades look "
               f"normal, and run `memebot live-check --swap` before trading real money.")
        self.store.event("platform", msg, ts=self.clock.now())
        await self.notifier.send("error", msg)
        return True

    async def buyback_watch_once(self) -> int:
        """The BOOST buyback's own numbers (SOL a coin, buys, their rhythm, who signs, the share boosted), read from the
        chain ten minutes after the bot's graduations and a sample of the others: a message when they change. Alerts
        only, nothing in the trading reads it (strategy/buyback_watch.py). Returns how many graduations it read."""
        if self.buyback_watch is None or self.offline_since is not None:
            return 0
        own = {t.mint for t in self.shadow.trades} if self.shadow is not None else set()
        return await self.buyback_watch.once(self.clock.now(), own, self.notifier)

    async def crowd_watch_once(self) -> int:
        """Crowding watch D: who else sells into the buyback before our sale, on a sample of the bot's boosted coins
        (tokens, counts and times only; strategy/crowd_watch.py). Nothing in the trading reads it."""
        if self.crowd_watch is None or self.offline_since is not None:
            return 0
        return await self.crowd_watch.once(self.clock.now())

    async def paper_tests_look_once(self) -> int:
        """Nov 15 (the owner's "A"; research/PAPER_TESTS_NOV15.md): the registered paper tests' own look, on the
        scanner's clock but in a loop of its own, so nothing here waits on BOOST's scan or holds it up. Paper books
        only (strategy/paper_tests.py): no order, no position, no wallet. A test's error never reaches another."""
        if not self.paper_tests or self.offline_since is not None:
            return 0
        n = 0
        for test in self.paper_tests:
            try:
                n += await test.look_once()
            except Exception:
                log.exception("paper test %s: look", getattr(test, "name", "?"))
        return n

    async def paper_tests_exits_once(self) -> int:
        """The paper tests' fast pass: their open paper trades' clocks and pool reads (never an order)."""
        if not self.paper_tests or self.offline_since is not None:
            return 0
        n = 0
        for test in self.paper_tests:
            try:
                n += await test.exits_once()
            except Exception:
                log.exception("paper test %s: exits", getattr(test, "name", "?"))
        return n

    async def sd300_once(self) -> int:
        """Paper test SD300's minute pass: the looks whose outcome became public, the record pruned (never an
        order). Returns the looks awaiting their outcome."""
        if self.sd300 is None:
            return 0
        return await self.sd300.once()

    async def pump_channel_once(self) -> int:
        """New posts in pump.fun's developer channel, where its program changes are announced days ahead (Nov 8;
        strategy/pump_channel_watch.py). A message only: nothing in the trading reads it."""
        if self.pump_channel is None or self.offline_since is not None:
            return 0
        return await self.pump_channel.once(self.clock.now(), self.notifier)

    async def tests_ready_once(self) -> int:
        """Nov 12 (the owner: "remind me"): a message the first time each registered test turns READY, with its
        one command (memebot/today.py's calendar, read on its own journal connection off the loop; never a
        result). Each test is announced once (TESTS_READY_KV)."""
        if self.store is None or self.shadow is None or not self.cfg.notify.test_reminders:
            return 0
        from .today import ready_tests, reminder_text

        db = self.cfg.storage.db_path
        if not db or db == ":memory:":
            return 0
        try:
            tests = await asyncio.to_thread(ready_tests, self.cfg, db, self.clock.now())
        except Exception as exc:   # a reminder must never cost the bot anything
            log.debug("test reminders: %s", exc)
            return 0
        told = set(self.store.kv_get(TESTS_READY_KV) or [])
        new = [s for s in tests if s.state == "READY" and s.name not in told]
        for s in new:
            await self.notifier.send("status", reminder_text(s))
            told.add(s.name)
        if new:
            self.store.kv_set(TESTS_READY_KV, sorted(told))
        return len(new)

    async def verdicts_once(self) -> int:
        """Nov 16 (the owner's yes; research/DECISION_PLAYBOOK_NOV15.md): the certification's and the below-the-plan
        warning's verdicts ALONE, worked out by `memebot verdicts` in a separate process (the report's own functions;
        its work never holds up trading) and kept in the journal (VERDICTS_KV) for /today; one message the day either
        turns (today.verdict_message). Never a score or a result."""
        if self.store is None or self.shadow is None or not self.cfg.notify.verdicts:
            return 0
        db = self.cfg.storage.db_path
        if not db or db == ":memory:":
            return 0
        import os
        import subprocess
        import sys

        from .today import VERDICTS_KV, verdict_message

        config = str(Path(self.config_path or "config.yaml").resolve())
        argv = [sys.executable, "-m", "memebot", "--config", config, "verdicts", "--db", str(Path(db).resolve())]

        def run() -> tuple[int, str]:
            r = subprocess.run(argv, cwd=Path(__file__).resolve().parents[1], capture_output=True, timeout=1800,
                               env={**os.environ, "PYTHONIOENCODING": "utf-8"})
            return r.returncode, r.stdout.decode("utf-8", "replace")
        try:
            code, out = await asyncio.to_thread(run)
            new = json.loads(out.strip().splitlines()[-1]) if code == 0 and out.strip() else None
        except Exception as exc:   # a verdict must never cost the bot anything
            log.debug("verdicts: %s", exc)
            return 0
        if not isinstance(new, dict) or "cert" not in new:
            log.debug("verdicts: no answer (exit %s)", code)
            return 0
        old = self.store.kv_get(VERDICTS_KV)
        self.store.kv_set(VERDICTS_KV, new)
        msg = verdict_message(old, new)
        if msg:
            await self.notifier.send("status", msg)
            self.store.event("verdict", msg, ts=self.clock.now())
        return 1

    async def boost_mode_once(self) -> int:
        """Held BOOST coins that graduated: read pump.fun's buyback status for them (Ideas #66). The exit
        rules sell at once when it says the buyback is finished or isn't coming."""
        if self.boost_api is None or not hasattr(self.boost_api, "coin") or self._sell_path_down():
            return 0
        now = self.clock.now()
        n = 0
        for p in self.portfolio.open_positions():
            if p.strategy != "boost" or p.migrated_at is None or p.boost_sold:
                continue
            try:
                c = await self.boost_api.coin(p.mint)
            except Exception as exc:
                log.debug("boost_mode of %s: %s", p.symbol, exc)
                continue
            if not (c or {}).get("complete"):
                continue   # a record from before graduation: every curve coin reads NONE (data audit, Oct 6)
            mode = (c or {}).get("boost_mode")
            n += 1
            if mode and mode != p.boost_mode:
                p.boost_mode = mode
                msg = f"{p.symbol}: pump.fun buyback {mode} {now - p.migrated_at:.0f}s after graduation"
                log.info(msg)
                self.store.event("boost_mode", msg, p.mint, ts=now)
                self.store.upsert_position(p)
                st = next((t for t in (self.shadow.trades if self.shadow is not None else ()) if t.mint == p.mint), None)
                if st is not None:
                    seen = dict(st.features.get("boost_mode_seen") or {})
                    seen[mode] = round(now - p.migrated_at, 1)
                    self.shadow.add_features(st, {"boost_mode_seen": seen})
        return n

    async def _arm_insider_alarm(self, mint: str, symbol: str, st, now: float) -> None:
        w = await self.insider_alarm.arm(mint, now)
        if st is not None and self.shadow is not None:
            self.shadow.add_features(st, {"insider_watch_pct": round(w.total / self.insider_alarm.supply_raw * 100, 2)
                                          if w is not None else 0.0})
        if w is not None:
            log.info("%s: watching its %d largest holders (%.0f%% of the supply) for selling", symbol,
                     len(w.accounts), w.total / self.insider_alarm.supply_raw * 100)

    def _insider_poll_s(self) -> float:
        """The insider alarm's poll: fast when it sells, slower when it only records (watch mode)."""
        bc = self.cfg.strategies.boost
        return bc.insider_alarm_poll_s if bc.insider_alarm else bc.insider_watch_poll_s

    async def insider_alarm_once(self) -> int:
        """Coins at the buy point still on the curve: record when their largest holders have sold
        `insider_alarm_share` of their bag, and sell held ones if the alarm is set to (Ideas #179).
        Returns how many were sold."""
        alarm = self.insider_alarm
        if alarm is None or self.offline_since is not None or not alarm.watches:
            return 0
        cfg = self.cfg.strategies.boost
        now = self.clock.now()
        if not cfg.insider_alarm and budget_tight() and now - getattr(self, "_insider_at", -1e18) < TIGHT_INSIDER_S:
            return 0   # over the month's RPC budget, the watch that only records reads once a minute (Oct 26, round 4)
        self._insider_at = now
        held = {p.mint: p for p in self.portfolio.open_positions() if p.strategy == "boost"}
        prices = {}
        if self.pool_prices is not None:
            try:
                prices = await self._curve_read(list(alarm.watches), None)   # record only: the feed's word will do
            except Exception as exc:
                log.debug("curve prices for the insider alarm: %s", exc)
        sold = 0
        for mint in list(alarm.watches):
            w, p, cp = alarm.watches[mint], held.get(mint), prices.get(mint)
            gone = p is not None and (p.migrated_at is not None or p.stage != Stage.CURVE)
            if (cp is not None and cp.complete) or gone or now - w.armed_at > 7200:
                alarm.drop(mint)   # graduated (the BOOST sale takes over) or given up on
                continue
            w = await alarm.check(mint)
            self._rec("on_insider_poll", mint, now, w, cp, p is not None)   # item 5: the whole series, not the alarm
            if w is None or w.sold_share < alarm.share:
                continue
            age = now - w.armed_at
            st = next((t for t in (self.shadow.trades if self.shadow is not None else ()) if t.mint == mint), None)
            px = round(cp.price_sol / GRAD_PRICE_SOL, 4) if cp is not None else None
            if w.first_at is None:
                w.first_at = age
                if st is not None:
                    self.shadow.add_features(st, {"alarm_at_s": round(age, 1), "alarm_px_frac": px})
            if w.late_at is None and age >= 120:
                w.late_at = age
                if st is not None:
                    self.shadow.add_features(st, {"alarm120_at_s": round(age, 1), "alarm120_px_frac": px})
            if not (cfg.insider_alarm and p is not None and age >= cfg.insider_alarm_min_age_s):
                if w.late_at is not None and not cfg.insider_alarm:
                    alarm.drop(mint)   # both moments recorded: nothing more to learn from this one
                continue
            msg = (f"{p.symbol}: its largest holders at the buy sold {w.sold_share:.0%} of their bag "
                   f"{age:.0f}s after it; selling")
            log.warning(msg)
            self.store.event("insider_alarm", msg, mint, ts=now)
            if st is not None:
                self.shadow.add_features(st, {"insider_alarm_after_s": round(age, 1),
                                              "insider_alarm_share": round(w.sold_share, 3)})
            alarm.drop(mint)
            reply = await self.sell_position(mint, f"insiders sold {w.sold_share:.0%} of their bag")
            sold += reply.startswith("Sold")
        return sold

    async def boost_shadow_once(self) -> int:
        if self.shadow is None or self.offline_since is not None:
            return 0
        now = self.clock.now()
        closed = await self.shadow.resolve_once(now)
        await self._boost_health(now)
        return closed

    async def boost_record_once(self) -> int:
        """Curve trades before each trigger and second-level replays (Ideas #136, #137). Its own loop: a
        busy coin takes up to 30 throttled requests, and the resolver behind the switch mustn't wait."""
        if self.shadow is None or self.offline_since is not None:
            return 0
        now = self.clock.now()
        n = await self.shadow.tapes_once(now)
        self.shadow.score_once(now)   # right after the tapes: a variant on the model's score waits for both
        try:
            msg = await self.shadow.retrain_async(now)   # Nov 29: read and fitted in a worker thread
        except Exception as exc:
            msg = None
            log.warning("graduation model refit failed: %s", exc)
            self.shadow._model_retry_at = now + 86400
        if msg:
            log.info(msg)
            self.store.event("boost_model", msg, ts=now)
        n += await self.shadow.paths_once(now) + await self.shadow.runners_once(now)
        # every graduate's next 24 h (Oct 22); Nov 23: the book's own coins first, from GeckoTerminal's leftover budget
        n += await followups_once(self.store, self.shadow.record_api, now, prefer={t.mint for t in self.shadow.trades})
        n += await self.shadow.late_exits_once(now)   # the 2 h curve sales on the curve's own trades (finding 5)
        n += await self.shadow.decision_paths_once(now)   # every coin the bot's rule passed, around its decision
        n += self.shadow.pace_once(now)   # the market's pace before the buys the bot didn't decide itself (#157)
        self.shadow.policy_once(now)   # the same trades under the bot's exits, from the journal (finding 1, Oct 15)
        n += await self.shadow.hybrid_seconds_once(now)   # the candle-scored ones again on 1-second prices (Oct 19)
        self._certify_once(now)
        return n

    def _certify_once(self, now: float, write: bool = True) -> None:
        """The certification test (#315): started, or renewed when the settings changed or it ran its 90 days, and
        each settled day written into its ledger once (outside review of the pre-registrations, Oct 16)."""
        from .strategy.boost import FILL_MODEL
        from .strategy.certify import KV_KEY, HistoryError, end_of, ensure_test, policy_fingerprint, settle

        try:
            fp = policy_fingerprint(self.cfg, FILL_MODEL)
            # the running test's due days are written before it can be renewed (seventh review, finding 4: a restart
            # past the wait archived a test without its last days); only under its own settings: a test whose
            # settings changed stops at its written days
            current = self.store.kv_get(KV_KEY)
            if current and current.get("policy") == fp:
                if not write or now < getattr(self, "_certify_after", 0.0):
                    if now >= end_of(current):
                        # eighth review: the start (write=False) and the start grace renewed an expired test
                        # before its last days were written; renewal waits for the first pass that settles
                        return
                else:
                    settle(self.store, self.shadow, now, current)
            test = ensure_test(self.store, fp, now)
            if write and now >= getattr(self, "_certify_after", 0.0):
                n = settle(self.store, self.shadow, now, test)
                if n:
                    log.info("certification: %d settled day(s) written to test %d's ledger", n, test["j"])
        except HistoryError as exc:
            # no test starts on a history it can't trust (sixth review, finding 4): said, not swallowed
            if now - getattr(self, "_history_warned_at", -1e18) >= 6 * 3600:
                self._history_warned_at = now
                log.warning("certification stopped: %s", exc)
                self.store.event("error", f"certification stopped: {exc}", ts=now)
        except Exception as exc:
            log.debug("certification: %s", exc)

    async def _grad_watch(self, now: float) -> None:
        """Ideas #232: one email when the last 50 shadow trades graduate under the ~80% the rule needs to break even
        (long before the switch's "broken" level), and one when they're back above it."""
        n = self.cfg.strategies.boost.shadow_grad_trades
        share, _ = self.shadow.recent_grad_share(now, n)
        if share is None:
            return
        if not self._grad_warned and share < BREAK_EVEN_GRAD:
            self._grad_warned = True
            msg = (f"Heads-up: only {share:.0%} of the last {n} BOOST shadow trades graduated; about "
                   f"{BREAK_EVEN_GRAD:.0%} is needed to break even (history: 84-90% for called coins, 74% for every new "
                   f"coin). Nothing is switched off yet; if it stays low for days, look at `memebot report`.")
        elif self._grad_warned and share >= BREAK_EVEN_GRAD + 0.03:
            self._grad_warned = False
            msg = f"The BOOST graduation share is back to {share:.0%} of the last {n} shadow trades."
        else:
            return
        log.warning(msg)
        self.store.event("boost_grad", msg, ts=now)
        await self.notifier.send("status", msg)

    async def _pool_boost_watch(self, now: float) -> None:
        """Ideas #241: pump.fun's BOOST is the virtual SOL in each graduated coin's pool (17.585 SOL). One email when
        3 of the last 5 held coins' pools carry 10%+ more or less (or none), one when it's back: the pop the rule
        trades on would change size before a week of shadow trades could show it."""
        vals = self.shadow.recent_pool_boosts(POOL_WATCH_N)
        if len(vals) < POOL_WATCH_N:
            return
        off = [v for v in vals if abs(v - POOL_BOOST_SOL) > POOL_WATCH_TOL * POOL_BOOST_SOL]
        if not self._pool_warned and len(off) >= 3:
            self._pool_warned = True
            msg = (f"Heads-up: pump.fun's BOOST looks different: {len(off)} of the last {POOL_WATCH_N} coins we held "
                   f"had {', '.join(f'{v:.2f}' for v in off)} SOL of virtual SOL in their pool, not the usual "
                   f"{POOL_BOOST_SOL:g}. The pop after graduation may change; nothing is switched off. Watch the BOOST "
                   f"health line in `memebot report`.")
        elif self._pool_warned and len(off) <= 1:
            self._pool_warned = False
            msg = f"pump.fun's BOOST is back to {POOL_BOOST_SOL:g} SOL in the pools of the coins we hold."
        else:
            return
        log.warning(msg)
        self.store.event("boost_pool", msg, ts=now)
        await self.notifier.send("status", msg)

    def _sol_move_1h(self, now: float) -> float | None:
        """SOL's move over the last hour in percent (Ideas #290), from the prices the bot fetched: the reading closest to
        an hour ago, 50-70 minutes back. None until there is one (the bot just started, or a gap)."""
        if self.sol_price:
            self._sol_seen.append((now, self.sol_price))
        self._sol_seen = [(ts, p) for ts, p in self._sol_seen if now - ts <= 2 * 3600]
        then = [(abs(now - ts - 3600), p) for ts, p in self._sol_seen if 3000 <= now - ts <= 4200 and p]
        if not then or not self.sol_price:
            return None
        return round((self.sol_price / min(then)[1] - 1) * 100, 2)

    async def _boost_health(self, now: float) -> None:
        """Say when the BOOST switch flips, when the scanner goes quiet, and when shadow trades stop
        resolving (Ideas #143-145)."""
        on, why = self.shadow.gate(now)
        if self._boost_gate_on is not None and on != self._boost_gate_on:
            msg = f"BOOST trading switched {'ON' if on else 'OFF'}: {why}."
            log.info(msg)
            self.store.event("boost_switch", msg, ts=now)
            await self.notifier.send("status", msg)
        self._boost_gate_on = on
        await self._grad_watch(now)
        await self._pool_boost_watch(now)
        if self._last_trigger_at is None:
            self._last_trigger_at = now  # counts from start-up
        if self._health_started is None:
            self._health_started = now
        if now - self._last_trigger_at > QUIET_SCANNER_S and now - self._quiet_warned_at > QUIET_SCANNER_S:
            self._quiet_warned_at = now
            msg = (f"No BOOST triggers for {(now - self._last_trigger_at) / 3600:.1f} h. Usually a coin reaches 60% of "
                   f"graduation every few minutes, so pump.fun is probably unreachable or rate-limiting us. "
                   f"Run `memebot net-check`.")
            log.warning(msg)
            self.store.event("error", msg, ts=now)
            await self.notifier.send("error", msg)
        overdue = [t for t in self.shadow.trades if not t.done and now - t.ts > STUCK_RESOLVER_S]
        last_ok = self.shadow.last_resolved_at or self._health_started
        # Nov 23: a lookup skipped on schedule (not due yet, queued for the chain, GeckoTerminal's budget) is no
        # failure: the alarm needs lookups that failed in the hour, and says what failed
        failures = getattr(self.shadow, "lookup_failures", None)
        _, skipped, why = failures(now - STUCK_RESOLVER_S) if callable(failures) else (0, 0, {})
        # an hour of nothing but scheduled skips is the schedule, not a fault; an hour with no lookup at all is a
        # resolver that has stopped
        if overdue and (why or not skipped) and now - last_ok > STUCK_RESOLVER_S \
                and now - self._stuck_warned_at > STUCK_RESOLVER_S:
            self._stuck_warned_at = now
            causes = ", ".join(f"{k} {n}" for k, n in sorted(why.items(), key=lambda kv: -kv[1])[:3])
            msg = (f"{len(overdue)} BOOST shadow trades are over an hour old and unresolved: no candle lookup has "
                   f"worked for {(now - last_ok) / 60:.0f} min; "
                   + (f"the last hour's failed: {causes} ({skipped} more skipped, not due)" if why else
                      "no lookup was even tried in the hour (the resolver isn't running)")
                   + ", so the switch is working from stale results.")
            log.warning(msg)
            self.store.event("error", msg, ts=now)
            await self.notifier.send("error", msg)

    def _sell_path_down(self) -> bool:
        """Offline for exits: nothing gets through, or the Solana RPC itself is blocked. One blocked or slow site
        the exits don't use (pump.fun's API, an indexer) pauses new trades, not the on-chain exits (engine audit,
        Oct 6: a slow pump.fun API kept a BOOST coin unsold past its 300 s sale)."""
        if self.offline_since is None:
            return False
        if self.net is None or self.net.consecutive_failures >= self.net.min_failures:
            return True
        try:
            import httpx

            rpc_host = httpx.URL(self.cfg.api.rpc_url).host
        except Exception:
            return True
        return rpc_host in self.net.blocked_hosts()

    def _note_tick(self, mint: str, now: float, snap: MarketSnapshot | None, price_usd: float, src: str) -> None:
        """Keep a held coin's price (once a second at most) for `memebot dashboard`'s charts. A measurement: the
        rows are written at the start of the next pass, never on a sale's path."""
        if now - self._tick_at.get(mint, -1e9) < 1.0:
            return
        self._tick_at[mint] = now
        price_sol = snap.price_sol if snap is not None and snap.price_sol else (
            price_usd / self.sol_price if self.sol_price else None)
        self._ticks.append((mint, now, price_sol, price_usd, src or None))

    def _flush_ticks(self) -> None:
        if not self._ticks:
            return
        rows, self._ticks = self._ticks, []
        try:
            self.store.ticks_put(rows)
        except Exception as exc:   # a measurement: never worth a pass
            log.debug("price ticks not saved: %s", exc)
        held = {p.mint for p in self.portfolio.open_positions()}
        for m in [m for m in self._tick_at if m not in held]:
            self._tick_at.pop(m, None)

    async def fast_exits_once(self) -> int:
        """Re-price held tokens straight from their pools on-chain and run the exit rules at once."""
        self._flush_ticks()
        if self.pool_prices is None or not self.cfg.exits.fast_price or self._sell_path_down() \
                or not self.sol_price:
            return 0
        now = self.clock.now()
        # graduated BOOST coins past their sale time with no pool to price from: sell on the last price (#E4). They
        # run with the other positions' exits, not before them: one slow sale mustn't hold up the rest (audit Oct 8)
        jobs = []
        for p in self.portfolio.open_positions():
            ex = self.cfg.exits_for(p.strategy)
            if (p.stage != Stage.CURVE and not p.pair_address and p.migrated_at is not None and not p.boost_sold
                    and ex.sell_into_boost_pct > 0 and now - p.migrated_at >= ex.boost_sell_after_s):
                jobs.append(self._manage_locked(p, None, now))
        held = [p for p in self.portfolio.open_positions() if p.stage != Stage.CURVE and p.pair_address]
        on_curve = [p for p in self.portfolio.open_positions() if p.stage == Stage.CURVE]
        if not held and not on_curve and not jobs:
            return 0
        now = self.clock.now()
        if on_curve:
            jobs += await self._curve_price_jobs(on_curve, now)
        if held and all(self._pool_read_waits(p, now) for p in held):
            held = []   # one request prices every pool coin: skipped only while all of them can wait
        try:
            prices = await self.pool_prices.prices([(p.mint, p.pair_address) for p in held]) if held else {}
        except Exception as exc:
            log.debug("on-chain pool prices failed: %s", exc)
            prices = {}
        # judged at the moment the prices came back, not when they were asked for: a read asked at g+59 s and
        # answered at g+65 s is a g+65 s price (outside review, Oct 20: the hybrid's g+60 deadline let it through)
        now = self.clock.now()
        for p in held:
            pp = prices.get(p.mint)
            if pp is None:
                continue
            if p.strategy == "boost" and self.shadow is not None:
                self._note_pool_boost(p.mint, pp.boost_sol)
            if p.strategy == "boost" and p.migrated_at is not None and p.pool_open_x is None and p.is_open:
                # #286: how high the pool opened, from the first pool price we read (the report splits results by
                # it); kept once, through restarts, so a later read never stands in for the opening
                p.pool_open_x, p.pool_open_s = round(pp.price_sol / GRAD_PRICE_SOL, 4), round(now - p.migrated_at, 1)
                self.store.upsert_position(p)
            if pp.supply_raw is not None:
                # the buyback agent burns what it buys from the pool: a smaller supply than the last read, with the
                # pool's tokens down by at least half of it, means it just bought (#263). A holder burning their own
                # tokens lowers the supply but not the pool (fourth review, Oct 20: any burn counted)
                last = self._mint_supply.get(p.mint)
                if last is not None and pp.supply_raw < last:
                    base = self._pool_base.get(p.mint)
                    burned = (last - pp.supply_raw) / 10 ** PUMP_TOKEN_DECIMALS
                    if base is None or base - pp.base_tokens >= burned / 2:
                        p.agent_buy_at = now
                self._mint_supply[p.mint] = pp.supply_raw
                self._pool_base[p.mint] = pp.base_tokens
            if pp.vault_sol is not None and p.strategy == "boost":
                p.boost_vault_sol = pp.vault_sol   # the vault-keyed sale reads it (#393; read_boost_vault on)
            snap = MarketSnapshot(mint=p.mint, ts=now, price_sol=pp.price_sol, price_usd=pp.price_sol * self.sol_price,
                                  liquidity_usd=2 * pp.quote_sol * self.sol_price, sol_price_usd=self.sol_price,
                                  pair_address=p.pair_address, dex_id="pumpswap",  # only PumpSwap-style pools verify
                                  sources=["onchain"])
            self._fast_price_at[p.mint] = now
            jobs.append(self._manage_locked(p, snap, now))
        await self._run_exit_jobs(jobs)
        return len(jobs)

    async def _run_exit_jobs(self, jobs: list, wait_s: float | None = None) -> None:
        """Run each position's exit as its own task and wait for them at most one fast-price interval. A sale still
        settling then carries on by itself (live: 2-4 s when it lands, ~30 s when it's dropped) while the next pass
        prices and judges the other coins: awaiting them all froze every other coin's g+30 hybrid decision behind
        one slow transaction (live audit, Oct 10). The per-position lock keeps a coin whose sale is in flight from
        getting a second decision."""
        if not jobs:
            return
        tasks = [asyncio.ensure_future(j) for j in jobs]
        for t in tasks:
            for held in (self._bg_tasks, self._exit_tasks):   # _exit_tasks: the ones run() lets finish at stop
                held.add(t)
                t.add_done_callback(held.discard)
        wait_s = self.cfg.exits.fast_price_interval_s if wait_s is None else wait_s
        await asyncio.wait(tasks, timeout=max(0.01, min(wait_s, EXIT_PASS_WAIT_S)))

    def _note_pool_boost(self, mint: str, virtual_sol: float) -> None:
        """The BOOST is virtual SOL in each graduated coin's PumpSwap pool (Ideas #209): record it once per held
        coin, so the report shows whether every coin we bought really got it."""
        st = next((t for t in reversed(self.shadow.trades) if t.mint == mint), None)
        if st is not None and "pool_virtual_sol" not in st.features:
            self.shadow.add_features(st, {"pool_virtual_sol": round(virtual_sol, 3)})

    async def _curve_price_jobs(self, positions: list[Position], now: float) -> list:
        """Bonding-curve positions: price from the curve account on-chain; a completed curve means
        the coin just graduated (the BOOST exit clock starts now). One request reads them all: it is skipped only
        while every one of them can wait (_curve_read_waits); otherwise those ride along for free."""
        if all(self._curve_read_waits(p, now) for p in positions):
            return []
        try:
            curves = await self._curve_read([p.mint for p in positions], CURVE_LOW_EVERY_S)
        except Exception as exc:
            log.debug("on-chain curve prices failed: %s", exc)
            return []
        now = max(now, self.clock.now())   # the prices are as of their answer (Oct 20)
        jobs = []
        for p in positions:
            cp = curves.get(p.mint)
            if cp is None:
                continue
            if p.strategy == "boost":   # the report-only recorders' curve watch (item 5): this read, nothing more
                self._rec("on_curve_read", p.mint, now, cp)
            if cp.complete:
                self._mark_graduated(p, now)
                continue  # the pool price takes over from the next update
            if p.strategy == "boost" and cp.price_sol < CURVE_LOW_FRAC * GRAD_PRICE_SOL:
                self._curve_low[p.mint] = now
            else:
                self._curve_low.pop(p.mint, None)
            snap = MarketSnapshot(mint=p.mint, ts=now, price_sol=cp.price_sol, price_usd=cp.price_sol * self.sol_price,
                                  liquidity_usd=2 * cp.v_sol * self.sol_price, sol_price_usd=self.sol_price,
                                  market_cap_sol=cp.price_sol * PUMP_TOTAL_SUPPLY_TOKENS, dex_id="pumpfun",
                                  sources=["onchain-curve"])
            snap.market_cap_usd = snap.market_cap_sol * self.sol_price
            self._fast_price_at[p.mint] = now
            jobs.append(self._manage_locked(p, snap, now))
        return jobs

    async def _curve_read(self, mints: list[str], chain_every_s: float | None) -> dict:
        """Curve prices for a read that can take the on-chain feed's word (data/feed_prices.py: the node pushed the
        curve's last write; a state older than chain_every_s is read on-chain anyway). A plain reader asks the chain."""
        fed = getattr(self.pool_prices, "curve_prices_fed", None)
        return await (fed(mints, chain_every_s) if fed is not None else self.pool_prices.curve_prices(mints))

    def _pool_quiet(self, pos: Position, now: float) -> bool:
        """A graduated BOOST coin past the hybrid's moment and more than POOL_QUIET_MARGIN_S before the buyback agent's
        window: none of its exits acts on a price there (curve_price_free; the hybrid judged once, the agent's buy and
        the fixed-time sale from the window on, pump.fun's buyback status by the clock), so it is priced from its pool
        every POOL_QUIET_EVERY_S and the pass that decides each exit is the same one as at 2 s."""
        if not self.cfg.strategies.boost.quiet_pool_reads or pos.strategy != "boost" or pos.migrated_at is None \
                or pos.boost_sold or pos.hybrid_sell or pos.boost_mode in ("COMPLETED", "NONE"):
            return False
        ex = self.cfg.exits_for(pos.strategy)
        if ex.sell_into_boost_pct <= 0 or not curve_price_free(pos, ex):
            return False
        since = now - pos.migrated_at
        start = ex.boost_hybrid_at_s + HYBRID_LATE_S if ex.boost_hybrid_at_s > 0 else 0.0
        opens = (min(ex.boost_agent_from_s, ex.boost_vault_from_s) if ex.boost_vault_sale_sol > 0
                 else ex.boost_agent_from_s)   # the vault-keyed sale's window opens earlier (#393)
        end = (opens if ex.boost_sell_on_agent_buy else ex.boost_sell_after_s) - POOL_QUIET_MARGIN_S
        return start < since < end

    def _pool_read_waits(self, pos: Position, now: float) -> bool:
        """Whether a quiet-phase coin (_pool_quiet) was priced less than POOL_QUIET_EVERY_S ago and can wait."""
        return self._pool_quiet(pos, now) and now - self._fast_price_at.get(pos.mint, -1e18) < POOL_QUIET_EVERY_S

    def _curve_read_waits(self, pos: Position, now: float) -> bool:
        """A BOOST coin held on the curve and last read under CURVE_LOW_FRAC of its graduation price is read every
        CURVE_LOW_EVERY_S, not at every fast pass (RPC budget, Oct 26: the buys that never graduate sit near 15% until
        the 2 h time stop). Only while none of its exits reads a curve price (curve_price_free), and not from one pass
        before its time stop or max hold, which still fire at the pass they always did. A graduation is still caught
        at once by PumpPortal's migration event (_confirm_graduation reads the curve itself), or with the stream down
        by the next read: from 50% of the graduation price it takes ~34 SOL of net buys."""
        at = self._curve_low.get(pos.mint)
        if at is None or now - at >= CURVE_LOW_EVERY_S:
            return False
        ex = self.cfg.exits_for(pos.strategy)
        due = pos.opened_at + min(ex.time_stop_minutes * 60, ex.max_hold_hours * 3600)
        return curve_price_free(pos, ex) and now + self.cfg.exits.fast_price_interval_s < due

    async def _manage_position(self, pos: Position, snap: MarketSnapshot | None, now: float) -> None:
        tape_snap = self._tape_snapshot(pos.mint, now) if pos.stage == Stage.CURVE else None
        if tape_snap is not None and (snap is None or tape_snap.ts >= snap.ts):
            snap = tape_snap if snap is None else tape_snap.merge(snap)
        price = snap.price_usd if snap else None
        ex = self.cfg.exits_for(pos.strategy)
        # paper needs a price seen in this run: after a restart the last one was saved before the bot stopped (hours
        # old after a shutdown) and a paper sale on it is a made-up result (the no-price emergency below still sells)
        last_ok = not self.executor.simulated or pos.mint in self._price_src
        if not price and pos.migrated_at is not None and not pos.boost_sold and ex.sell_into_boost_pct > 0 \
                and now - pos.migrated_at >= ex.boost_sell_after_s and last_ok:
            # past the BOOST sale with no fresh price: sell on the last one rather than ride into the dump
            # (engine audit, Oct 6)
            await self._sell(pos, 1.0, f"BOOST sale without a fresh price ({now - pos.migrated_at:.0f}s after "
                                       f"graduation)", True, now, pos.last_price_usd or pos.entry_price_usd)
            return
        if not price:
            stale_min = (now - (pos.last_update or pos.opened_at)) / 60
            if stale_min > 10:
                # No price for 10+ minutes usually means the token died. Try to get out.
                await self._sell(pos, 1.0, f"emergency: no price data for {stale_min:.0f}m", True, now,
                                 pos.last_price_usd or pos.entry_price_usd)
            return
        if snap is not None:
            if pos.stage == Stage.CURVE and (snap.dex_id or "").lower() in AMM_DEXES:
                if self.pool_prices is None:
                    self._mark_graduated(pos, snap.pair_created_at or now)
                else:   # an indexer's AMM pair isn't proof: anyone can open a pool for a curve coin (security audit)
                    self._spawn(self._confirm_graduation(pos, now))
                    return
            # a lagging bonding-curve quote for a graduated coin: its address isn't the pool
            curve_quote = pos.stage != Stage.CURVE and (snap.dex_id or "").lower() == "pumpfun"
            if not curve_quote and pos.strategy != "boost":   # BOOST coins: the derived canonical pool only
                pos.pair_address = pos.pair_address or snap.pair_address
        # A one-update "crash" is only real if both prices came from the same feed: an indexer
        # running behind the chain would fake one when the bot switches between them. Nor is it one
        # when the last price is minutes or hours old (a restart): the stop-loss handles that.
        src = snap.sources[0] if snap is not None and snap.sources else ""
        fresh = pos.last_update is not None and now - pos.last_update <= CRASH_PREV_MAX_AGE_S
        prev = pos.last_price_usd if fresh and self._price_src.get(pos.mint, src) == src else None
        self._price_src[pos.mint] = src
        pos.high_price_usd = max(pos.high_price_usd, price)
        pos.price_samples.append((now, price))
        self._note_tick(pos.mint, now, snap, price, src)
        tape = self.tapes.get(pos.mint)
        creator_sold = False
        if tape is not None and pos.creator:
            creator_sold = any((not t.is_buy) and t.trader == pos.creator and t.ts >= pos.opened_at for t in tape.trades)
        exits = self.cfg.exits_for(pos.strategy)
        for _ in range(3):  # a big candle can cross several take-profit levels
            if not pos.is_open:
                break
            walls = crowd_walls_usd(self.sol_price) if exits.front_run_walls else None
            decision = decide_exit(pos, price, exits, now, snap, prev, creator_sold, walls=walls)
            if decision is None:
                break
            if decision.boost and now < self._boost_retry_at.get(pos.mint, 0.0):
                break  # a BOOST sell just failed: try again 10 s after the last attempt
            # saved before the sale goes out: a crash or restart mid-sale kept no hybrid verdict, and the coin was
            # judged again later at another price (concurrency audit, Oct 11). Best effort: a journal refusing
            # writes (a full disk) blocked every sale here, pass after pass, while the settlement write after the
            # sale is the one that matters and is retried until it holds (the Oct 26 chaos test)
            self._journal(lambda: self.store.upsert_position(pos))
            sold = await self._sell(pos, decision.sell_fraction, decision.reason, decision.urgent, now, price,
                                    snap, decision.tp_level)
            if decision.boost:
                if sold:
                    pos.boost_sold = True
                else:  # retry every 10 s until the window closes (then exit_after_graduation_s sells)
                    self._boost_retry_at[pos.mint] = now + BOOST_RETRY_S
            if not sold:
                break
            prev = price
        pos.last_price_usd = price
        pos.last_update = now
        if pos.is_open:
            self.store.upsert_position(pos)

    async def _sell(self, pos: Position, fraction: float, reason: str, urgent: bool, now: float,
                    price: float, snap: MarketSnapshot | None = None, tp_level: int | None = None) -> bool:
        tokens = pos.remaining_tokens * min(1.0, max(0.0, fraction))
        if tokens <= 0:
            return False
        exe = self.cfg.execution
        slippage = exe.emergency_slippage_bps if urgent else (
            exe.curve_slippage_bps if pos.stage == Stage.CURVE else exe.default_slippage_bps)
        boost_sale = self.cfg.strategies.boost.sell_slippage_bps
        if pos.strategy == "boost" and pos.migrated_at is not None and not urgent and boost_sale:
            slippage = boost_sale   # selling into the dump at 300 s: a tight limit fails and sells later (#268)
        slip_fails = self._slip_fails.get(pos.mint, 0)
        if slip_fails:
            # Each attempt that failed on slippage widens it; a stuck exit costs more than a bad fill. But loose
            # slippage is what sandwich bots feed on, so normal exits widen slowly, and only for failures wider
            # slippage can fix (not RPC hiccups or timeouts: live audit, Oct 6). Never past max_slippage_bps (it
            # was 9,900 after 6 tries, a 99% loss signed for: live-path audit Oct 15, finding 4).
            if urgent:
                cap = exe.max_slippage_bps
            elif slip_fails >= 3:
                cap = exe.emergency_slippage_bps
            else:
                cap = exe.max_normal_slippage_bps
            slippage = int(min(cap, max(slippage, slippage * 1.6**slip_fails)))
        slippage = min(slippage, exe.max_slippage_bps)   # absolute, whatever the other limits say (fix review)
        req = OrderRequest(
            mint=pos.mint, side=Side.SELL, stage=pos.stage, token_amount=tokens, slippage_bps=slippage,
            reason=reason, urgent=urgent, reference_price_usd=price,
            liquidity_usd=(snap.liquidity_usd if snap and snap.liquidity_usd else pos.entry_liquidity_usd),
            market_cap_usd=snap.market_cap_usd if snap else None,
            sol_price_usd=(snap.sol_price_usd if snap and snap.sol_price_usd else self.sol_price),
            token_age_hours=snap.age_hours(now) if snap else None, decimals=pos.decimals,
            # a graduated pump.fun coin trades on PumpSwap even when the price came from the chain
            dex_id=(snap.dex_id if snap and snap.dex_id else ("pumpswap" if pos.migrated_at is not None else None)),
            # its attempt record: the exit's decision is this pass's time (no monotonic read was taken then)
            decided_at=now, position_id=pos.id, strategy=pos.strategy,
        )
        # journaled before it goes out: a stop while it settles leaves a row the restart looks up (finding 2)
        req.on_send = lambda signature: self.store.trade_in_flight(now, pos.id, pos.mint, pos.symbol, pos.strategy,
                                                                   "sell", signature, None, tokens, reason)
        t0 = time.monotonic()
        try:
            with self._order_out():
                fill = await self.executor.sell(req)
        except Exception as exc:
            log.exception("sell failed for %s", pos.symbol)
            self.store.event("error", f"sell exception: {exc}", pos.mint, ts=now)
            pos.failed_sells += 1   # counts towards "unsellable", never towards wider slippage
            if pos.first_failed_sell_at is None:
                pos.first_failed_sell_at = now
            return False
        latency_ms = (time.monotonic() - t0) * 1000
        if fill.error == "no token balance":
            # Nothing was sent. One zero read isn't proof the tokens are gone (a lagging or failing node reads zero
            # too): the position closes only when they still read none ZERO_CONFIRM_S later, on a fresh read
            # (live-path audit Oct 15, finding 3; reconciliation already asked for two sweeps)
            return await self._tokens_gone(pos, now)
        self._zero_since.pop(pos.mint, None)
        if not fill.success:
            self.portfolio.cash_sol -= fill.fees_sol
            # a failed sale's fees are this position's cost too: they left the wallet but not its profit (finding 9),
            # saved with the failed trade's row in one write so a stop can't keep one without the other (fix review)
            pos.realized_sol -= fill.fees_sol
            pos.fees_sol += fill.fees_sol
            self.stats.failed_orders += 1
            pos.failed_sells += 1
            if _slippage_failure(fill.error):
                self._slip_fails[pos.mint] = self._slip_fails.get(pos.mint, 0) + 1
            if pos.first_failed_sell_at is None:
                pos.first_failed_sell_at = now
            self._settle_write(lambda: self.store.trade(now, pos.id, pos.symbol, pos.strategy, fill, reason,
                                                        latency_ms=latency_ms, kv=self._paper_cash_kv(),
                                                        sol_usd=req.sol_price_usd or self.sol_price, position=pos))
            self.store.event("order_failed", fill.error or "", pos.mint, ts=now)
            if (fill.error or "").startswith(UNSAFE_ROUTE):
                await self._unsafe_route(pos.symbol, fill, now)
            if (fill.error or "").startswith(UNKNOWN_OUTCOME):
                await self.notifier.send("error", f"A sale of {pos.symbol} was sent but its outcome is unknown "
                                                  f"({fill.error}); the bot tries again and closes the position if "
                                                  f"the tokens are gone.")
            if self._unsellable(pos, now):
                reason = (f"unsellable: {pos.failed_sells} sell attempts failed over "
                          f"{(now - (pos.first_failed_sell_at or now)) / 60:.0f} min ({fill.error})")
                self.portfolio.write_off(pos, now, reason)
                self.store.upsert_position(pos)
                await self._on_closed(pos, reason, now, emergency=True)
                await self.notifier.send(
                    "halt", f"{pos.symbol}: written off as {reason}. The tokens are still in the wallet; "
                            "the slot is free again.")
            return False
        pos.failed_sells = 0
        pos.first_failed_sell_at = None
        self._slip_fails.pop(pos.mint, None)
        if tp_level is not None and tp_level not in pos.tp_levels_hit:
            pos.tp_levels_hit.append(tp_level)
        closed = self.portfolio.apply_sell(pos, fill, now, reason)
        # the sale and the position it closed are one write, before anything else is awaited (finding 2: a stop
        # between two writes restored an open position whose tokens were sold, and wrote it off as a total loss)
        self._settle_write(lambda: self.store.trade(now, pos.id, pos.symbol, pos.strategy, fill, reason,
                                                    latency_ms=latency_ms, kv=self._paper_cash_kv(),
                                                    sol_usd=req.sol_price_usd or self.sol_price, position=pos))
        self._rec("on_fill", "sell", req, fill, self.clock.now(), latency_ms)
        await self._cash_from_wallet()
        if pos.strategy == "boost" and self.shadow is not None:
            # the feed the sale was priced on: a degraded RPC shows up in the data as indexer or stale prices
            st = next((t for t in reversed(self.shadow.trades) if t.mint == pos.mint), None)
            if st is not None:
                src = snap.sources[0] if snap is not None and snap.sources else ""
                self.shadow.add_features(st, {"sale_price_src": src or "last known price"})
        tag = "PAPER " if fill.simulated else ""
        if closed:
            pnl = pos.realized_sol - pos.entry_sol
            emergency = reason.startswith("emergency")
            await self._on_closed(pos, reason, now, emergency)
            if emergency and "creator" in reason:
                self.creators.mark_dumper(pos.creator)
                if self.reputation is not None:
                    self.reputation.record_dump(pos.creator)
            await self._maybe_sweep(now)
            self.reclaim_accounts([pos.mint])
            await self.notifier.send(
                "sell",
                f"{tag}CLOSED {pos.symbol} [{pos.strategy}] PnL {pnl:+.4f} SOL "
                f"({pnl / pos.entry_sol * 100:+.1f}%) | {reason}",
            )
        else:
            await self.notifier.send("sell", f"{tag}SOLD {fraction:.0%} of {pos.symbol} | {reason}")
        return True

    def _unsellable(self, pos: Position, now: float) -> bool:
        r = self.cfg.risk
        return (self.offline_since is None and pos.first_failed_sell_at is not None
                and pos.failed_sells >= r.unsellable_min_attempts
                and now - pos.first_failed_sell_at >= r.unsellable_after_minutes * 60)

    async def _on_closed(self, pos: Position, reason: str, now: float, emergency: bool) -> None:
        """Bookkeeping for every way a position can end (sold, written off, tokens gone)."""
        self.stats.exits += 1
        pnl = pos.realized_sol - pos.entry_sol
        scfg = getattr(self.cfg.strategies, pos.strategy, None)
        for msg in self.risk.on_position_closed(pos.mint, pnl, now, emergency=emergency,
                                                count_streak=getattr(scfg, "loss_streak_cooldown", True)):
            await self.notifier.send("halt", msg)
            self.store.event("halt", msg, ts=now)
        if (msg := self._stage_check(now)) is not None:   # a round trip just ended: the drag rule's evidence
            await self.notifier.send("halt", msg)
        self.regime.record_trade_outcome(pnl > 0)
        await self._review_strategy(pos.strategy, pnl, now)
        if pos.strategy == "copytrade":
            leader = self.leaders.positions.pop(pos.mint, None)
            if leader is not None and pos.entry_sol:
                dropped = self.leaders.record_copy(leader, pnl / pos.entry_sol * 100, self.cfg.strategies.copytrade)
                if dropped:
                    msg = f"Stopped copying {leader[:6]}...: {dropped}."
                    self.store.event("copy_leader_dropped", msg, ts=now)
                    await self.notifier.send("status", msg)
        # not on a cash figure the wallet hasn't confirmed since a skipped sync (fix review, round 3)
        for msg in ([] if self._cash_dirty and not self.executor.simulated
                    else self.risk.update_equity(self.portfolio.risk_equity_sol(self.sol_price), now)):
            self.store.event("halt", msg, ts=now)
            await self.notifier.send("halt", msg)
        if not self.cfg.money_manager.enabled:   # the money manager keeps profits in the bankroll instead
            self.vault.on_close(pnl)
        self.tapes.pop(pos.mint, None)
        self._fast_price_at.pop(pos.mint, None)
        self._curve_low.pop(pos.mint, None)
        self._price_src.pop(pos.mint, None)
        self._mint_supply.pop(pos.mint, None)
        self._pool_base.pop(pos.mint, None)
        if self.pool_prices is not None:
            self.pool_prices.forget(pos.mint)

    def reclaim_accounts(self, mints: list[str] | None) -> None:
        """Close empty token accounts in the background to get their ~0.002 SOL deposits back."""
        closer = getattr(self.executor, "close_token_accounts", None)
        if closer is None or self.executor.simulated or not self.cfg.execution.close_empty_accounts:
            return
        protect = [p.mint for p in self.portfolio.open_positions()]

        async def run() -> None:
            try:
                await closer(mints, protect=protect)
            except Exception as exc:
                log.warning("token account cleanup failed: %s", exc)

        self._spawn(run())

    async def _cash_from_wallet(self) -> None:
        """Live: after a sale is booked, cash is the wallet's balance, not the old cash plus the proceeds: the
        minute's wallet read may already hold them (a sale settling, or one of unknown outcome that landed), and
        adding them again inflated cash and the peak the kill switch measures from (concurrency audit, Oct 11)."""
        if self.executor.simulated or self.wallet_balance is None:
            return
        epoch = self._trade_epoch
        try:
            balance = await self.wallet_balance()
        except Exception as exc:
            log.debug("wallet balance after a sale failed: %s", exc)
            self._cash_dirty = True
            return
        # another order out (or one that started or ended) during the read: its SOL may or may not be in it, and
        # the books already hold it or will. The next quiet minute reads the wallet again (finding 7); until then
        # the cash may count a recovered sale twice, so the risk checks wait for that read (fix review, Oct 15)
        if epoch == self._trade_epoch and self._orders_out == 0:
            self.portfolio.cash_sol = balance
            self._cash_dirty = False
        else:
            self._cash_dirty = True

    async def _maybe_sweep(self, now: float) -> None:
        # one at a time: two closes a moment apart both computed the same amount and banked it twice (audit Oct 11)
        async with self._sweep_lock:
            await self._sweep(now)

    async def _sweep(self, now: float) -> None:
        if not self.cfg.profit_sweep.enabled:
            return
        if self._cash_dirty and not self.executor.simulated:
            return   # banked only from a cash figure the wallet has confirmed (fix review, round 3)
        start = self.start_equity if self.start_equity is not None else self.cfg.risk.starting_balance_sol
        target = compound_target_sol(self.cfg, start)
        # the money manager banks only what the bankroll holds above its target: an open coin's unsold gain isn't
        # cash, so it counts at cost (review, Oct 10)
        equity = (self.portfolio.risk_equity_sol(self.sol_price) if target is not None
                  else self.portfolio.equity_sol(self.sol_price))
        amount = self.vault.sweep_amount(equity, start, self.portfolio.cash_sol, self.cfg.risk.reserve_sol, target)
        if amount <= 0:
            return
        swap = getattr(self.executor, "swap_to_stable", None)
        if swap is None:
            return
        try:
            with self._order_out():
                fill = await swap(amount, self.sol_price, self.cfg.profit_sweep.stable_mint)
        except Exception as exc:
            log.warning("profit sweep failed: %s", exc)
            return
        if not fill.success:
            self.portfolio.cash_sol -= fill.fees_sol
            self.store.event("sweep_failed", fill.error or "", ts=now)
            return
        self.portfolio.cash_sol -= fill.sol_amount
        self.risk.on_withdrawal(fill.sol_amount)
        self.vault.record_sweep(amount, fill.token_amount, now, fill.signature, fill.simulated)
        self.store.event("sweep", f"{amount:.4f} SOL -> ${fill.token_amount:,.2f}", ts=now)
        tag = "PAPER " if fill.simulated else ""
        await self.notifier.send("sell", f"{tag}Banked {amount:.3f} SOL of profit as ${fill.token_amount:,.2f} USDC. "
                                         + self.vault.line())

    async def _cold_sweep(self, now: float) -> None:
        """Oct 26, round 4 (research/COLD_SWEEP_OCT26.md): the bankroll above cold_sweep.keep_sol, and the vault's
        USDC, to the owner's pinned cold wallet (live), or what it would move (paper). Spawned by the minute's equity
        pass when nothing else is in flight; never while paused by hand (/pause stops it) or, live, killed."""
        async with self._sweep_lock:
            if self.manual_pause or (not self.executor.simulated and (self._cash_dirty or self.risk.state.kill_switch)):
                return
            with self._order_out():
                done = await self.cold.step(self.executor, self.notifier,
                                            self.portfolio.risk_equity_sol(self.sol_price), self.cfg.risk.reserve_sol,
                                            now, vault_usd=self.vault.state.stable_usd)
            self.portfolio.cash_sol -= done.out_sol + done.fees_sol
            if done.out_sol + done.recovered_sol > 0:
                self.risk.on_withdrawal(done.out_sol + done.recovered_sol)   # moved out on purpose: not a loss

    # ------------------------------------------------- live safety checks
    async def _unsafe_route(self, symbol: str, fill: Fill, now: float) -> None:
        """A swap refused before signing because it could move our funds elsewhere (route_build.check_route):
        a broken or tampered swap API. Recorded every time, told once per coin."""
        self.store.event("unsafe_route", fill.error or "", fill.mint, ts=now)
        if fill.mint in self._unsafe_alerted:
            return
        self._unsafe_alerted.add(fill.mint)
        msg = (f"Refused to sign a {fill.side.value} of {symbol}: the swap Jupiter built failed the safety check "
               f"({fill.error}). Nothing was sent. If this repeats, the swap API or the connection to it may be "
               f"tampered with: stop the bot and look before trading again.")
        log.error(msg)
        await self.notifier.send("error", msg)

    async def reconcile_once(self) -> int:
        """Live only: the wallet's tokens against the open positions. An order whose outcome was unknown can leave
        tokens in the wallet without a position, or a position whose tokens were sold. Runs every
        execution.reconcile_interval_s; returns how many coins needed action."""
        holdings = getattr(self.executor, "token_holdings", None)
        if self.executor.simulated or holdings is None or self.offline_since is not None:
            return 0
        now = self.clock.now()
        adopted = await self._adopt_buys() + await self.corrections_once()
        try:
            held = await holdings()
        except Exception as exc:   # a failed read must never look like an empty wallet
            log.warning("reconciliation: couldn't read the wallet's tokens (%s)", exc)
            return adopted
        return adopted + await self._reconcile_missing(held, now) + await self._reconcile_orphans(held, now)

    async def _adopt_buys(self) -> int:
        """Live: buys sent but never settled (the bot stopped while one was out, or its outcome came back unknown)
        whose tokens are in the wallet become positions again, managed like any other: measured from the
        transaction's record, else (after ADOPT_WAIT_S without one) the tokens in the wallet for the order's SOL, an
        estimate the corrections correct from the record later. Before Oct 15 they were orphans: alerted, never sold
        by default, a BOOST coin left to ride to zero (live-path audit, finding 2). One adopter at a time; the
        pending list is re-read before it is written, so a buy journaled meanwhile isn't lost, and a coin is checked
        again for a position after every wait (fix review, Oct 15). Returns how many were adopted."""
        if self.executor.simulated or self._adopt_lock.locked():
            return 0
        async with self._adopt_lock:
            return await self._adopt_buys_locked()

    async def _adopt_buys_locked(self) -> int:
        info = self.store.kv_get(BUYS_IN_FLIGHT_KEY) or {}
        if not info:
            return 0
        now = self.clock.now()
        read = getattr(self.executor, "token_balance", None)
        adopted, done = 0, set()
        for signature, d in list(info.items()):
            mint = d.get("mint")
            if not mint:
                done.add(signature)
                continue
            if mint in self.portfolio.positions:
                held = self.portfolio.positions[mint]
                if self._buy_settled(signature):
                    done.add(signature)        # its settlement (trade, position, records) is on disk
                elif held.entry_sig == signature and not self._unsaved:
                    # its position was saved some other way but its settlement never was (round 4): write it now
                    fill = Fill(True, Side.BUY, mint, sol_amount=held.entry_sol, token_amount=held.tokens,
                                fees_sol=held.fees_sol, signature=signature, estimated=held.entry_estimated)
                    self._settle_write(lambda held=held, fill=fill, now=now: self.store.trade(   # bound now: a
                        held.opened_at, held.id, held.symbol, held.strategy, fill, "settled at reconciliation",  # retry
                        sol_usd=self.sol_price, position=held, kv=self._settle_buy_kv(fill, held, now)))  # runs later
                continue
            if mint in self._buying or read is None:
                continue
            try:
                raw, dec = await read(mint)
            except Exception as exc:
                log.warning("in-flight buy %s: balance unavailable (%s)", signature, exc)
                continue
            try:
                st, fill = await self._buy_status(signature, mint)
            except Exception as exc:
                log.warning("in-flight buy %s: look-up failed (%s)", signature, exc)
                st, fill = "error", None
            if raw <= 0:
                # dropped only when its record says it failed, or when the wallet has read empty twice a minute apart
                # long after its blockhash died: one zero read can be a lagging node (fix review, Oct 15)
                first = self._adopt_zero_seen.setdefault(signature, now)
                if st == "failed" or (now - d.get("ts", now) > 600 and now - first >= 60):
                    done.add(signature)
                    self._adopt_zero_seen.pop(signature, None)
                continue
            self._adopt_zero_seen.pop(signature, None)
            if st == "failed":
                continue   # the tokens came some other way: reconciliation's orphan check sees them
            if fill is None:
                if now - d.get("ts", now) < ADOPT_WAIT_S:
                    continue
                fill = Fill(True, Side.BUY, mint, sol_amount=float(d.get("sol") or 0.0), token_amount=raw / 10**dec,
                            signature=signature, estimated=True)
            if mint in self.portfolio.positions:   # settled (or adopted) while we were waiting on the node
                continue
            pos = self.portfolio.adopt(d, fill, now, decimals=dec, sol_price=self.sol_price)
            note = f"adopted: a buy the bot sent and never settled ({signature}); its tokens are in the wallet"
            kv = self._settle_buy_kv(fill, pos, now)
            if not self._journal(lambda: self.store.trade(now, pos.id, pos.symbol, pos.strategy, fill, note,
                                                          sol_usd=self.sol_price, position=pos, kv=kv)):
                continue   # managed from memory; the pending record stays until a save holds it
            self.risk.state.blacklist.discard(mint)   # it's ours to manage now, not a coin to keep away from
            done.add(signature)
            adopted += 1
            msg = (f"{pos.symbol}: a buy sent before a stop (or of unknown outcome) landed: "
                   f"{fill.token_amount:,.0f} tokens for {fill.sol_amount:.4f} SOL"
                   f"{' (the order size: its record will correct it)' if fill.estimated else ''}. Managed as a "
                   f"{pos.strategy} position from now on.")
            log.warning(msg)
            self.store.event("reconcile", msg, mint, ts=now)
            await self.notifier.send("error", msg)
        if done:
            fresh = self.store.kv_get(BUYS_IN_FLIGHT_KEY) or {}   # buys journaled while we waited stay
            for signature in done:
                fresh.pop(signature, None)
            self.store.kv_set(BUYS_IN_FLIGHT_KEY, fresh)
        if adopted:
            await self._cash_from_wallet()   # the wallet already paid for them: cash is what it holds
        return adopted

    def _buy_settled(self, signature: str) -> bool:
        """A buy's settlement is on disk: its row landed (written in the same commit as its position and records)."""
        try:
            return bool(self.store.query("SELECT 1 FROM trades WHERE signature=? AND side='buy' AND success=1",
                                         (signature,)))
        except Exception:
            return False

    async def corrections_once(self) -> int:
        """Live, with each reconciliation: sales of written-off positions whose records turn up are booked to them,
        and estimated buy costs are replaced by the record's. Each correction, its trade row and its removal from the
        pending list are one commit, and one that already applied is never applied again (a replay after a stop
        credits nothing twice); one whose write fails stays pending (fix review, round 3). Returns how many applied."""
        if self.executor.simulated:
            return 0
        now, fixed = self.clock.now(), 0
        for key in (LATE_SALES_KEY, ENTRY_FIXES_KEY):
            for pos_id, e in list((self.store.kv_get(key) or {}).items()):
                if now - float(e.get("ts") or now) > CORRECTION_KEEP_S:
                    self._journal(lambda: self.store.save(kv={key: self._pending_without(key, pos_id, None)}))
                    continue
                for signature in list(e.get("sigs") or []):
                    try:
                        st, fill = (await self._sale_status(signature, e["mint"]) if key == LATE_SALES_KEY
                                    else await self._buy_status(signature, e["mint"]))
                    except Exception as exc:
                        log.debug("correction look-up %s failed: %s", signature, exc)
                        continue
                    if st == "landed" and fill is not None:
                        applied = self._correct_position(pos_id, key, e, fill)
                        if applied is None:
                            break          # not written: it stays pending, tried again next time
                        fixed += applied
                    elif st == "failed":
                        self._journal(lambda: self.store.save(kv={key: self._pending_without(key, pos_id, signature)}))
        if fixed:
            await self._cash_from_wallet()
        return fixed

    def _pending_without(self, key: str, pos_id: str, signature: str | None) -> dict:
        """The pending list as it stands now, without `signature` of `pos_id` (or without `pos_id` at all)."""
        pending = self.store.kv_get(key) or {}
        e = pending.get(pos_id)
        if e is not None:
            left = [x for x in e.get("sigs") or [] if signature is not None and x != signature]
            if left:
                e["sigs"] = left
            else:
                pending.pop(pos_id)
        return pending

    def _correct_position(self, pos_id: str, key: str, e: dict, fill: Fill) -> bool | None:
        """Apply one correction from its record (store.apply_correction): True if it applied, False if there was
        nothing to do (it had already, or the sale's proceeds are already booked; the pending entry goes), None if it
        stays pending (not written, or no position to correct yet). The in-memory position changes only once the
        write holds, and its copy keeps every field as it is (round 4: dataclasses.replace re-ran __post_init__,
        which set a closed position's zero remaining tokens back to its full size)."""
        sale = key == LATE_SALES_KEY
        note = (f"a sale written off as unknown landed for {fill.sol_amount:.4f} SOL" if sale
                else f"entry corrected from its record ({fill.sol_amount - float(e.get('recorded') or 0.0):+.5f} SOL)")
        pos = next((p for p in [*self.portfolio.positions.values(), *self.portfolio.closed] if p.id == pos_id), None)
        if sale and pos is not None and fill.signature in pos.booked_sigs:
            # its proceeds are in the position already (another write saved them): only the pending entry goes
            ok = self._journal(lambda: self.store.save(kv={key: self._pending_without(key, pos_id, fill.signature)}))
            return False if ok else None
        new = None
        if pos is not None:
            new = copy.copy(pos)
            if sale:
                new.realized_sol += fill.sol_amount
                new.fees_sol += fill.fees_sol
                new.booked_sigs = [*pos.booked_sigs, fill.signature]
            else:
                new.entry_sol += fill.sol_amount - float(e.get("recorded") or 0.0)
                new.fees_sol += fill.fees_sol - float(e.get("recorded_fees") or 0.0)
                new.entry_estimated = False
            if not new.is_open and new.exit_reason:
                new.exit_reason = f"{new.exit_reason}; {note}"
        try:
            status = self.store.apply_correction(pos_id, "sale" if sale else "entry", fill, note,
                                                 sol_usd=self.sol_price, position=new,
                                                 kv={key: self._pending_without(key, pos_id, fill.signature)},
                                                 recorded=e.get("recorded"), recorded_fees=e.get("recorded_fees"))
        except Exception as exc:
            log.error("correction of %s not written (%s): it stays pending", pos_id, exc)
            return None
        if status == "unresolved":
            return None
        if status == "applied" and pos is not None:
            for f in ("entry_sol", "realized_sol", "fees_sol", "exit_reason", "booked_sigs", "entry_estimated"):
                setattr(pos, f, getattr(new, f))
        if status == "applied":
            msg = f"Position {pos.symbol if pos else pos_id}: {note}."
            log.warning(msg)
            self.store.event("reconcile", msg, fill.mint, ts=self.clock.now())
            self._spawn(self.notifier.send("error", msg))
        return status == "applied"

    async def _sale_status(self, signature: str, mint: str) -> tuple[str, Fill | None]:
        """The executor's three-way look-up; an executor with only landed_sale answers landed or failed."""
        status = getattr(self.executor, "sale_status", None)
        if status is not None:
            return await status(signature, mint)
        f = await self.executor.landed_sale(signature, mint)
        return ("landed", f) if f is not None else ("failed", None)

    async def _buy_status(self, signature: str, mint: str) -> tuple[str, Fill | None]:
        """The same for a buy; without the three-way look-up, no record counts as not yet found (the wallet's
        tokens then decide after ADOPT_WAIT_S)."""
        status = getattr(self.executor, "buy_status", None)
        if status is not None:
            return await status(signature, mint)
        landed = getattr(self.executor, "landed_buy", None)
        f = await landed(signature, mint) if landed is not None else None
        return ("landed", f) if f is not None else ("missing", None)

    async def _reconcile_missing(self, held: dict[str, tuple[int, int]], now: float) -> int:
        """Close each position whose tokens read zero on two sweeps in a row and on a last read of its own."""
        closed = 0
        for pos in self.portfolio.open_positions():
            lock = self._pos_locks.setdefault(pos.mint, asyncio.Lock())
            if lock.locked():
                continue   # a sale in flight settles it itself
            if held.get(pos.mint, (0, 0))[0] > 0:
                self._missing.pop(pos.mint, None)
                continue
            n = self._missing[pos.mint] = self._missing.get(pos.mint, 0) + 1
            if n < 2:
                continue   # one read can lag a buy that just landed
            try:
                raw, _ = await self.executor.token_balance(pos.mint)
            except Exception as exc:
                log.warning("reconciliation: balance of %s unavailable (%s)", pos.symbol, exc)
                continue
            if raw > 0:
                self._missing.pop(pos.mint, None)
                continue
            async with lock:
                if pos.is_open and await self._close_missing(pos, now):
                    closed += 1
            if not pos.is_open:
                self._missing.pop(pos.mint, None)
        for mint in [m for m in self._missing if m not in self.portfolio.positions]:
            self._missing.pop(mint)
        return closed

    async def _tokens_gone(self, pos: Position, now: float) -> bool:
        """A sale read no tokens. Close the position (pricing any sale of unknown outcome that landed) only once they
        have read none for ZERO_CONFIRM_S and a fresh read agrees; until then nothing changes and the exit retries."""
        first = self._zero_since.setdefault(pos.mint, now)
        if now - first < ZERO_CONFIRM_S:
            return False
        read = getattr(self.executor, "token_balance", None)
        if read is not None:
            try:
                raw, _ = await read(pos.mint)
            except Exception as exc:
                log.warning("%s: the balance check before closing failed (%s); trying again later", pos.symbol, exc)
                return False
            if raw > 0:
                log.warning("%s: a sale read no tokens but they're there: the read lagged", pos.symbol)
                self._zero_since.pop(pos.mint, None)
                return False
        self._zero_since.pop(pos.mint, None)
        # The tokens are gone: an earlier sale whose outcome was unknown may have landed (its transaction record says
        # what it paid; audit Oct 8: this used to book a landed sale as a total loss), or they were sold by hand or
        # moved out.
        await self._close_missing(pos, now, why="the wallet has no tokens left")
        return False

    async def _close_missing(self, pos: Position, now: float,
                             why: str = "no tokens in the wallet on two checks in a row") -> bool:
        """Close a position whose tokens are gone. A sale of it whose outcome was unknown may have landed: its
        transaction record says what it paid. Without one the realised amount is unknown and the rest is written
        off, which the exit reason says. A sale whose record can't be had (the look-up fails, or the node has none
        yet) isn't evidence of no sale: while the sales found don't cover the position, it waits up to
        LOOKUP_GRACE_S, looking again at most once a minute; after that the write-off keeps those sales for a later
        correction (live-path audit Oct 15, finding 3; fix review). Returns whether it closed."""
        if now < self._lookup_retry_at.get(pos.mint, 0.0):
            return False
        rows = self.store.query("SELECT DISTINCT signature FROM trades WHERE position_id=? AND side='sell' AND success=0"
                                " AND signature IS NOT NULL AND error LIKE ?", (pos.id, UNKNOWN_OUTCOME + "%"))
        # a sale whose proceeds are already in the position (whichever write saved them) is never booked again
        sigs = [r["signature"] for r in rows if r["signature"] not in pos.booked_sigs]
        landed, unresolved = [], []
        for s in sigs:
            try:
                st, f = await self._sale_status(s, pos.mint)
            except Exception as exc:
                log.warning("reconciliation: looking up %s failed (%s)", s, exc)
                st, f = "error", None
            if st == "landed" and f is not None:
                landed.append(f)
            elif st in ("missing", "error"):
                unresolved.append(s)
        covered = sum(f.token_amount for f in landed) >= pos.remaining_tokens * 0.995
        if unresolved and not covered:
            since = self._lookup_failed_since.setdefault(pos.mint, now)
            if now - since < LOOKUP_GRACE_S:
                self._lookup_retry_at[pos.mint] = now + 60.0
                log.warning("%s: tokens gone but %d sale(s) have no record yet; looking again in a minute",
                            pos.symbol, len(unresolved))
                return False
        self._lookup_failed_since.pop(pos.mint, None)
        self._lookup_retry_at.pop(pos.mint, None)
        reason = "sold or missing on-chain (reconciliation)"
        kv = None
        if unresolved and not covered:   # registered in the commit that closes it (fix review, round 3)
            late = self.store.kv_get(LATE_SALES_KEY) or {}
            late[pos.id] = {"mint": pos.mint, "sigs": unresolved, "ts": now}
            kv = {LATE_SALES_KEY: late}
        if landed:
            fill = Fill(True, Side.SELL, pos.mint, sol_amount=sum(f.sol_amount for f in landed),
                        token_amount=pos.remaining_tokens, fees_sol=sum(f.fees_sol for f in landed),
                        signature=landed[-1].signature)
            note = f"{reason}: {len(landed)} sale(s) of unknown outcome landed for {fill.sol_amount:.4f} SOL"
            self.portfolio.apply_sell(pos, fill, now, note)
            pos.booked_sigs.extend(f.signature for f in landed[:-1] if f.signature)
            # the sale and the position it closes are one write, before anything is awaited (fix review, Oct 15)
            self._settle_write(lambda: self.store.trade(now, pos.id, pos.symbol, pos.strategy, fill, note,
                                                        sol_usd=self.sol_price, position=pos, kv=kv))
        else:
            what = ("its sales have no record after an hour: " + ", ".join(unresolved) + " are looked up again"
                    if unresolved else "none of its sales is on-chain" if sigs else "no sale to look up")
            note = f"{reason}: realised amount unknown ({what})"
            self.portfolio.write_off(pos, now, note)
            self._settle_write(lambda: self.store.save(position=pos, kv=kv))
        await self._cash_from_wallet()
        self.store.event("reconcile", note, pos.mint, ts=now)
        await self._on_closed(pos, note, now, emergency=False)
        self.reclaim_accounts([pos.mint])
        msg = f"{pos.symbol}: {why}; position closed as {note}."
        log.warning(msg)
        await self.notifier.send("error", msg)
        return True

    async def _reconcile_orphans(self, held: dict[str, tuple[int, int]], now: float) -> int:
        """Tokens worth execution.reconcile_min_sol or more held without a position on two sweeps in a row: an event
        and one alert per coin, and a sale through the normal sell path if execution.reconcile_sell_orphans is on."""
        exe = self.cfg.execution
        if self._orphan_alerted is None:
            self._orphan_alerted = set((self.store.kv_get(RECONCILE_KEY) or {}).get("alerted") or [])
        # wrapped SOL and the profit vault's stablecoin are held on purpose
        skip = {p.mint for p in self.portfolio.open_positions()} | self._buying \
            | {SOL_MINT, USDC_MINT, self.cfg.profit_sweep.stable_mint}
        found = {m: v for m, v in held.items() if v[0] > 0 and m not in skip}
        self._orphan_alerted &= set(found)   # one that's gone and comes back is news again
        prices = await self._orphan_prices(list(found)) if found else {}
        report: dict[str, float] = {}
        acted = 0
        for mint, (raw, dec) in found.items():
            price, stage = prices.get(mint, (0.0, Stage.MIGRATED))
            value = raw / 10**dec * price
            if value < exe.reconcile_min_sol:
                continue
            report[mint] = round(value, 6)
            seen = self._orphan_seen[mint] = self._orphan_seen.get(mint, 0) + 1
            if seen < 2:
                continue   # a buy settling right now looks the same for a moment
            acted += 1
            if mint not in self._orphan_alerted:
                self._orphan_alerted.add(mint)
                msg = (f"{raw / 10**dec:,.0f} tokens of {mint} (~{value:.4f} SOL) are in the wallet without a "
                       f"position, probably from an order whose outcome was unknown. "
                       + ("The bot is selling them." if exe.reconcile_sell_orphans else
                          "Sell them by hand, or set execution.reconcile_sell_orphans: true."))
                self.store.event("orphan", msg, mint, data={"raw": raw, "value_sol": value}, ts=now)
                log.warning(msg)
                await self.notifier.send("error", msg)
            if exe.reconcile_sell_orphans and self._orphan_sells.get(mint, 0) < RECONCILE_SELL_TRIES \
                    and mint not in self._buying and mint not in self.portfolio.positions:
                await self._sell_orphan(mint, raw, dec, price, stage, now)
        for mint in [m for m in self._orphan_seen if m not in report]:
            self._orphan_seen.pop(mint)
        self.store.kv_set(RECONCILE_KEY, {"ts": now, "orphans": report, "alerted": sorted(self._orphan_alerted)})
        return acted

    async def _orphan_prices(self, mints: list[str]) -> dict[str, tuple[float, Stage]]:
        """SOL per whole token, and where it trades: the bonding curve on-chain, else the pool on-chain, else the
        market feed's price."""
        out: dict[str, tuple[float, Stage]] = {}
        if self.pool_prices is not None:
            try:
                for m, cp in (await self.pool_prices.curve_prices(mints)).items():
                    if not cp.complete:
                        out[m] = (cp.price_sol, Stage.CURVE)
            except Exception as exc:
                log.debug("reconciliation: curve prices failed: %s", exc)
        rest = [m for m in mints if m not in out]
        if not rest:
            return out
        try:
            snaps = await self.market.snapshots(rest, enrich=False)
        except Exception as exc:
            log.debug("reconciliation: snapshots failed: %s", exc)
            snaps = {}
        pools = [(m, s.pair_address) for m, s in snaps.items() if s is not None and s.pair_address]
        if pools and self.pool_prices is not None:
            try:
                for m, pp in (await self.pool_prices.prices(pools)).items():
                    out[m] = (pp.price_sol, Stage.MIGRATED)
            except Exception as exc:
                log.debug("reconciliation: pool prices failed: %s", exc)
        for m, s in snaps.items():
            if m not in out and s is not None:
                px = s.price_sol or (s.price_usd / self.sol_price if s.price_usd and self.sol_price else None)
                if px:
                    out[m] = (px, Stage.MIGRATED)
        return out

    async def _sell_orphan(self, mint: str, raw: int, dec: int, price_sol: float, stage: Stage, now: float) -> None:
        """Sell tokens held without a position: only that amount, so a position bought since keeps its own."""
        exe = self.cfg.execution
        self._orphan_sells[mint] = self._orphan_sells.get(mint, 0) + 1
        req = OrderRequest(
            mint=mint, side=Side.SELL, stage=stage, token_amount=raw / 10**dec, decimals=dec,
            slippage_bps=exe.curve_slippage_bps if stage == Stage.CURVE else exe.default_slippage_bps,
            reason="tokens without a position (reconciliation)", sol_price_usd=self.sol_price,
            reference_price_usd=price_sol * self.sol_price if self.sol_price else None,
            decided_at=now, strategy="reconcile",
        )
        try:
            with self._order_out():
                fill = await self.executor.sell(req)
        except Exception as exc:
            log.warning("orphan sale of %s failed: %s", mint, exc)
            self.store.event("error", f"orphan sale exception: {exc}", mint, ts=now)
            return
        self._journal(lambda: self.store.trade(now, None, mint[:6], "reconcile", fill, req.reason,
                                               sol_usd=self.sol_price))
        if not fill.success:
            self.store.event("order_failed", f"orphan sale: {fill.error}", mint, ts=now)
            return
        self._orphan_seen.pop(mint, None)
        msg = f"Sold {fill.token_amount:,.0f} tokens of {mint} held without a position for {fill.sol_amount:.4f} SOL."
        self.store.event("orphan_sold", msg, mint, ts=now)
        await self.notifier.send("sell", msg)

    def find_position(self, query: str) -> Position | None:
        q = query.strip().lower()
        for p in self.portfolio.open_positions():
            if p.mint.lower().startswith(q) or p.symbol.lower() == q:
                return p
        return None

    async def sell_position(self, query: str, reason: str = "manual sell", urgent: bool = True) -> str:
        """`urgent=False` (Telegram's /sell and /sellall): the normal sale slippage, wider only after a failure, not
        the emergency one (the Oct 26 security review, finding 5: a hijacked account plus a sandwich bot)."""
        pos = self.find_position(query)
        if pos is None:
            return f"No open position matches '{query}'."
        now = self.clock.now()
        snaps = await self.market.snapshots([pos.mint], enrich=False)
        snap = snaps.get(pos.mint)
        # the chain's price first, as the exit loops use (tenth review: an indexer that lags a crash set the order's
        # price floor too high, and live refuses a sale whose route pays under its floor)
        price = (await self._onchain_price_usd(pos) or (snap.price_usd if snap and snap.price_usd else None)
                 or pos.last_price_usd or pos.entry_price_usd)
        async with self._pos_locks.setdefault(pos.mint, asyncio.Lock()):   # never alongside an exit in flight
            if not pos.is_open:
                return f"{pos.symbol} was already sold."
            ok = await self._sell(pos, 1.0, reason, urgent, now, price, snap)
        return f"{'Sold' if ok else 'Sell FAILED for'} {pos.symbol}."

    async def sell_all(self, reason: str = "manual sell-all", urgent: bool = True) -> str:
        out = [await self.sell_position(p.mint, reason, urgent) for p in list(self.portfolio.open_positions())]
        return "\n".join(out) or "No open positions."

    def set_manual_pause(self, paused: bool) -> None:
        self.manual_pause = paused
        self.persist_state()

    async def _review_strategy(self, strategy: str, pnl: float, now: float) -> None:
        """Pause a strategy whose last N trades have a profit factor below the floor."""
        hist = self._closed_pnls.setdefault(strategy, [])
        hist.append(pnl)
        if not getattr(getattr(self.cfg.strategies, strategy, None), "auto_pause", True):
            return
        n = self.cfg.risk.strategy_review_trades
        if len(hist) < n or strategy in self.paused_strategies:
            return
        recent = hist[-n:]
        wins = sum(x for x in recent if x > 0)
        losses = -sum(x for x in recent if x <= 0)
        pf = wins / losses if losses > 0 else float("inf")
        if pf < self.cfg.risk.strategy_min_profit_factor:
            msg = (f"Strategy '{strategy}' paused: profit factor {pf:.2f} over its last {n} trades "
                   f"(net {sum(recent):+.3f} SOL). Review with `memebot report`, then remove it from "
                   f"paused_strategies via `memebot resume-strategy {strategy}`.")
            self.paused_strategies[strategy] = msg
            self.store.event("strategy_paused", msg, ts=now)
            await self.notifier.send("halt", msg)

    # ----------------------------------------------------- connectivity
    async def check_network_once(self) -> None:
        """Pause new entries while the internet is down; resume on fresh data once it's back."""
        if self.net is None:
            return
        now = self.clock.now()
        await self._probe_blocked(now)
        if self.net.is_offline(now):
            if self.offline_since is None:
                self.offline_since = self.net.offline_since() or now
                if self.net.filtered:
                    sites = ", ".join(self.net.blocked_hosts()[:4]) or "crypto services"
                    msg = (f"A web filter is blocking {sites} (SSL handshake failure). If you use a VPN, it has "
                           f"probably dropped (they often do when a laptop sleeps): reconnect it. New trades are "
                           f"paused and open ones can't be checked until then; the bot carries on by itself once "
                           f"the sites answer. `memebot net-check` lists every service.")
                    log.warning(msg)
                    self.store.event("net", "blocked by a web filter: " + sites, ts=now)
                    if self.cfg.resilience.popup_when_blocked:
                        popup("memebot: reconnect the VPN",
                              f"memebot can't reach {sites}: the network blocks them.\n\nIf you use a VPN, it "
                              f"probably disconnected when the laptop slept. Reconnect it; the bot carries on by "
                              f"itself.")
                    await self.notifier.send("status", msg)
                    return
                log.warning("internet connection lost: no new trades until it is back")
                self.store.event("net", "offline", ts=now)
                await self.notifier.send(
                    "status", "Internet connection lost. New trades are paused; open positions are managed "
                              "again as soon as the connection is back.")
            return
        if self.offline_since is None:
            return
        down_s = now - self.offline_since
        self.offline_since = None
        self.outages_today += 1
        self.offline_s_today += down_s
        self._fresh_start(now)
        opens = self.portfolio.open_positions()
        went_unwatched = down_s >= self.cfg.resilience.sleep_gap_s
        if went_unwatched:
            for p in opens:   # nobody could check them, so they weren't sold on time: like a sleep
                p.asleep_s += down_s
                self.store.upsert_position(p)
            self._certify_grace(now)
        msg = (f"Back online after {down_s / 60:.1f} min. {len(opens)} open position(s) are being checked now"
               + (" (`memebot report` leaves them out: they went unwatched)" if opens and went_unwatched else "")
               + f"; new trades resume in {self.cfg.resilience.resume_grace_s / 60:.0f} min.")
        log.warning(msg)
        self.store.event("net", msg, ts=now)
        await self.notifier.send("status", msg)

    async def _probe_blocked(self, now: float) -> None:
        """While a filter blocks some sites, the loops that use them are paused, so nothing would notice them
        coming back: ask each one directly every PROBE_EVERY_S."""
        hosts = self.net.blocked_hosts() if self.net is not None else []
        if not hosts or now - self._last_probe < PROBE_EVERY_S:
            return
        self._last_probe = now
        results = await asyncio.gather(*(self.probe_host(h) for h in hosts[:6]), return_exceptions=True)
        for host, err in zip(hosts, results):
            if err is None:
                self.net.ok(host)
            else:
                self.net.fail(str(err), host)

    def _fresh_start(self, now: float) -> None:
        """After an outage or a sleep: entry confirmations collected before it are stale, so start them over,
        and give the watchlist a little time to refresh before any new trade."""
        self.entries_blocked_until = max(self.entries_blocked_until, now + self.cfg.resilience.resume_grace_s)
        for w in self.watchlist.values():
            w.signal_streak.clear()
            w.next_eval = min(w.next_eval, now)
        for p in self.portfolio.open_positions():
            p.last_update = now          # the gap is not "no price data"
            p.failed_sells = 0           # failures during it must not max out slippage
            p.first_failed_sell_at = None
            self._slip_fails.pop(p.mint, None)

    def _certify_grace(self, now: float) -> None:
        """After a sleep or an outage, as after a start: no certification day is written for START_GRACE_S, so the
        replays of the gap catch up first (the Oct 26 chaos test: the first pass after a night's sleep wrote the day
        with the trades the sleep left open counted as unresolved, and a written day is never rewritten)."""
        from .strategy.certify import START_GRACE_S

        self._certify_after = max(getattr(self, "_certify_after", 0.0), now + START_GRACE_S)

    async def check_wake_once(self) -> None:
        """Runs every 5 s; a much longer gap means the computer slept (a laptop's lid closed) or the bot froze.
        Nobody watched the open positions meanwhile, so their results don't measure the strategy: they are
        marked (Position.asleep_s) and `memebot report` leaves them out."""
        now = self.clock.now()
        last, self._last_awake_check = self._last_awake_check, now
        if last is None or now - last < self.cfg.resilience.sleep_gap_s:
            return
        gap = now - last
        self.sleeps_today += 1
        self.asleep_s_today += gap
        opens = self.portfolio.open_positions()
        for p in opens:
            p.asleep_s += gap
            self.store.upsert_position(p)
        self._fresh_start(now)
        self._certify_grace(now)
        msg = (f"The computer was asleep (or the bot froze) for {gap / 60:.0f} min. "
               + (f"{len(opens)} open position(s) went unwatched: they are checked now, and `memebot report` "
                  f"leaves them out (they weren't sold on time). " if opens else "")
               + f"New trades resume in {self.cfg.resilience.resume_grace_s / 60:.0f} min.")
        log.warning(msg)
        self.store.event("sleep", msg, ts=now, data={"from": last, "s": round(gap)})
        await self.notifier.send("status", msg)

    def _startup_note(self, now: float) -> str:
        parts = []
        if self.restart_note:
            parts.append(f"Restarted automatically ({self.restart_note}).")
        last = self.store.last_equity_ts()
        down = last is not None and now - last > self.cfg.resilience.downtime_alert_minutes * 60
        if down:
            h = (now - last) / 3600
            parts.append(f"The bot was not running for {h:.1f} h" + (f" ({int(h // 24)} d {h % 24:.0f} h)" if h >= 24
                                                                        else "") + " before this start.")
        if self.heartbeat_alarm is False:
            # the one alarm that works while the PC is off (Oct 22: a 36 h outage was only reported once it was
            # over, because nothing outside the PC was watching)
            parts.append(("Nothing told you while it was down: " if down else "")
                         + "no outside alarm is set up. Create a free healthchecks.io check (period 10 min, grace "
                           "20 min), put its ping URL in .env as HEARTBEAT_URL, and connect its Telegram integration "
                           "to hear on your phone when this PC goes silent (README, \"Get told when the PC is off\").")
        return " ".join(parts)

    def request_restart(self, why: str) -> None:
        """Stop cleanly (state saved, positions restored on the way back) and exit with EXIT_RESTART, which
        `memebot supervise` answers by starting the bot again on the code now on disk."""
        from .supervisor import EXIT_RESTART

        log.info("restarting: %s", why)
        self.store.event("status", f"restarting: {why}", ts=self.clock.now())
        self.exit_code = EXIT_RESTART
        self.stop()

    def _check_restart_request(self) -> None:
        """`memebot restart` (from another window, e.g. over remote desktop) leaves a file in the log
        folder; only a supervised bot acts on it, since nothing would start an unsupervised one again."""
        from .supervisor import RESTART_REQUEST

        if not self.heartbeat_file:
            return
        f = Path(self.heartbeat_file).with_name(RESTART_REQUEST)
        try:
            why = f.read_text().strip() or "asked for with `memebot restart`"
            f.unlink()
        except OSError:
            return
        self.request_restart(why)

    def _touch_heartbeat(self) -> None:
        if not self.heartbeat_file:
            return
        try:
            Path(self.heartbeat_file).write_text(str(self.clock.now()))
        except OSError as exc:
            log.debug("heartbeat file: %s", exc)

    # ------------------------------------------------------ regime / equity
    async def update_regime_once(self) -> None:
        chg = await self.market.sol_change_24h()
        st = self.regime.update(chg, self.clock.now())
        log.debug("regime %s x%.2f", st.label, st.multiplier)

    def _pick_up_manual_reset(self, equity: float) -> None:
        """`memebot reset-kill-switch` run while the bot is running: apply it here, or the bot's own
        state (saved every minute) would write the pauses straight back."""
        requested = float(self.store.kv_get("kill_switch_reset_at") or 0.0)
        if requested > self._kill_reset_seen:
            self._kill_reset_seen = requested
            log.warning("automatic pauses cleared by hand; drawdown and today's loss are measured from here")
            self.risk.resume(equity, now=requested)   # a stage rule's evidence counts from the reset (risk/stage.py)

    def _trading_in_flight(self) -> bool:
        """A sale, a buy or a profit sweep is running right now."""
        return bool(self._buying) or self._sweep_lock.locked() or any(lk.locked() for lk in self._pos_locks.values())

    def _pick_up_paper_topup(self, now: float | None = None) -> None:
        """`memebot paper-topup` run while the bot is running (Oct 9): applied here once no position is open, or
        the bot's own state (saved every minute) would write the old cash straight back."""
        req = self.store.kv_get(PAPER_TOPUP_KEY)
        if not req or not self.executor.simulated or self.portfolio.open_positions() or self._trading_in_flight():
            return
        self.store.kv_set(PAPER_TOPUP_KEY, None)
        old, to = self.portfolio.cash_sol, float(req["to"])
        if to <= old:
            return
        note_paper_topup(self.store, self.start_equity, to - old)
        self.portfolio.cash_sol = to
        self.risk.resume(to, now=self.clock.now())
        self.risk.state.peak_equity = to
        self.start_equity = to                  # the vault rebuilds from here before banking again
        msg = f"paper cash {old:.4f} -> {to:.4f} SOL (+{to - old:.4f}); trades, the shadow book and the vault are unchanged"
        log.warning(msg)
        self.store.event("paper_topup", msg, ts=now)   # the time of the equity reading that holds it

    async def record_equity_once(self) -> float:
        now = self.clock.now()
        self._retry_unsaved()
        self.creators.prune(now)
        self.snipers.prune(now)
        for mint in [m for m, b in self.copy_buys.items() if max(b.values(), default=0) < now - 86_400]:
            self.copy_buys.pop(mint, None)
        # not while a trade is settling: its proceeds or stake would be booked on top of a balance that has them
        if self.wallet_balance is not None and not self._trading_in_flight():
            epoch = self._trade_epoch
            try:
                balance = await self.wallet_balance()
            except Exception as exc:
                log.debug("wallet balance refresh failed: %s", exc)
            else:
                # an order that started while the balance was being read (a buy landing then was deducted twice:
                # live-path audit Oct 15, finding 7) leaves the books as they are until the next quiet minute
                if epoch == self._trade_epoch and not self._trading_in_flight():
                    self.portfolio.cash_sol = balance
                    self._cash_dirty = False
        equity = self.portfolio.equity_sol(self.sol_price)
        if self.start_equity is None and equity > 0:
            self.start_equity = equity
        if self.reputation is not None:
            self.reputation.flush()
            if int(now) % 86_400 < 60:
                self.reputation.prune(now, self.cfg.reputation.prune_days)
        if self.outcomes is not None:
            self.outcomes.flush(now)
        if int(now) % 86_400 < 60:   # once a day: the dashboard's price ticks are kept a week
            try:
                self.store.ticks_prune(now - TICKS_KEEP_S)
            except Exception as exc:
                log.debug("price ticks not pruned: %s", exc)
        self._pick_up_paper_topup(now)
        equity = self.portfolio.equity_sol(self.sol_price)
        risk_equity = self.portfolio.risk_equity_sol(self.sol_price)   # unsold paper gains don't set the peak
        self._pick_up_manual_reset(risk_equity)
        if (msg := self._stage_check(now)) is not None:   # also after a restart: the record decides, not memory
            await self.notifier.send("halt", msg)
        # a cash figure the wallet hasn't confirmed since a skipped sync (it may count a sale twice) mustn't set the
        # peak the kill switch measures from: the risk checks wait for the next clean read (fix review, Oct 15)
        for msg in ([] if self._cash_dirty and not self.executor.simulated
                    else self.risk.update_equity(risk_equity, now)):
            log.warning(msg)
            self.store.event("halt", msg, ts=now)
            await self.notifier.send("halt", msg)
        self.store.equity(now, equity, self.portfolio.cash_sol, len(self.portfolio.open_positions()),
                          self.regime.state.label)
        self.persist_state()
        self._touch_heartbeat()
        self._check_restart_request()
        if self.cold is not None and not self._trading_in_flight():
            self._spawn(self._cold_sweep(now))
        day = self.risk.state.day
        if self._summary_day and day != self._summary_day:
            if self.check_updates:
                await self._check_updates()
            await self.notifier.send("daily", self.daily_report(self._summary_day))
            await self._maybe_weekly(now)
            self.outages_today, self.offline_s_today = 0, 0.0
            self.sleeps_today, self.asleep_s_today = 0, 0.0
            if self.narratives is not None:
                self.narratives.reset_day()
            self.reclaim_accounts(None)  # daily catch-all for accounts a failed cleanup left behind
            try:
                self.store.prune(now - self.cfg.storage.retain_days * 86_400)
                if self.cfg.storage.raw_retain_days > 0:
                    self.store.prune_raw(now - self.cfg.storage.raw_retain_days * 86_400)
            except Exception as exc:
                log.warning("database prune failed: %s", exc)
            # only the configured journal's own file (keep=0 otherwise): `memebot simulate` runs on a journal of its
            # own, and its copy passed for a backup of the real one, which the pruning counted (Oct 26 chaos test)
            own = (self.store.path != ":memory:"
                   and Path(self.store.path).resolve() == Path(self.cfg.storage.db_path).resolve())
            try:
                job = (self.store, self.cfg.storage.db_path, self.cfg.storage.backup_keep if own else 0, now)
                # a big journal takes seconds to copy: off the event loop, so exits keep running meanwhile
                saved = await asyncio.to_thread(backup_journal, *job) if THREADED_BACKUP else backup_journal(*job)
                if saved is not None:
                    log.info("journal backed up to %s", saved)
            except Exception as exc:   # a full disk must not stop trading; doctor shows the backups' age
                log.warning("journal backup failed: %s", exc)
        self._summary_day = day
        return equity

    async def update_outcomes_once(self) -> int:
        if self.outcomes is None or self.offline_since is not None:
            return 0  # an outage would look like every token vanished and corrupt the labels
        return await self.outcomes.update(self.market, self.clock.now())

    async def maybe_run_review(self) -> None:
        """Kick off the nightly review once per UTC day at the configured hour."""
        if self.review_hook is None or not self.cfg.review.enabled:
            return
        from datetime import datetime, timezone

        now = datetime.fromtimestamp(self.clock.now(), tz=timezone.utc)
        day = now.strftime("%Y-%m-%d")
        if now.hour != self.cfg.review.hour_utc or day == self._last_review_day:
            return
        self._last_review_day = day
        self.store.kv_set("last_review_day", day)
        self._spawn(self.review_hook())

    # ------------------------------------------------------------- live loop
    async def _loop(self, name: str, fn: Callable[[], Awaitable[Any]], interval: float) -> None:
        while not self._stop.is_set():
            try:
                await fn()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("%s loop error", name)
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass

    async def _poll_discovery(self) -> None:
        for poller in self.pollers:
            for cand in await poller():
                await self.add_candidate(cand)

    def stop(self) -> None:
        self._stop.set()
        if self.stream:
            self.stream.stop()

    async def _check_updates(self, announce: bool = False) -> None:
        from .utils.version import commits_behind, update_line

        self.updates_behind = await asyncio.to_thread(commits_behind)
        msg = update_line(self.updates_behind)
        if msg and announce:
            log.info(msg)
            await self.notifier.send("status", msg)

    async def run(self) -> None:
        self.restore_state()
        if not self.executor.simulated:
            self._spawn(self._adopt_buys())   # a buy that landed while the bot was down (finding 2)
        if self.check_updates:
            self._spawn(self._check_updates(announce=True))
        if self.copy_wallets and self.stream:
            await self.stream.subscribe_accounts(sorted(self.copy_wallets))
        tasks = []
        if self.strategies:
            tasks += [
                asyncio.create_task(self._loop("discovery", self._poll_discovery, self.cfg.discovery.poll_interval_s)),
                asyncio.create_task(self._loop("evaluate", self.evaluate_once,
                                               max(2.0, self.cfg.discovery.reevaluate_every_s / 4))),
            ]
        else:
            # Only self-scanning strategies (boost, swing) are on: checking DexScreener/Jupiter candidates
            # would spend API quota (Jupiter's free tier is 1 request/s) that exits need.
            log.info("no watchlist strategies enabled: candidate discovery and evaluation are idle")
        tasks += [
            asyncio.create_task(self._loop("positions", self.manage_positions_once, self.cfg.exits.check_interval_s)),
            asyncio.create_task(self._loop("fast_exits", self.fast_exits_once, self.cfg.exits.fast_price_interval_s)),
            asyncio.create_task(self._loop("regime", self.update_regime_once, self.cfg.regime.update_interval_s)),
            asyncio.create_task(self._loop("equity", self.record_equity_once, 60.0)),
            asyncio.create_task(self._loop("outcomes", self.update_outcomes_once, 60.0)),
            asyncio.create_task(self._loop("review", self.maybe_run_review, 60.0)),
            asyncio.create_task(self._loop("network", self.check_network_once, 10.0)),
            asyncio.create_task(self._loop("wake", self.check_wake_once, 5.0)),
            asyncio.create_task(self._loop("pool_tapes", self.refresh_pool_tapes_once, self.cfg.crowd.loop_interval_s)),
            asyncio.create_task(self._loop("migration_curves", self.record_migration_curves_once, 20.0)),
        ]
        if not self.executor.simulated and self.cfg.execution.reconcile_interval_s > 0:   # real money only
            tasks.append(asyncio.create_task(self._loop("reconcile", self.reconcile_once,
                                                        self.cfg.execution.reconcile_interval_s)))
        if not self.executor.simulated and self.cfg.execution.books_check_interval_s > 0:   # report only (Oct 26, r4)
            from .portfolio.books_check import TICK_S, BooksCheck  # the books against the wallet

            tasks.append(asyncio.create_task(self._loop("books", BooksCheck(self).tick, TICK_S)))
        if self.swing is not None and self.cfg.strategies.swing.enabled:
            tasks.append(asyncio.create_task(self._loop("swing", self.swing_once,
                                                        self.cfg.strategies.swing.check_interval_s)))
        if self.boost_scanner is not None and self.cfg.strategies.boost.enabled:
            tasks.append(asyncio.create_task(self._loop("boost", self.boost_once,
                                                        self.cfg.strategies.boost.scan_interval_s)))
            tasks.append(asyncio.create_task(self._loop("boost_shadow", self.boost_shadow_once, 60.0)))
            if self.cfg.strategies.boost.record_trigger_context:
                tasks.append(asyncio.create_task(self._loop("boost_record", self.boost_record_once, 30.0)))
            tasks.append(asyncio.create_task(self._loop("boost_mode", self.boost_mode_once, 10.0)))
            if self.pool_prices is not None:
                tasks.append(asyncio.create_task(self._loop("boost_watch", self.boost_watch_once, 3600.0)))
                tasks.append(asyncio.create_task(self._loop("program_watch", self.program_watch_once, 3600.0)))
            if self.buyback_watch is not None:
                tasks.append(asyncio.create_task(self._loop("buyback_watch", self.buyback_watch_once, 60.0)))
            if self.crowd_watch is not None:
                tasks.append(asyncio.create_task(self._loop("crowd_watch", self.crowd_watch_once, 300.0)))
            if self.pump_channel is not None:
                tasks.append(asyncio.create_task(self._loop("pump_channel", self.pump_channel_once, 6 * 3600.0)))
            if self.cfg.notify.test_reminders:
                tasks.append(asyncio.create_task(self._loop("test_reminders", self.tests_ready_once, 3 * 3600.0)))
            if self.cfg.notify.verdicts:
                tasks.append(asyncio.create_task(self._loop("verdicts", self.verdicts_once, 6 * 3600.0)))
            if self.insider_alarm is not None:
                tasks.append(asyncio.create_task(self._loop("insider_alarm", self.insider_alarm_once,
                                                            self._insider_poll_s())))
        if self.paper_tests:
            # the tests' own clocks, frozen: not BOOST's settings
            from .strategy.late_curve import LOOK_S, PASS_S

            tasks.append(asyncio.create_task(self._loop("paper_tests_look", self.paper_tests_look_once, LOOK_S)))
            tasks.append(asyncio.create_task(self._loop("paper_tests_exits", self.paper_tests_exits_once, PASS_S)))
        if self.sd300 is not None:
            from .strategy.sd300 import RESOLVE_EVERY_S

            tasks.append(asyncio.create_task(self._loop("sd300", self.sd300_once, RESOLVE_EVERY_S)))
        if self.recorders is not None:
            self._recorders_attach()
            tasks.append(asyncio.create_task(self._loop("recorders", self.recorders_once, RECORDERS_EVERY_S)))
        if self.stream:
            tasks.append(asyncio.create_task(self.stream.run(self.on_pump_event)))
        for runner in self.extra_runners:
            tasks.append(asyncio.create_task(runner()))
        mode = "PAPER" if self.executor.simulated else "LIVE"
        note = self._startup_note(self.clock.now())
        names = ([s.name for s in self.strategies] + (["swing"] if self.swing is not None else [])
                 + (["boost"] if self.boost_scanner is not None else []))
        await self.notifier.send("status", f"memebot started in {mode} mode. Strategies: "
                                           f"{', '.join(names)}. "
                                           f"{len(self.portfolio.open_positions())} open position(s). {note}".strip())
        try:
            await self._stop.wait()
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            # a sale still settling finishes and is booked before the state is saved: cancelled or left running,
            # a paper sale's cash was lost on restart and a live one was written off at 0 SOL (concurrency audit,
            # Oct 11). Bounded by a live sale's longest settle.
            exits = [t for t in self._exit_tasks if not t.done()]
            if exits:
                log.info("waiting for %d sale(s) in flight before stopping", len(exits))
                await asyncio.wait(exits, timeout=self.cfg.execution.confirm_timeout_s + 30)
            for test in self.paper_tests:
                try:
                    test.flush()
                except Exception as exc:
                    log.debug("paper test flush: %s", exc)
            self._opp_flush(self.clock.now())
            if self.recorders is not None:   # what the recorders have open is kept as it stands
                try:
                    self.recorders.stop(self.clock.now())
                except Exception as exc:
                    log.debug("recorders at stop: %s", type(exc).__name__)
            self.persist_state()
            await self.notifier.send("status", "memebot stopped. " + self.summary_line())

    def _closed_between(self, start: float, end: float) -> list:
        """Positions closed in [start, end): this run's, plus the journal's from before a restart (restore_state
        reloads open positions only, so a restart mid-day dropped the day's earlier trades; report audit, Oct 11)."""
        from types import SimpleNamespace

        out = {p.id: p for p in self.portfolio.closed if p.closed_at is not None and start <= p.closed_at < end}
        try:
            rows = self.store.conn.execute("SELECT id, data FROM positions WHERE status='closed' AND closed_at >= ? "
                                           "AND closed_at < ?", (start, end)).fetchall()
        except Exception as exc:
            log.debug("closed positions read failed: %s", exc)
            rows = []
        for row in rows:
            if row["id"] in out:
                continue
            try:
                d = json.loads(row["data"])
                out[row["id"]] = SimpleNamespace(
                    id=row["id"], symbol=d.get("symbol", "?"), strategy=d.get("strategy", "?"),
                    entry_sol=float(d.get("entry_sol") or 0.0), realized_sol=float(d.get("realized_sol") or 0.0),
                    closed_at=d.get("closed_at"), exit_reason=d.get("exit_reason"), asleep_s=d.get("asleep_s", 0.0))
            except Exception as exc:
                log.debug("closed position %s unreadable: %s", row["id"], exc)
        return list(out.values())

    def telegram_line(self) -> str:
        """Are Telegram commands getting through, and messages going out? Why not, in words (Oct 20: commands went
        unanswered and nothing said why)."""
        n = self.cfg.notify
        if self.telegram is not None:
            line = self.telegram.health_line(self.clock.now())
        elif not n.telegram_enabled:
            line = "Telegram commands: off (notify.telegram_enabled is false: memebot telegram-setup turns it on)"
        elif not n.telegram_commands:
            line = "Telegram commands: off (notify.telegram_commands is false)"
        else:
            line = "Telegram commands: off (TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID missing in .env: memebot telegram-setup)"
        if self.telegram_out is not None and self.telegram_out.problem:
            line += f"; messages to you fail: {self.telegram_out.problem}"
        return line

    def daily_report(self, day: str) -> str:
        """Plain-text daily summary (the daily email / Telegram message)."""
        from datetime import datetime, timezone

        start = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        end = start + 86_400
        eq = self.portfolio.equity_sol(self.sol_price)
        mode = "PAPER" if self.executor.simulated else "LIVE"
        lines = [f"Daily summary for {day} (UTC), {mode} mode", ""]
        base = self.start_equity or self.cfg.risk.starting_balance_sol
        # the result since the very start: profit banked in the vault counts, paper top-ups don't (report audit,
        # Oct 11: the email read -68% while the whole was about even, and +0% after losing 60% and topping up); the %
        # is on the money put in (Oct 14: +0.3 SOL on a bankroll topped up from 0.8 to 10 SOL read as +37%)
        cold = self.cold.swept_sol() if self.cold is not None else 0.0   # moved to the cold wallet counts too
        banked = self.vault.state.swept_sol + cold
        ss = since_start(self.store, eq, base, banked)
        usd = f" (~${eq * self.sol_price:,.0f})" if self.sol_price else ""
        on = (f"{ss['made_sol']:+.4f} SOL on the {ss['put_in_sol']:.4f} SOL put in: {ss['start_sol']:.4f} at the start "
              f"+ {ss['topped_up_sol']:.4f} of paper top-ups" if ss["topped_up_sol"] else f"{ss['start_sol']:.4f} SOL")
        lines.append(f"Equity: {eq:.4f} SOL{usd}, {ss['made_pct'] or 0.0:+.1f}% since the start ({on}"
                     + (f"; {banked:.4f} SOL banked in the vault{' and the cold wallet' if cold else ''} counted"
                        if banked else "") + ")")
        if ss["last_topup_at"] is not None:
            when = datetime.fromtimestamp(ss["last_topup_at"], tz=timezone.utc).strftime("%b %d %H:%M UTC")
            lines.append(f"Since the last paper top-up ({when}, to {ss['last_topup_to_sol']:.4f} SOL): "
                         f"{ss['since_topup_sol']:+.4f} SOL ({ss['since_topup_pct'] or 0.0:+.1f}%)")
        if self.vault.state.sweeps or self.vault.state.pending_sol:
            lines.append("Profit vault: " + self.vault.line())
        if self.cold is not None:
            lines.append(self.cold.line(end, self.portfolio.risk_equity_sol(self.sol_price), self.executor.simulated))
        mm = money_line(self.cfg, eq, base)
        if mm:
            lines.append(mm)
        closed = self._closed_between(start, end)
        pnl = sum(p.realized_sol - p.entry_sol for p in closed)
        wins = sum(1 for p in closed if p.realized_sol > p.entry_sol)
        lines.append(f"Closed that day: {len(closed)} trade(s), {wins} won, net {pnl:+.4f} SOL")
        for p in sorted(closed, key=lambda p: p.closed_at or 0):
            r = p.realized_sol - p.entry_sol
            pct = r / p.entry_sol * 100 if p.entry_sol else 0.0
            why = why_unwatched(p.asleep_s, p.exit_reason)
            slept = f" (unwatched: {why}; kept apart in the report)" if why else ""
            lines.append(f"  {r:+.4f} SOL ({pct:+.0f}%)  {p.symbol} [{p.strategy}]  {p.exit_reason or ''}{slept}")
        open_pos = self.portfolio.open_positions()
        lines.append(f"Open now: {len(open_pos)}")
        lines.append(self.telegram_line())
        for p in open_pos:
            g = p.gain_pct(p.last_price_usd) if p.last_price_usd else 0.0
            lines.append(f"  {p.symbol} [{p.strategy}] {g:+.0f}% on {p.entry_sol:.3f} SOL")
        st = self.risk.state
        if st.kill_switch:
            if self.risk.ignore_pauses and not self.risk.manual_kill():
                lines.append(f"Kill switch would be on for real money: {st.kill_reason}. Paper keeps trading "
                             f"(risk.paper_ignores_pauses); `memebot reset-kill-switch` clears it.")
            else:
                lines.append(f"KILL SWITCH ON: {st.kill_reason}. Trading stays off until `memebot reset-kill-switch`.")
        if st.stage_pause:
            lines.append(live_stage.status_text(st.stage_pause, self.risk.stage_enforced))
        if self.paused_strategies:
            lines.append("Paused strategies: " + ", ".join(sorted(self.paused_strategies)))
        if self.manual_pause:
            lines.append("New trades are paused by you.")
        health = f"Health: {self.outages_today} internet outage(s)"
        if self.outages_today:
            health += f", {self.offline_s_today / 60:.0f} min offline in total"
        if self.sleeps_today:
            health += f"; asleep {self.sleeps_today} time(s), {self.asleep_s_today / 60:.0f} min in total"
        lines.append(health)
        watched = self.store.watched_hours(start, end)
        if watched < 23.5:
            lines.append(f"Watched the market {watched:.1f} of 24 h (the computer was asleep or the bot was off "
                         f"the rest: fewer trades, the same rules).")
        if self.narratives is not None:
            top = self.narratives.top_of_day()
            if top:
                lines.append("Hot narratives: " + ", ".join(f"'{k}' ({n} launches in "
                                                            f"{self.cfg.narrative.window_minutes:.0f} min)"
                                                            for k, n in top))
        if self.shadow is not None:
            now = self.clock.now()
            lines.extend(self.shadow.scorecard(now))
            lines.append(self.shadow.summary_line(now))
            lines.extend(self.shadow.breakdown(now, 24.0))
            week = self.shadow.stats(now, 168.0)
            if week.closed:
                lines.append(f"  last 7 days: {week.closed} closed, avg {week.avg_pct:+.1f}% (typical "
                             f"{week.median_pct:+.1f}%), win rate {week.win_rate:.0%}")
            awake = [r for r in self.store.closed_positions() if not unwatched(r)]
            pvs = self.shadow.paper_vs_shadow(awake)
            if pvs:
                lines.append(pvs)
                hcl = self.shadow.hybrid_call_line(awake)
                if hcl:
                    lines.append(hcl)
            al = self.shadow.alarm_line(awake)
            if al:
                lines.append(al)
            tvc = self.shadow.ticks_vs_candles(now)
            if tvc:
                lines.append(tvc)
            lines.extend(self.shadow.entry_rule_lines(now))
            lines.extend(self.shadow.decision_lines(now))
            slip = self.shadow.slippage_line(now)
            if slip:
                lines.append(slip)
            lines.extend(self.shadow.variant_lines(now))
            skips = self.store.query("SELECT message, COUNT(*) n FROM events WHERE kind='skip' AND message LIKE 'BOOST:%' "
                                     "AND ts >= ? GROUP BY message ORDER BY n DESC LIMIT 3", (now - 86400,))
            if skips:
                lines.append("  BOOST buys skipped today: " + "; ".join(f"{r['message'][7:]} ({r['n']})" for r in skips))
            ok, why = self.shadow.gate(now)
            lines.append(f"BOOST trading is {'ON' if ok else 'OFF'}: {why}")
            ready, rwhy = self.shadow.readiness(now)
            lines.append(f"Ready for real money: {'yes' if ready else 'not yet'} ({rwhy})")
            from .portfolio.growth import report_lines   # Ideas #294 / #298: the size the gate's trades support

            lines.extend(report_lines(self.shadow, self.cfg, now))
        if self.migration_curves is not None:
            from .analysis.grad_baseline import baseline_line

            base = baseline_line(self.store, self.clock.now())
            if base:
                lines.append(base)
        from .utils.version import update_line

        if update_line(self.updates_behind):
            lines.append(update_line(self.updates_behind))
        size = self.store.size_mb()
        if size > self.cfg.storage.warn_size_mb:
            lines.append(f"The journal is {size:,.0f} MB (over storage.warn_size_mb). Lower storage.retain_days / "
                         f"raw_retain_days, or start a fresh one with `memebot new-journal`.")
        s = self.stats
        lines.append(f"Since start-up: {s.candidates} tokens found, {s.evaluations} checks, "
                     f"{s.safety_rejects} failed safety, {s.signals} buy signals, {s.entries} entries")
        return "\n".join(lines)

    def summary_line(self) -> str:
        eq = self.portfolio.equity_sol(self.sol_price)
        closed = self.portfolio.closed
        wins = sum(1 for p in closed if p.realized_sol > p.entry_sol)
        # Nov 16 (the owner's yes; research/PAPER_GAP_NOV15.md finding 1): the total first. The wallet alone falls even
        # at break-even, since half of each win is moved to the vault and losses aren't; the vault at today's SOL price
        v = self.vault.state
        vault_sol = v.stable_usd / self.sol_price if self.sol_price and v.stable_usd else v.swept_sol
        total = (f"total {eq + vault_sol:.3f} SOL (wallet {eq:.3f} + vault {vault_sol:.3f}) | "
                 if v.sweeps or v.stable_usd else f"total {eq:.3f} SOL | ")
        line = (total + f"open {len(self.portfolio.open_positions())} | closed {len(closed)} "
                f"(win {wins}/{len(closed)}) | regime {self.regime.state.label}")
        if self.vault.state.sweeps or self.vault.state.pending_sol:
            line += " | " + self.vault.line()
        if self.manual_pause:
            line += " | PAUSED"
        return line
