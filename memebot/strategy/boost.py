"""BOOST strategy: buy late on the bonding curve, sell into pump.fun's post-graduation buyback.

Since 2026-07-21 pump.fun buys 17.6 SOL of every coin during the 5 minutes after it graduates. That
is the one structural buyer we found (research/POSTMORTEM.md). The trade:

  entry  the first time a coin's market cap reaches `entry_frac` (60%) of the graduation market cap,
         while it is no more than `max_below_peak_pct` below its all-time high
  exit   3 minutes after graduation (into the buyback), or at a -30% stop, or after 6 hours
         (exit_overrides.boost)

It made +8.7% a trade from Aug 21 to Sep 25 and lost 5.2% in the month before, so it has good and bad
stretches. The bot therefore keeps a shadow book: every trigger is recorded, whether or not it is
traded, and resolved later from pump.fun's 1-minute candles with the same exits and fees. Real entries
are only taken while the shadow trades that closed in the last `shadow_window_hours` averaged above
`shadow_min_avg_pct`. On the Jul-Sep history that switch roughly doubled the total profit.
"""

from __future__ import annotations

import bisect
import copy
import csv
import json
import logging
import math
import statistics
import time
from collections import deque
from pathlib import Path
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlparse

from ..analysis.entities import FunderTracer, group_holders
from ..analysis.holders import compute_holder_stats, owner_from_parsed_account
from ..analysis.tape import curve_tape_features
from ..config import BoostStrategyConfig, ShadowVariant
from ..constants import PUMP_CURVE_K, PUMP_GRADUATION_MCAP_SOL, PUMP_TOTAL_SUPPLY_TOKENS, SOL_MINT
from ..data.pool_price import POOL_BOOST_SOL
from ..models import Stage
from ..portfolio.exits import HYBRID_LATE_S
from ..portfolio.store import unwatched
from ..risk.costs import CostModel, price_impact_pct, venue_fee_pct
from ..utils.version import code_version, describe_commit

log = logging.getLogger(__name__)

HOLD_S = 6 * 3600.0
# A stop on a 1-minute candle fills this far from the stop toward the candle's low. Coins often crash
# through a stop within a second or two (one wallet dumps its bag); filling at the stop price made every
# candle replay about 8 points a trade too rosy. On 15 forward-test stops replayed trade by trade, real
# fills averaged -50%; filling at the stop said -37%, halfway to the low -52% (research/POSTMORTEM.md).
STOP_FILL = 0.5
FILL_MODEL = 5   # bumped when the replay changes; closed shadow trades from the last 14 days are re-scored
# The scorecard's early warning (Ideas #212, research/failfast_study.py): 441 historical trades of today's rule,
# resampled with the graduation share set to every new coin's ~75%. At each trade count, the middle-80% average
# (best and worst 10% dropped) and the graduation share fall below these cuts in fewer than 1 in 10 healthy runs.
FAILFAST_CUTS = ((50, -37.4, 0.64), (75, -33.8, 0.67), (100, -32.6, 0.68), (150, -30.5, 0.69), (200, -29.1, 0.70),
                 (300, -27.6, 0.71), (500, -26.0, 0.72))
# The share of buys that must graduate for the rule to break even when our own trades can't measure it yet.
# Oct 8 audit: October's graduates (+12-17% before costs, ~5 points of real costs on those prices) against
# never-graduates losing ~70-80% put it at ~86-90%; it was 0.80, so the alert email and live-check passed shares
# that lose money.
BREAK_EVEN_GRAD = 0.87
# The scorecard compares the skipped small-buy climbs with the bought coins from this many on: the Oct 6-8 live
# watches' 13 skipped coins (all graduated) were a 4% chance at the bought coins' 78%, so ~15 can tell (#203).
SKIP_VERDICT_N = 15
SKIP_REF_CUT = 0.3     # the cut the line follows when the skip is off (min_climb_avg_buy_sol=0)


def break_even_grad(trades, ret=None) -> tuple[float, bool]:
    """(the graduation share the rule needs to break even, measured?). From the trades' own results once there are 5+
    graduates and 3+ coins that never graduated: s x graduates' average + (1 - s) x the others' = 0, so the bar moves
    with how big the winners are (October's replay: ~88% at the book's costs, ~85% audited). Otherwise the history's
    BREAK_EVEN_GRAD. `ret(trade)` re-scores a trade (e.g. at audited costs); default its book result."""
    ret = ret or (lambda t: t.ret_pct)
    won = [ret(t) for t in trades if t.graduated_at is not None and t.ret_pct is not None]
    lost = [ret(t) for t in trades if t.graduated_at is None and t.ret_pct is not None]
    if len(won) < 5 or len(lost) < 3:
        return BREAK_EVEN_GRAD, False
    a, b = statistics.mean(won), statistics.mean(lost)
    if a <= 0:
        return 1.0, True      # the graduates themselves lose: no share breaks even
    if b >= 0:
        return 0.0, True
    return min(1.0, -b / (a - b)), True


def failfast_cuts(n: int) -> tuple[float, float] | None:
    """(middle-80% average cut, graduation share cut) for n trades, or None under the first row's count."""
    if n < FAILFAST_CUTS[0][0]:
        return None
    for (n0, t0, g0), (n1, t1, g1) in zip(FAILFAST_CUTS, FAILFAST_CUTS[1:]):
        if n <= n1:
            f = (n - n0) / (n1 - n0)
            return t0 + f * (t1 - t0), g0 + f * (g1 - g0)
    return FAILFAST_CUTS[-1][1], FAILFAST_CUTS[-1][2]


def small_climb(t: "ShadowTrade", cut: float) -> bool:
    """A trigger the small-buy skip (#203) keeps the bot from buying: its climb to 85% averaged under `cut` SOL a buy."""
    f = t.features
    return t.decision == "small-buy climb" or bool(cut > 0 and f.get("climb_seen") and f.get("climb_avg_buy", 1e9) < cut)


def hour_skipped(t: "ShadowTrade", hours: list[int]) -> bool:
    """A trigger the night skip (#285) keeps the bot from buying: the rule's buy falls in one of `hours` (UTC)."""
    return bool(hours) and datetime.fromtimestamp(t.entry_ts or t.ts, tz=timezone.utc).hour in hours


def result_source(t: "ShadowTrade", key: str) -> str:
    """Where ShadowBook.result(t) comes from, for the studies' counts (second review, Oct 19: hybrid scores on a
    1-second path, on 1-second candles and on 1-minute candles are counted apart)."""
    if key and t.policy_key == key and t.policy_ret_pct is not None:
        return {"ticks": "hybrid, 1-second path", "seconds": "hybrid, 1-second candles",
                "candles": "hybrid, 1-minute candles"}.get(t.policy_src, f"hybrid, {t.policy_src or 'unknown'}")
    return "fixed sale, second by second" if t.tick_ret_pct is not None else "fixed sale, 1-minute candles"


def pace_features(pace: dict, prefix: str = "pace") -> dict:
    """Store.market_pace's numbers as a shadow trade's features (#157): "pace_*" at the replay's buy (what the rule
    results use), "pace_live_*" at the bot's own decision. The gap unrounded (third review, Oct 20: 120.04 s rounded to
    120.0 read as covered where the live check said not; the fourth, the same day: it was still rounded to the ms)."""
    return {f"{prefix}_g": pace["g"], f"{prefix}_launches": pace["launches"], f"{prefix}_gap_s": float(pace["gap_s"])}


def pace_covered(t: "ShadowTrade") -> bool:
    """The feeds were up the whole hour before the replay's buy, so its graduation count can be read (#157): a count
    of today's method only (pace_v; older ones were the bot's own decision-time count under the same name)."""
    gap = t.features.get("pace_gap_s")
    return t.features.get("pace_v") == PACE_VERSION and gap is not None and gap <= PACE_MAX_GAP_S


def slow_market(t: "ShadowTrade", cut: int) -> bool:
    """A trigger the slow-market skip (#157) keeps the rule from buying: `cut` or fewer coins graduated in the hour
    before the replay's buy, with the feeds up that hour. Off (cut 0), nothing is: research/pace_week_study.py reads
    every buy. Judged on the replay's own count only (fourth review, Oct 20): the paper bot's "slow market" decision,
    made at its own moment, is an execution diagnostic, not the replayed rule's."""
    return cut > 0 and pace_covered(t) and t.features.get("pace_g", 10**9) <= cut


def hours_label(hours: list[int]) -> str:
    """[0, 1, 2, 3, 4, 5] -> "00-06"; anything not one block -> "00, 03, 22"."""
    hs = sorted(set(hours))
    if hs and hs == list(range(hs[0], hs[-1] + 1)):
        return f"{hs[0]:02d}-{hs[-1] + 1:02d}"
    return ", ".join(f"{h:02d}" for h in hs)


def middle_mean(xs: list[float]) -> float:
    """Average without the best and worst 10% (at least one each): the lottery tail swings the plain average."""
    s = sorted(xs)
    k = max(1, len(s) // 10) if len(s) > 2 else 0
    return statistics.mean(s[k:len(s) - k])
                 # (5: the look again before buying, buy_check_s, scored on candle closes since Sept 29)
# A buy level above the trigger is entered at first sight: mid-minute in the candle that first reaches it,
# TOUCH_FILL above the level (the bot's first-sight fills on coins that graduated: median 87.8% for an 85%
# level), and not if the coin graduated within TOUCH_REACT_S of that (too fast to buy).
TOUCH_FILL = 0.03
TOUCH_REACT_S = 7.0
GRAD_PRICE_SOL = PUMP_GRADUATION_MCAP_SOL / PUMP_TOTAL_SUPPLY_TOKENS
SEEN_TTL_S = 24 * 3600.0
KEEP_S = 30 * 86400.0          # in memory; the store keeps every shadow trade
ENTITY_NEW_TRACES = 12         # new funder lookups per buy (2 RPC calls each; known wallets are free)
STORE_KEY = "boost_shadow"     # where shadow trades lived before they got their own table
MODEL_KEY = "boost_grad_model"  # the fitted graduation model (plain numbers)
VARIANT_BACKFILL_S = 14 * 86400.0  # rule variants added later are replayed on this much history
STEADY_CUT_PCT = 1.5           # #262: a buy within this % of its 30-minute high came in "steady"
# #265: the hybrid exit measured in the report: sell HYBRID_AT_S after graduation unless the coin is already at
# HYBRID_HOLD_X the graduation price (most of October's 3x+ coins were by then), else hold to the normal sale
HYBRID_AT_S, HYBRID_HOLD_X = 30.0, 1.1
HYBRID_EARLY_S = 15.0   # the report also shows the hybrid judged at g+15 (research/hybrid_exit_study.py, Oct 10)
# Ideas #286: the report splits held coins at this pool opening (Position.pool_open_x). A first pool read later than
# POOL_OPEN_LATE_S after graduation (a restart, a slow pool lookup) is mostly the slide, not the opening: left out
POOL_OPEN_HIGH_X, POOL_OPEN_LATE_S = 1.05, 15.0
# Ideas #281: spike exits before the BOOST sale, measured on our own coins (spike_exit_line)
SPIKE_TP_X, SPIKE_ARM_X, SPIKE_TRAIL = 5.0, 3.0, 0.40
CLOSED_CHECKS = 5              # lookups a resolver pass keeps for closed trades (settling variants, re-scoring)
# An open shadow trade this long after its trigger and under NEAR_GRAD_FRAC at its last lookup is looked up only
# every SLOW_CHECK_EVERY_S: ~28% of triggers never reach 85% and stay open for 6 h, and the replay gives the same
# result whenever it runs, so checking them every pass only crowds out the rest
SLOW_CHECK_AFTER_S, SLOW_CHECK_EVERY_S, NEAR_GRAD_FRAC = 1800.0, 600.0, 0.75
TAPE_PAGES = 3                 # up to 300 curve trades before each trigger (one request per 100)
TAPE_DELAY_S = 20.0            # let pump.fun's trade index catch up with the trigger first
# the chain (data/chain_tape.py) indexes finalized blocks (~13 s behind) and its lag isn't published; its filter is the
# trigger's time, so a later read can only hold more of the trades before it, never fewer (REVIEW14, Nov 8)
CHAIN_TAPE_DELAY_S = 120.0
TAPE_TRIES = 3
RETRY_AFTER_S = 300.0          # pump.fun answers bursts with "wait 60 s": space the retries out
# Ideas #157: the market's pace in the hour before a buy (Store.market_pace). A launch gap over PACE_MAX_GAP_S means the
# feeds were down and the count can't be read (research/pace_week_study.py's MAX_GAP_S); PACE_REF_CUT is P's frozen
# cut, which the report's line follows while the skip is off
PACE_MAX_GAP_S, PACE_REF_CUT = 120.0, 40
PACE_VERSION = 2   # pace_once's count at the replay's buy, unrounded (fourth review, Oct 20); recorded as pace_v
HYBRID_1S_VERSION = 3   # hybrid_seconds_once's method (2: Oct 19, the second review; 3: Oct 20, the fourth review: a held
                        # coin's sale on 1-second prices too, not the candle replay's); recorded with each score
# how policy results are scored (in policy_key, so a change scores every trade again, and in the certification's
# fingerprint): 2 = Oct 20, a trade's price is known once its second is over on the path too (third outside review)
POLICY_SCORING_VERSION = 2
# the wallet-cluster snapshot's method (entities_at_buy), recorded with each one as ent_v (fourth review, Oct 20: a
# snapshot didn't say how its coverage was counted). 3: Oct 20, coverage over the whole top 10's holding, the bot's
# decision timed; snapshots without ent_v came from earlier methods and don't count in test E
ENT_VERSION = 3
TICK_DELAY_S = 2.0             # our reaction time: a sell lands this long after the price that set it off
REALISTIC_PRIORITY_FEE_SOL = 0.0001   # Ideas #218: recent pump.fun slots show ~0.00003-0.00007 SOL lands
# Ideas #268 (research/cost_audit_study.py, 55 pools rebuilt trade by trade): prices taken 2 s after the decision
# already carry the drift a real fill pays (buy +0.06%, sale -0.34% vs our real fills), so the book's 2% buy and 1%
# sale padding charge it twice: the book reads ~3.9 points a trade too low, the fees alone ~0.7 too low.
REALISTIC_BUY_SLIPPAGE_PCT = 0.0
REALISTIC_SELL_SLIPPAGE_PCT = 0.0
PATH_PAGES = 30                # up to 3,000 trades from the trigger to the exit
PATH_MAX_WINDOW_S = 3600.0     # second-level replays only for trades that closed within an hour
PATH_LEAD_S = 180.0            # paths start this long before the shadow entry: the first touch of 85% (#191)
EARLY_PATH_S = 900.0           # longer trades keep only their first 15 minutes: enough to judge entry rules
# decision paths (sixth outside review, Part B, 1b): every coin the bot's own rule passed, bought or not, around the
# moments the bot's exits decide: the decision (DECISION_ENTRY_S after it), the graduation (to g+DECISION_GRAD_S), the
# time stop; DECISION_PATH_PAGES a window. Version 1, Oct 21
# 2 (seventh outside review, finding 6): read from every rule pass, never the final decision; the graduation window to
# g+420 (a sale at 306 s landing late, retries); both windows near the 2 h boundary; each window's price at its start;
# windows that didn't reach their start retried; raw trades with their slot, order and transaction around each exit
# moment (journal table decision_raw, pruned after storage.raw_retain_days); the agent found from what was known
# 3 (ninth review): stricter coverage, the bot's own entry, usable prices; v2 re-collected. 4 (Nov 21): from the chain
# (data/chain_paths.py) where pump.fun's trade list refuses (the home PC: 807 of 807 failed by Nov 15); the v3 records
# that failed are read again under v4's own tries. The record says its source ("src")
DECISION_PATH_VERSION = 4
DECISION_LEAD_S, DECISION_ENTRY_S, DECISION_GRAD_S = 60.0, 900.0, 420.0
DECISION_STOP_MARGIN_S = 180.0   # graduation this close to the 2 h stop: both windows (the fill comes after the decision)
DECISION_PATH_PAGES = 40
# the raw windows: (name, from, to) relative to the decision ("d"), the graduation ("g") or the stop ("s")
DECISION_RAW = (("entry", "d", -10.0, 60.0), ("hybrid", "g", 20.0, 60.0), ("sale", "g", 280.0, 360.0),
                ("stop", "s", -30.0, 90.0))
# v4 from the chain: a busy pool is mostly an MEV bot's trade-less probes (~10 successful transactions a second), so
# the pool is read only around the moments the exits act on, each window whole. The graduation window holds the
# hybrid's call at g+30 (the price standing at g+29: its opening price, or a trade after it), its sale landing at
# g+32 and a retry's at g+42; the sale window the agent-timed sale from g+294 (a read before it sees the agent's
# earlier buys as early), the fixed one at g+306 landing at g+308, and a retry's. The entry window runs on the curve
# to the graduation, into the pool only for a decision this close to it (a landing after g needs a price too). The
# agent's buys come from its vault over [g, g+DECISION_GRAD_S], so it is found as from the whole window
CHAIN_GRAD_WINDOW, CHAIN_SALE_WINDOW, CHAIN_ENTRY_TAIL_S = (28.0, 44.0), (292.0, 322.0), 15.0
CHAIN_RETRY_S = 6 * RETRY_AFTER_S   # a coin whose read the RPC refused waits this long (the reads pause less)
# Ideas #249, measured only: a coin at RUNNER_MIN_MULT x our buy at the 300 s sale is held instead, and sold once it is
# RUNNER_TRAIL below its peak since then (filled RUNNER_LAG_S later), or at RUNNER_UNTIL_S after graduation
RUNNER_MIN_MULT, RUNNER_TRAIL, RUNNER_LAG_S, RUNNER_UNTIL_S = 2.0, 0.20, 3.0, 900.0
CLIMB_PAGES = 3                # curve trades read (x100) to find the start of a busy coin's climb to 85% (#203)
ENTRY_REACT_S = 7.0            # entry rules (#191): a buy fills this long after the look that decides it
FAST_REACT_S = 1.0             # ...and with a real-time trade feed, which the bot doesn't have (#219: measured only)
CANDLE_KEEP_S = 2 * 3600.0     # candles kept per settled shadow trade for backtest-boost (#138)


@dataclass
class BoostTrigger:
    mint: str
    symbol: str
    ts: float
    mcap_sol: float
    frac: float                # market cap / graduation market cap
    below_peak_pct: float
    created_at: float | None
    v_sol: float
    features: dict = field(default_factory=dict)  # what pump.fun showed at the trigger (for later study)

    @property
    def price_sol(self) -> float:
        return self.mcap_sol / PUMP_TOTAL_SUPPLY_TOKENS


def row_num(x, default: float = 0.0) -> float:
    """A board row's number, `default` when it isn't one (the Oct 26 chaos test: one market cap of "n/a" raised
    before its row was marked seen, so every scan failed while the row sat on the board)."""
    try:
        return default if x is None else float(x)
    except (TypeError, ValueError):
        return default


def standard_curve(coin: dict) -> bool:
    """The usual pump.fun curve (30 virtual SOL x 1.073B virtual tokens). Coins on other curve settings
    graduate at a different market cap, so the trigger math doesn't apply to them."""
    try:
        v_sol = float(coin.get("virtual_sol_reserves") or 0) / 1e9
        v_tok = float(coin.get("virtual_token_reserves") or 0) / 1e6
    except (TypeError, ValueError):
        return False
    return v_sol > 0 and abs(v_sol * v_tok / PUMP_CURVE_K - 1) <= 0.02


# pump.fun's quote_mint for coins traded against SOL: the zero address (or wrapped SOL)
SOL_QUOTES = ("11111111111111111111111111111111", SOL_MINT)


def sol_quoted(coin: dict) -> bool:
    """Traded against SOL. A coin quoted in USDC, PUMP, a tokenized stock, ... has its curve in that asset,
    so the trigger math doesn't apply to it. A list entry without a quote_mint is taken as SOL."""
    return coin.get("quote_mint") in (None, "", *SOL_QUOTES)


def plain_pump_coin(coin: dict) -> bool:
    """pump.fun's own program and a token program, no transfer fee or hook. The list carries these fields (all
    0/empty on Oct 12); absent fields pass, the on-chain mint check before a real buy decides."""
    return (coin.get("program") in (None, "pump") and not coin.get("transfer_hook_program")
            and not float(coin.get("transfer_fee_bps") or 0)
            and coin.get("token_program") in (None, "", "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                                              "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"))


def trigger_features(c: dict, now: float) -> dict:
    """What pump.fun's list says about a coin at its trigger: kept with every shadow trade so a few
    weeks of the bot's own unbiased triggers can show which of these predict a BOOST sale."""
    created = (c.get("created_timestamp") or 0) / 1000.0
    last_reply = (c.get("last_reply") or 0) / 1000.0

    def flag(key: str) -> bool | None:
        # None when pump.fun's record doesn't carry the field (Oct 16: the boards leave out the links, the replies and
        # the profile name), so a study never reads "unknown" as "no"
        return bool(c.get(key)) if key in c else None
    return {
        "age_min": round((now - created) / 60, 2) if created else None,
        "replies": c.get("reply_count"),
        "min_since_reply": round((now - last_reply) / 60, 2) if last_reply else None,
        "live": flag("is_currently_live"),
        "twitter": flag("twitter"), "telegram": flag("telegram"), "website": flag("website"),
        "nsfw": flag("nsfw"),
        "holder_reward": flag("is_holder_reward"),   # creator fees shared with holders
        "creator_named": flag("username"),            # the creator set a pump.fun profile name
        "creator": c.get("creator"),
        "mayhem": bool(c.get("mayhem_state") or c.get("is_mayhem_mode") or c.get("mayhem")),  # pump.fun's AI-agent coins
        "ath_usd": c.get("ath_market_cap"),
        "hour": datetime.fromtimestamp(now, tz=timezone.utc).hour,
        # Oct 15 (Ideas #168, #169, #155): the name and picture, for the scam-name, clone-farm and theme checks. The
        # picture's host names the launch tool that made the coin (pump.fun's own uploader, or a bot's: j7tracker,
        # rapidlaunch, gmgn, ...); pump.fun also keeps its own moderation verdict on every coin
        "name": (c.get("name") or "")[:64] or None,
        "image": (c.get("image_uri") or "")[:200] or None,
        "image_host": url_host(c.get("image_uri")),
        "meta_host": url_host(c.get("metadata_uri")),
        "pf_verdict": verdict_label(c.get("security_verdict")),
        "cashback": bool(c.get("is_cashback_enabled")),
        "tokenized_agent": bool(c.get("tokenized_agent")),
    }


def url_host(url) -> str | None:
    """The host of a coin's picture or metadata link ("ipfs.io", "metadata.j7tracker.io"), or None."""
    try:
        return urlparse(url).hostname if isinstance(url, str) and url else None
    except ValueError:
        return None


def verdict_label(v) -> str | None:
    """pump.fun's moderation verdict as "allow: benign", or None when the list doesn't carry one."""
    if not isinstance(v, dict) or not v.get("verdict"):
        return None
    return f"{v['verdict']}: {', '.join(str(r) for r in v.get('reasons') or [])}".rstrip(": ")[:80]


# the scanner's own cuts, counted in the opportunity ledger's "up" records (Nov 8, research/SKIP_RULES_NOV08.md): a coin
# they refuse is never watched, so until now nothing said how many buys each cut costs. Key -> the report's label
SCANNER_SKIPS = {"skip_below_peak": "15%+ below its high", "skip_old": "older than 12 h",
                 "skip_past_max": "first seen past 97%"}


class BoostScanner:
    """Turns pump.fun's coin list (the "graduating" board since Oct 16, the "recently traded" list before) into
    triggers. Each coin is judged once: the first time it is seen at or above the entry level."""

    def __init__(self, cfg: BoostStrategyConfig, already_seen: dict[str, float] | None = None) -> None:
        self.cfg = cfg
        # mints judged before a restart (from the shadow book) are not judged again
        self.seen: dict[str, float] = dict(already_seen or {})
        # coins at the entry level the scanner refused, by SCANNER_SKIPS key, since the engine last took them (Nov 8,
        # research/SKIP_RULES_NOV08.md): these never reach the shadow book, so nothing else counts what the cuts cost
        self.skips: dict[str, int] = {}

    def _skip(self, key: str) -> None:
        self.skips[key] = self.skips.get(key, 0) + 1

    def scan(self, coins: list[dict], now: float) -> list[BoostTrigger]:
        cfg, out = self.cfg, []
        for c in coins:
            mint = c.get("mint")
            if not mint or c.get("complete") or mint in self.seen or not sol_quoted(c) or not standard_curve(c) \
                    or not plain_pump_coin(c):
                continue
            mcap = row_num(c.get("market_cap"))
            frac = mcap / PUMP_GRADUATION_MCAP_SOL
            if frac < cfg.entry_frac:
                continue
            self.seen[mint] = now
            if frac > cfg.max_frac:
                self._skip("skip_past_max")   # first seen too close to graduation: the entry would be a chase
                continue
            created = row_num(c.get("created_timestamp")) / 1000.0 or None
            if created is not None and now - created > cfg.max_age_hours * 3600:
                self._skip("skip_old")
                continue
            usd, ath = row_num(c.get("usd_market_cap")), row_num(c.get("ath_market_cap"))
            if not (usd and ath) and row_num(c.get("chain_peak_mcap_sol")):
                usd, ath = mcap, row_num(c.get("chain_peak_mcap_sol"))   # the curve feed's high since it saw the coin
            below = max(0.0, (1 - usd / ath) * 100) if usd and ath else 0.0
            if below > cfg.max_below_peak_pct:
                self._skip("skip_below_peak")
                continue
            features = trigger_features(c, now)
            if c.get("chain") is not None:
                features["chain"] = c["chain"]   # the on-chain feed's view of it (data/curve_feed.py), to compare
            out.append(BoostTrigger(mint, c.get("symbol") or mint[:6], now, mcap, frac, below, created,
                                    row_num(c.get("virtual_sol_reserves")) / 1e9, features))
        for m in [m for m, t in self.seen.items() if now - t > SEEN_TTL_S]:
            del self.seen[m]
        return out


@dataclass
class SideCosts:
    buy_pct: float        # curve buy: venue + router fee + slippage + impact
    sell_amm_pct: float   # after graduation (PumpSwap)
    sell_curve_pct: float  # stopped out before graduation
    fixed_pct: float      # network fees + token-account close, both trades
    extra_sell_pct: float = 0.0  # the network fees of one more sell (split exits)

    @classmethod
    def from_model(cls, costs: CostModel, size_sol: float, sol_price_usd: float = 150.0,
                   buy_priority_fee_sol: float | None = None) -> "SideCosts":
        curve_impact = min(10.0, 100.0 * size_sol / 60.0)
        pool_liq = 2 * 85.0 * sol_price_usd  # a fresh PumpSwap pool holds ~85 SOL
        amm_impact = price_impact_pct(size_sol, pool_liq, sol_price_usd)
        grad_mcap_usd = PUMP_GRADUATION_MCAP_SOL * sol_price_usd
        curve_side = venue_fee_pct(Stage.CURVE, None) + costs.aggregator_fee_pct(Stage.CURVE, 0.0) + 2.0
        amm_side = (venue_fee_pct(Stage.MIGRATED, grad_mcap_usd, "pumpswap", sol_price_usd)
                    + costs.aggregator_fee_pct(Stage.MIGRATED, 0.0) + 1.0 + amm_impact)
        fixed = (costs.fixed_cost_sol(Stage.CURVE, buy_priority_fee_sol) + costs.fixed_cost_sol(Stage.MIGRATED)
                 + costs.account_cost_sol()) / max(size_sol, 1e-6) * 100
        extra_sell = costs.fixed_cost_sol(Stage.MIGRATED) / max(size_sol, 1e-6) * 100
        return cls(curve_side + curve_impact, amm_side, curve_side + curve_impact, fixed, extra_sell)

    @classmethod
    def realistic(cls, costs: CostModel, size_sol: float, sol_price_usd: float = 150.0,
                  priority_fee_sol: float = REALISTIC_PRIORITY_FEE_SOL) -> "SideCosts":
        """What a trade would really cost (Ideas #218): no router fee (Jupiter's /build), a priority fee recent
        pump.fun transactions show is plenty, and the slippage measured on 430 history buys (the price a second
        or two after the decision moved -0.03% / -0.2% on average, our own impact ~0.07%) instead of the
        model's 2% padding. Ideas #268 audited it against real fills on 55 rebuilt pools: the replays' prices,
        taken 2 s after the decision, already carry the drift of selling into the farmers' exit at ~300 s, so
        neither side keeps padding (what's left is the fees: ~3.1% a round trip at 0.053 SOL). Sandwiches (0 of
        1,202 sales at our size) and failed transactions aren't in it: only real fills can measure those."""
        import copy

        exe = copy.copy(costs.exe)
        exe.router, exe.priority_fee_sol = "build", priority_fee_sol
        c = cls.from_model(CostModel(exe), size_sol, sol_price_usd, priority_fee_sol)
        buy_pad, sell_pad = 2.0 - REALISTIC_BUY_SLIPPAGE_PCT, 1.0 - REALISTIC_SELL_SLIPPAGE_PCT
        return cls(c.buy_pct - buy_pad, c.sell_amm_pct - sell_pad, c.sell_curve_pct - buy_pad, c.fixed_pct,
                   c.extra_sell_pct)

    @property
    def round_trip_pct(self) -> float:
        return self.buy_pct + self.sell_amm_pct + self.fixed_pct

    def renet(self, other: "SideCosts", ret_pct: float, amm: bool) -> float:
        """A trade's net return under these costs, given its net return under `other`."""
        s0 = other.sell_amm_pct if amm else other.sell_curve_pct
        s1 = self.sell_amm_pct if amm else self.sell_curve_pct
        gross = (1 + ret_pct / 100 + other.fixed_pct / 100) / ((1 - other.buy_pct / 100) * (1 - s0 / 100))
        return (gross * (1 - self.buy_pct / 100) * (1 - s1 / 100) - self.fixed_pct / 100 - 1) * 100


def simulate(entry_ts: float, entry_price: float, candles: list[tuple], graduated_at: float | None,
             now: float, costs: SideCosts, stop_pct: float = 30.0, exit_after_s: float = 180.0,
             hold_s: float = HOLD_S, curve_time_stop_s: float | None = None, take_pct: float | None = None,
             take_after_s: float = 120.0, stop_fill: float = STOP_FILL) -> tuple[float, float, str] | None:
    """Replay one BOOST trade on 1-minute (t, open, high, low, close) candles, as the research did.
    Checks start with the first candle after the entry minute. Returns (exit time, net return %,
    reason), or None while the trade is still open. `take_pct`: sell early, from `take_after_s` after
    graduation, once the price is up that much (a candle that reaches both the stop and the target
    counts as the stop). A stop fills `stop_fill` of the way from the stop price to the candle's low
    (0 = at the stop, 1 = at the low), or at the open if the candle opened below the stop."""
    stop = entry_price * (1 - stop_pct / 100)
    take = entry_price * (1 + take_pct / 100) if take_pct is not None else None
    exit_px = exit_t = None
    reason, amm = "6 h", graduated_at is not None
    last = None
    for t, o, hi, lo, c in candles:
        if t <= entry_ts:
            continue
        last = (t, c)
        if graduated_at is not None and t + 60 > graduated_at + exit_after_s:
            # the candle holding the sell moment, interpolated: the next candle's open is up to a minute
            # late, while the buyback is still lifting the price
            at = max(0.0, min(1.0, (graduated_at + exit_after_s - t) / 60))
            exit_px, exit_t, reason = o + (c - o) * at, t, "sold into BOOST"
            break
        if lo <= stop:
            exit_px, exit_t, reason = min(o, stop - stop_fill * (stop - lo)), t, "stop"
            amm = graduated_at is not None and t >= graduated_at
            break
        if take is not None and graduated_at is not None and t >= graduated_at + take_after_s and hi >= take:
            exit_px, exit_t, reason = max(o, take), t, "took the pop"
            break
        if t >= entry_ts + hold_s:
            exit_px, exit_t = o, t
            amm = graduated_at is not None and t >= graduated_at
            break
        if curve_time_stop_s is not None and t >= entry_ts + curve_time_stop_s \
                and (graduated_at is None or t < graduated_at):
            # a sale on the curve, whatever the coin did after it (report audit, Oct 11)
            exit_px, exit_t, reason, amm = o, t, "time stop", False
            break
    if exit_px is None:
        limit = hold_s if curve_time_stop_s is None or graduated_at is not None else curve_time_stop_s
        if now < entry_ts + limit + 120 or last is None:
            return None
        exit_t, exit_px = last
        amm = graduated_at is not None and exit_t >= graduated_at
    sell = costs.sell_amm_pct if amm else costs.sell_curve_pct
    ret = (exit_px / entry_price * (1 - costs.buy_pct / 100) * (1 - sell / 100) - costs.fixed_pct / 100 - 1) * 100
    return exit_t, ret, reason


def exit_kind(reason: str) -> str:
    """The family of a BOOST position's exit, for comparing it with its shadow twin (#266, #265, #263)."""
    r = reason.lower()
    return ("dead coin" if r.startswith("dead coin") else "hybrid" if r.startswith("hybrid exit")
            else "agent-timed" if "after the agent's buy" in r else "300 s sale" if "sell into boost" in r
            else "buyback done" if "boost buyback" in r else "time stop" if "time stop" in r else "other")


def position_data(row) -> dict:
    """A stored position row's whole record (its `data` JSON: boost_mode, migrated_at, pool_open_x, ...); {} if the
    row has none or it can't be read."""
    try:
        return json.loads(row["data"] or "{}")
    except (ValueError, TypeError, KeyError, IndexError):
        return {}


# Ideas #217: a coin that has stayed 30% below our entry for 5 s never came back in the history (1 of 45 such coins
# graduated; none of 385 graduates went that low), and selling then beat holding by +2.2 / +5.0 / +0.6 points a trade.
# Measured on our own coins' price paths (ShadowBook.dead_coin_line) before it may ever trade. October changed it
# (#266): 8% of graduates dipped 30%+ under the fill first, so the fast rule sells graduates. The slow line, 50% for
# 5 minutes, sold 2 of 288 graduates and frees a never-graduate's slot ~110 minutes sooner (money-neutral).
DEAD_COIN_PCT = 30.0
DEAD_COIN_S = 5.0
SLOT_DEAD_PCT = 50.0
SLOT_DEAD_S = 300.0


def off_high_pct(candles: list, entry_ts: float, entry_px: float | None = None,
                 window_s: float = 1800.0) -> float | None:
    """How far (%) the price at the buy (`entry_px`, else the last complete minute's close) sat under the highest
    1-minute close of the `window_s` before it (Ideas #262's "steady vs choppy"), from the resolver's candles (time,
    open, high, low, close). Only minutes that ended by `entry_ts` count: a candle is stamped with its minute's start
    and closes on the minute's last trade, so the first version read the price up to a minute after the buy (the
    shadow book's entry_ts is a minute start: the whole next minute) and its 28-point split was lookahead
    (research/entry_quality_study.py, Oct 10). None with under 5 complete minutes in the window."""
    closes = [c[4] for c in candles if entry_ts - window_s <= c[0] and c[0] + 60 <= entry_ts and c[4]]
    if len(closes) < 5:
        return None
    now = entry_px or closes[-1]
    return round(max(0.0, 1 - now / max(closes + [now])) * 100, 3)


def dead_coin_sale(path: list, t0: float, entry_ts: float, entry_price: float, until: float,
                   pct: float = DEAD_COIN_PCT, hold_s: float = DEAD_COIN_S,
                   delay_s: float = TICK_DELAY_S) -> tuple[float, float] | None:
    """(time, price) of a dead-coin sale on a stored price path (one price a second: [[seconds after t0, price]]):
    the price stayed `pct`% below `entry_price` for `hold_s` seconds (a trade back above the line starts over),
    sold `delay_s` later at the first price from then on. None if it didn't happen before `until`."""
    line = entry_price * (1 - pct / 100)
    pts = [(t0 + s, p) for s, p in path if p and entry_ts + delay_s <= t0 + s < until]
    since = trigger = None
    for t, p in pts:
        if since is not None and t >= since + hold_s:
            trigger = since + hold_s
            break
        if p <= line:
            since = t if since is None else since
        else:
            since = None
    if trigger is None:
        if since is None or until < since + hold_s:
            return None
        trigger = since + hold_s   # no trade back above the line before `until`: a coin nobody trades any more
    sell_at = trigger + delay_s
    later = [p for t, p in pts if t >= sell_at]
    before = [p for t, p in pts if t < sell_at]
    return sell_at, (later[0] if later else before[-1])


def simulate_ticks(entry_ts: float, ticks: list[tuple[float, float]], graduated_at: float | None, until: float,
                   costs: SideCosts, stop_pct: float = 30.0, exit_after_s: float = 180.0,
                   curve_time_stop_s: float | None = None, delay_s: float = TICK_DELAY_S
                   ) -> tuple[float, float, str] | None:
    """Replay one BOOST trade on every trade's price (Ideas #136) instead of 1-minute candles. `ticks` are
    (time, price) oldest first and cover the market up to `until`. Every order fills `delay_s` after the
    moment that set it off (the buy after the trigger, a stop after the price went through it, the BOOST
    sale after `exit_after_s`), at the median price of the trades within a second of then: trade times
    are block times, and one block can hold a 9 SOL sell that drops the curve 30% and the buys that lift
    it back, so a single trade's price is a coin flip. A stop needs the median of the last three trades
    through it, not one wick. Candles fill stops at the stop price and so flatter crashes inside a
    minute. Returns (exit time, net return %, reason), or None if the ticks don't reach an exit."""
    times = [t for t, _ in ticks]

    def price_near(x: float) -> float | None:
        window = [p for _, p in ticks[bisect.bisect_left(times, x - 1.0):bisect.bisect_right(times, x + 1.0)]]
        if window:
            return statistics.median(window)
        i = bisect.bisect_right(times, x) - 1  # no trade that second: the last one before it
        return ticks[i][1] if i >= 0 else None

    entry_at = entry_ts + delay_s
    entry = price_near(entry_at)
    if not entry or bisect.bisect_right(times, entry_at + 1.0) == 0:
        return None
    stop = entry * (1 - stop_pct / 100)
    deadlines = []
    if graduated_at is not None:
        deadlines.append((graduated_at + exit_after_s, "sold into BOOST"))
    if curve_time_stop_s is not None and (graduated_at is None or graduated_at > entry_ts + curve_time_stop_s):
        deadlines.append((entry_ts + curve_time_stop_s, "time stop"))
    deadline, why = min(deadlines) if deadlines else (None, "")
    exit_t = reason = None
    for i, (t, _) in enumerate(ticks):
        if t <= entry_at + 1.0:
            continue
        if deadline is not None and t >= deadline:
            break
        if statistics.median(p for _, p in ticks[max(0, i - 2):i + 1]) <= stop:
            exit_t, reason = t + delay_s, "stop"
            break
    if exit_t is None:
        if deadline is None or deadline + delay_s > until:
            return None
        exit_t, reason = deadline + delay_s, why
    exit_px = price_near(exit_t)
    amm = graduated_at is not None and exit_t >= graduated_at
    sell = costs.sell_amm_pct if amm else costs.sell_curve_pct
    ret = (exit_px / entry * (1 - costs.buy_pct / 100) * (1 - sell / 100) - costs.fixed_pct / 100 - 1) * 100
    return exit_t, ret, reason


def curve_exit(path: dict | None, rows: list[list], entry_ts: float, sale_ts: float, costs: "SideCosts") -> float | None:
    """A curve sale's net % (finding 5): the entry on the stored first-15-minute path (1-s prices, TICK_DELAY_S after the
    buy), the exit at the curve's price at `sale_ts`: the median of the trades within a second of it, else the last
    trade before it. `rows` [ts, wallet, is_buy, sol, tokens, price_sol] oldest first. None without either price."""
    if not path or not path.get("path") or path.get("t0") is None:
        return None
    t0, prow = path["t0"], path["path"]
    secs = [r[0] for r in prow]
    i = bisect.bisect_right(secs, entry_ts + TICK_DELAY_S - t0) - 1
    entry = prow[i][1] if i >= 0 else None
    trades = [(r[0], r[5]) for r in rows if r[5] and r[5] > 0 and r[0] <= sale_ts + 1.0]
    if not entry or not trades:
        return None
    near = [px for ts, px in trades if abs(ts - sale_ts) <= 1.0]
    exit_px = statistics.median(near) if near else trades[-1][1]
    return (exit_px / entry * (1 - costs.buy_pct / 100) * (1 - costs.sell_curve_pct / 100) - costs.fixed_pct / 100 - 1) * 100


def path_known_price(path: dict, x: float) -> float | None:
    """The price known at time `x` on a stored 1-second path: the last trade whose second was over by then (a trade
    stamped with block time T happened within [T, T+1), so it is known from T+1). Rows hold [floor(T - t0), price], so
    T = ceil(t0) + the row's offset. None when the path doesn't reach x. Third outside review, Oct 20: the path was read
    at its own second, up to a second ahead, as the 1-second candles were before."""
    t0, rows = path.get("t0"), path.get("path") or []
    if t0 is None or not rows:
        return None
    base = math.ceil(t0)
    if base + rows[-1][0] < x - 2:
        return None
    i = bisect.bisect_right([r[0] for r in rows], x - 1 - base) - 1
    return rows[i][1] if i >= 0 else None


def hybrid_on_path(path: dict, graduated_at: float, ref_ret: float, at_s: float, hold_x: float, sale_s: float,
                   fixed_pct: float) -> tuple[float, str, str] | None:
    """The hybrid (#265) on a stored 1-second price path, against the trade's fixed-sale result `ref_ret`: judged on the
    price at g+`at_s` as the bot judges it; a coin under `hold_x` the graduation price sells TICK_DELAY_S later, the
    rest keeps the fixed sale. The difference is priced on the same path as the report's exit-timing line (points of
    the stake). None when the path doesn't cover the moments."""
    def at(x: float) -> float | None:
        return path_known_price(path, x)

    seen = at(graduated_at + at_s)
    if seen is None:
        return None
    if seen >= hold_x * GRAD_PRICE_SOL:
        return ref_ret, f"held past {at_s:g}s ({seen / GRAD_PRICE_SOL:.2f}x)", "ticks"
    p, base = at(graduated_at + at_s + TICK_DELAY_S), at(graduated_at + sale_s + TICK_DELAY_S)
    if not p or not base:
        return None
    gross = 1 + ref_ret / 100 + fixed_pct / 100
    return (ref_ret + (p / base - 1) * gross * 100,
            f"hybrid exit: {seen / GRAD_PRICE_SOL:.2f}x at {at_s:g}s, under {hold_x:g}x", "ticks")


def hybrid_on_seconds(closes: list[tuple[float, float]], graduated_at: float, at_s: float,
                      hold_x: float, sale_s: float | None = None) -> dict | None:
    """The hybrid's call (#265) on 1-second candles [(start of the second, close)], as the paper bot makes it
    (portfolio/exits.py): from g+`at_s` it judges the first pool price it has, and with none by g+`at_s`+HYBRID_LATE_S
    it holds. A candle's close is known once its second is over (pump.fun's timestamp is the second's start). A pool
    price stands until the next trade (an AMM's price only moves on trades), so the newest close since graduation is
    the price at any moment; `carried` says no trade landed between the decision and its fill TICK_DELAY_S later.
    Returns {"call": "sell" | "hold" | "late", "at_s": seconds after graduation it was judged, "seen", "fill",
    "carried"}, or None when the candles don't reach back to graduation (an incomplete answer: no reading). With
    `sale_s` (the candles must then reach past g+`sale_s`+TICK_DELAY_S), a coin it keeps also gets "sale": the price its
    fixed sale fills at, read the same way (fourth review, Oct 20: a kept coin's result came from the candle replay,
    whose sale reads into the minute's close)."""
    g = graduated_at
    if not closes or closes[0][0] > g:
        return None
    pool = [(ts, c) for ts, c in closes if ts >= g]

    def price(x: float) -> float | None:   # the pool price known at time x
        known = [c for ts, c in pool if ts + 1 <= x]
        return known[-1] if known else None

    first = g + at_s
    x = first if price(first) is not None else next((ts + 1 for ts, _ in pool if ts + 1 >= first), None)
    sale = price(g + sale_s + TICK_DELAY_S) if sale_s is not None else None
    if x is None or x > first + HYBRID_LATE_S:
        return {"call": "late", "at_s": None, "seen": None, "fill": None, "carried": None, "sale": sale}
    seen = price(x)
    if seen >= hold_x * GRAD_PRICE_SOL:
        return {"call": "hold", "at_s": round(x - g, 1), "seen": seen, "fill": None, "carried": None, "sale": sale}
    fill = price(x + TICK_DELAY_S)
    return {"call": "sell", "at_s": round(x - g, 1), "seen": seen, "fill": fill,
            "carried": not any(x <= ts <= x + TICK_DELAY_S - 1 for ts, _ in pool)}


def hybrid_on_candles(candles: list, graduated_at: float, entry_price: float | None, ref_ret: float, at_s: float,
                      hold_x: float, costs: "SideCosts") -> tuple[float, str, str] | None:
    """The same on saved 1-minute candles (no 1-second path): the price at g+`at_s` read inside its minute, as the
    fixed sale reads its own; a coin under `hold_x` sells there."""
    x = graduated_at + at_s
    c = next((c for c in candles if c[0] <= x < c[0] + 60), None)
    if c is None or not entry_price:
        return None
    seen = c[1] + (c[4] - c[1]) * (x - c[0]) / 60
    if seen >= hold_x * GRAD_PRICE_SOL:
        return ref_ret, f"held past {at_s:g}s ({seen / GRAD_PRICE_SOL:.2f}x)", "candles"
    ret = (seen / entry_price * (1 - costs.buy_pct / 100) * (1 - costs.sell_amm_pct / 100) - costs.fixed_pct / 100 - 1)
    return ret * 100, f"hybrid exit: {seen / GRAD_PRICE_SOL:.2f}x at {at_s:g}s, under {hold_x:g}x", "candles"


def replay_variant(ts: float, price_sol: float, frac: float, features: dict, v: ShadowVariant,
                   candles: list[tuple], graduated_at: float | None, now: float, costs: SideCosts,
                   stop_pct: float, exit_after_s: float, curve_time_stop_s: float | None,
                   with_exit: bool = False, default_entry_frac: float | None = None,
                   skip_mayhem: bool = False, entry_on_close: bool = False) -> dict | None:
    """One shadow trade under another rule set (#152). Returns {"ret": net %, or None when the variant
    wouldn't have bought, "reason": ...} (plus "exit_ts" with `with_exit`), or None while it is still
    open. Unset fields keep the current rules, which are passed in. `entry_on_close`: a buy level above the
    trigger is entered after a candle CLOSES there (the bot looks again before buying, buy_check_s), not
    at first sight."""
    if skip_mayhem and features.get("mayhem"):
        return {"ret": None, "reason": "Mayhem coin: not bought"}
    below = features.get("below_peak_pct")
    if v.max_below_peak_pct is not None and below is not None and below > v.max_below_peak_pct:
        return {"ret": None, "reason": "filtered out"}
    if v.min_frac is not None and frac < v.min_frac:
        return {"ret": None, "reason": "filtered out"}
    if v.skip_hours_utc and datetime.fromtimestamp(ts, tz=timezone.utc).hour in v.skip_hours_utc:
        return {"ret": None, "reason": "filtered out"}
    for key, bound, keep in ([(k, b, lambda x, b: x >= b) for k, b in v.feature_min.items()]
                             + [(k, b, lambda x, b: x <= b) for k, b in v.feature_max.items()]):
        x = features.get(key)
        if x is None:
            if (key.startswith(("tape_", "grad_")) and features.get("tape_tries", 0) < TAPE_TRIES
                    and "tape_n_trades" not in features):
                return None  # the curve tape arrives a minute after the trigger (the model's score right after)
            return {"ret": None, "reason": "no data"}
        if not keep(x, bound):
            return {"ret": None, "reason": "filtered out"}
    if v.max_climb_min is not None:
        first60 = next((c[0] for c in candles if c[0] <= ts and c[4] >= 0.6 * GRAD_PRICE_SOL), None)
        if first60 is not None and (ts - first60) / 60 > v.max_climb_min + 1:  # +1: the candle is a minute long
            return {"ret": None, "reason": "filtered out"}
    entry_ts, entry_px = ts, price_sol
    entry_frac = v.entry_frac if v.entry_frac is not None else default_entry_frac
    if entry_frac is not None and price_sol < entry_frac * GRAD_PRICE_SOL:
        # enter later, as the bot does: at first sight of the level on the curve (the first candle whose high
        # reaches it; mid-minute, filled TOUCH_FILL above the level), unless the coin graduated within
        # seconds of that. Waiting for a candle to CLOSE at the level (before Sept 29) skipped the coins that
        # graduate within the minute, which the bot does buy, and left so few shadow trades that the switch
        # could hardly turn on (research/switch_study.py).
        level = entry_frac * GRAD_PRICE_SOL
        if entry_on_close:
            # the bot looks again before buying: a spike that fell back by then isn't bought. On candles, the
            # open after the first candle that closes at the level (a look up to a minute after first sight)
            k = next((k for k, c in enumerate(candles[:-1]) if c[0] > ts - 60 and c[4] >= level
                      and (graduated_at is None or c[0] + 60 <= graduated_at)), None)
        else:
            k = next((k for k, c in enumerate(candles) if c[0] + 60 > ts and c[2] >= level
                      and (graduated_at is None or c[0] + 30 + TOUCH_REACT_S <= graduated_at)), None)
        if k is None:
            if graduated_at is not None or now >= ts + HOLD_S:
                return {"ret": None, "reason": "never reached the entry level on the curve"}
            return None
        if entry_on_close:
            entry_ts, entry_px = max(ts, candles[k + 1][0]), candles[k + 1][1]
        else:
            entry_ts, entry_px = max(ts, candles[k][0] + 30.0), level * (1 + TOUCH_FILL)
    if v.confirm_pct is not None:
        # buy at the close of the first full minute after the trigger, if the price held up
        nxt = next((c for c in candles if c[0] > ts), None)
        if nxt is None:
            return None if now < ts + 3600 else {"ret": None, "reason": "no trades after the trigger"}
        entry_ts, entry_px = nxt[0], nxt[4]
        if graduated_at is not None and graduated_at < entry_ts + 60:
            return {"ret": None, "reason": "graduated before the confirmation"}
        if entry_px < price_sol * v.confirm_pct / 100:
            return {"ret": None, "reason": "not confirmed"}
    kw = dict(exit_after_s=exit_after_s if v.exit_after_s is None else v.exit_after_s,
              curve_time_stop_s=curve_time_stop_s if v.curve_time_stop_min is None else v.curve_time_stop_min * 60,
              take_pct=v.take_pct, take_after_s=v.take_after_s)
    stops = v.split_stop or (stop_pct if v.stop_pct is None else v.stop_pct,)
    legs = [simulate(entry_ts, entry_px, candles, graduated_at, now, costs, s, **kw) for s in stops]
    if any(leg is None for leg in legs):
        return None
    ret = statistics.mean(leg[1] for leg in legs)
    if len({leg[0] for leg in legs}) > 1:
        ret -= costs.extra_sell_pct  # the two halves were sold separately
    reasons = list(dict.fromkeys(leg[2] for leg in legs))
    # graduated while this variant held it (the rule's own flag is for the rule's hold; outside review, Oct 16)
    out = {"ret": round(ret, 3), "reason": " / ".join(reasons),
           "grad": graduated_at is not None and graduated_at <= max(leg[0] for leg in legs)}
    if with_exit:
        out.update(exit_ts=max(leg[0] for leg in legs), entry_ts=entry_ts, entry_px=entry_px)
    return out


# the bot's decisions for a coin its own look couldn't buy (B.1, Oct 20): it graduated in the wait, the look found it
# back under or past the range, or the bot never saw it at the buy level; the replay can still buy these on candles
CANT_BUY = ("graduated during", "graduated before", "never reached", "back under", "past ", "no look in range")
# Fifth outside review, Part A (Oct 21): every recorded decision in one of five classes, from explicit lists, so a
# decision nobody listed is UNKNOWN and never counts as buyable. LOOK: the look couldn't buy it (CANT_BUY). ACCOUNT:
# the look passed and only paper's own state refused it (its slots, size, switch, pauses, halts, a simulated order
# failure). RULE: today's rule refuses it after the look (creator fee, Mayhem, an unsafe mint, the skips...). UNKNOWN:
# no decision, a watch a restart cut short, or a string not listed here.
ACCOUNT_DECISIONS = ("slots full", "size too small", "exposure limit", "edge too small", "switch warming up",
                     "switch off", "not ready for real money", "paused", "kill switch", "daily loss limit", "cooldown",
                     "order failed", "no SOL price")
RULE_DECISIONS = ("creator fee too high", "unsafe mint", "Mayhem coin", "blacklisted", "already holding it",
                  "no on-chain price at the buy", "small-buy climb", "skipped hour", "slow market",
                  "pump.fun's boost buyback")
# Sixth outside review, finding 1 (Oct 21): the engine now runs the rule's own checks (the fresh on-chain curve read,
# the mint) before the account's, and records whether they ran ("rule_check": "pass", or "unchecked" when the curve
# couldn't be read and paper went on with the list's price). An account refusal then means the rule passed in full;
# a bought or refused coin whose rule check is "unchecked" is unresolved and doesn't count. 2: that check.
# 3 (seventh review, Oct 21): "no look in range" (seen at the level, no look in range before the wait ran out) is
# LOOK; the certification counts only trades whose rule check is recorded "pass" (bot_would_buy's strict reading)
DECISION_CLASSES_VERSION = 3   # change it with the lists above: the certification's fingerprint reads it
# the read-once records of the two pending skip tests, next to the journal: until each holds its verdict, the report
# shows that test's coins as counts only (fifth outside review, Part A, finding 2)
NIGHT_RECORD, PACE_RECORD = ("night_test_verdict.json", "night"), ("pace_week_verdict.json", "P_confirm")
# Ideas #344's registered 2-vs-3 slot replay (research/slot_test.py): its window's results stay hidden until it reads
SLOT_RECORD = ("slot_test_verdict.json", "slots")
SLOT_WINDOW_START = datetime(2026, 10, 23, tzinfo=timezone.utc).timestamp()
# Ideas #347's registered entry-level test (research/entry_level_test.py): the bot's 85% against these two shadow
# variants, as registered. Their rows in the report's variant table stay hidden until it reads. A trigger recorded while
# the bot records both is stamped LEVELS_KEY: the test's window starts at the first UTC midnight after the first one
# (the variants' own results can't mark it: a variant the bot didn't have is replayed on the last 14 days of triggers)
ENTRY_RECORD = ("entry_level_test_verdict.json", "entry_level")
ENTRY_TEST_LEVELS = {"buy at 87.5%": 0.875, "buy at 90%": 0.9}
LEVELS_KEY, LEVELS_VERSION = "levels_v", 1


def records_entry_test(cfg) -> bool:
    """The bot records research/entry_level_test.py's two alternatives as registered: plain entry levels (Ideas #347)."""
    v = cfg.shadow_variants
    return all(n in v and v[n] == ShadowVariant(entry_frac=f) for n, f in ENTRY_TEST_LEVELS.items())


def level_result(r: dict, g: float | None) -> dict:
    """An entry-level variant's result as kept (Ideas #347): the replay's result plus where and when it bought, so a test
    can leave out a buy the bot's own look couldn't have made. entry_frac: the buy price over the graduation price;
    to_grad_s: graduation minus the buy (None: the coin hadn't graduated when it was settled)."""
    out = {k: r[k] for k in ("ret", "reason", "grad") if k in r}
    if r.get("ret") is not None and "entry_ts" in r:
        out["entry_frac"] = round(r["entry_px"] / GRAD_PRICE_SOL, 4)
        out["to_grad_s"] = round(g - r["entry_ts"], 1) if g is not None else None
    return out


def slot_end(t, hold_s: float | None = None, hybrid_s: float | None = None, key: str = "") -> float | None:
    """When the bot frees the slot a closed buy held, or None while it's open (the twelfth review, Oct 26: the shadow
    book's exit time isn't always it). A never-graduate is held to the curve time stop `hold_s` (BOOST has no stop),
    though the replay ends one whose coin stopped trading at its last candle, up to ~110 min early (144 of F's 208
    never-graduates). A graduate the hybrid sold (its policy result under today's exits, `key`) goes at g + `hybrid_s`,
    not at the fixed sale's time. Otherwise its sale."""
    if not t.closed or not t.exit_ts:
        return None
    if t.graduated_at is None:
        return max(t.exit_ts, (t.entry_ts or t.ts) + hold_s) if hold_s else t.exit_ts
    if hybrid_s and key and t.policy_key == key and (t.policy_reason or "").startswith("hybrid exit"):
        return min(t.exit_ts, t.graduated_at + hybrid_s + TICK_DELAY_S)
    return t.exit_ts


def slot_replay(trades: list, slots: int | None, now: float, hold_s: float | None = None,
                hybrid_s: float | None = None, key: str = "") -> list:
    """The trades `slots` BOOST slots take, in entry order (Ideas #344): each holds its slot from its entry until the
    bot frees it (slot_end; to `now` while it's open); one that arrives with every slot held is skipped. None: no
    limit."""
    held: list[float] = []
    taken = []
    for t in sorted(trades, key=lambda t: t.entry_ts or t.ts):
        at = t.entry_ts or t.ts
        held = [end for end in held if end > at]
        if slots is None or len(held) < slots:
            held.append(slot_end(t, hold_s, hybrid_s, key) or now)
            taken.append(t)
    return taken


def decision_class(decision: str | None) -> str:
    """"bought", "account", "look", "rule" or "unknown" (see ACCOUNT_DECISIONS)."""
    d = decision or ""
    if not d or d.startswith("waiting for"):
        return "unknown"
    if d.startswith("bought"):
        return "bought"
    if d.startswith(CANT_BUY):
        return "look"
    if d.startswith(ACCOUNT_DECISIONS):
        return "account"
    if d.startswith(RULE_DECISIONS):
        return "rule"
    return "unknown"


def _agent_buys(rows: list[list], g: float) -> list[float]:
    """The BOOST buyback agent's buy times after the graduation `g` in trades_between's rows ([ts, wallet, is_buy, sol,
    ...]): a wallet with 5+ trades, all buys of 0.1-1.5 SOL, 80% of them 8-16 s apart, the first within 20 s of g
    (research/flow_study.pool_of's rule, loosened for quotes whose SOL value moves: research/quote_coin_study.agent_of).
    [] when there is none."""
    by: dict[str, list] = {}
    for r in rows:
        if r[0] >= g:
            by.setdefault(r[1], []).append(r)
    for v in by.values():
        if len(v) < 5 or not all(r[2] and 0.1 <= r[3] <= 1.5 for r in v) or v[0][0] - g > 20:
            continue
        gaps = [b[0] - a[0] for a, b in zip(v, v[1:])]
        if sum(8 <= x <= 16 for x in gaps) >= 0.8 * len(gaps):
            return [round(r[0], 1) for r in v]
    return []


def _agent_buys_causal(rows: list[list], g: float) -> list[float]:
    """The agent's buys as a scorer could know them (seventh review, finding 6): a buy counts once its wallet's trades
    up to and including it (3+, from within 20 s of g) are all buys of 0.1-1.5 SOL with 80% of the gaps 8-16 s.
    Unlike _agent_buys, nothing after the buy decides it."""
    by: dict[str, list] = {}
    out = []
    for r in sorted((r for r in rows if r[0] >= g), key=lambda r: r[0]):
        v = by.setdefault(r[1], [])
        v.append(r)
        if len(v) < 3 or v[0][0] - g > 20 or not all(x[2] and 0.1 <= x[3] <= 1.5 for x in v):
            continue
        gaps = [b[0] - a[0] for a, b in zip(v, v[1:])]
        if sum(8 <= x <= 16 for x in gaps) >= 0.8 * len(gaps):
            out.append(round(r[0], 1))
    return out


async def _raw_trades(api, mint: str, a: float, z: float, pages: int = 10) -> dict:
    """Every trade from `a` to `z` as pump.fun reports it: [slot, place in the slot, ts, buy?, SOL, tokens, marginal
    price, fill price (SOL), program, wallet, transaction], in slot order; and whether the pages reached `a`."""
    from ..execution.sandwich import parse_slot_index

    cursor, rows, reached, skipped = f"9999999999999999999999-{int(z * 1000)}", [], False, 0
    for _ in range(pages):
        d = await api.get(f"/v2/coins/{mint}/trades", params={"limit": 100, "cursor": cursor})
        page = d["trades"] if isinstance(d, dict) and isinstance(d.get("trades"), list) else []
        for x in page:
            try:
                ts = datetime.fromisoformat(x["timestamp"].replace("Z", "+00:00")).timestamp()
                slot, idx = parse_slot_index(x["slotIndexId"])
                if not x.get("tx") or not float(x.get("priceSol") or 0):   # no identity or no price: not readable
                    raise ValueError("no transaction or price")
                rows.append([slot, idx, ts, x.get("type") == "buy",
                             float(x["amountSol"]), float(x["baseAmount"]), float(x["priceSol"]),
                             float(x.get("fillPriceSol") or 0), x.get("program"), x.get("userAddress"), x["tx"]])
            except (KeyError, TypeError, ValueError, AttributeError):
                skipped += 1
                continue
        nxt = (d or {}).get("pagination") or {}
        if not page or not nxt.get("hasMore") or (rows and rows[-1][2] < a):
            # covered: pump.fun answered with its trades list, and the pages reached `a` (eighth review: an empty
            # non-answer counted, and so did a page with trades it couldn't read)
            reached = isinstance(d, dict) and isinstance(d.get("trades"), list)
            break
        cursor = nxt["nextCursor"]
    keep = sorted((r for r in rows if a <= r[2] <= z), key=lambda r: (r[0] or 0, r[1] or 0, r[2]))
    return {"from": round(a, 1), "to": round(z, 1), "covered": reached and not skipped, "skipped": skipped,
            "trades": keep}


def dpath_held(features: dict) -> float:
    """The last moment a position could have been held from (eighth review: a slot wait can buy long after the first
    pass): the bot's own buy (its order's send time; ninth review: entry_ts is the replay's), else the last pass."""
    return features.get("buy_submitted_at") or float(features["rule_passes"][-1])


def dpath_last(features: dict) -> float:
    return max([float(x) for x in features["rule_passes"]] + [dpath_held(features)])


def dpath_due(features: dict, now: float, stop: float = 7200.0) -> bool:
    """A decision path is due: the rule passed the coin, this version hasn't kept its record, its tries aren't spent
    and its longest possible hold is over."""
    return bool(features.get("rule_passes")
                and features.get("decision_path", 0) < DECISION_PATH_VERSION
                and features.get(f"decision_path_tries_v{DECISION_PATH_VERSION}", 0) < TAPE_TRIES
                and now >= dpath_last(features) + stop + DECISION_STOP_MARGIN_S + DECISION_GRAD_S + 120)


def chain_windows(d: float, last: float, stop: float, g: float | None) -> dict[str, tuple[float, float]]:
    """A decision path's windows read from the chain (v4): the entry from DECISION_LEAD_S before the first pass, on
    the curve to the graduation (DECISION_ENTRY_S past the last pass at most; into the pool's first CHAIN_ENTRY_TAIL_S
    for a pass that close to it), the pool around the hybrid's call and around the sale, and the time stop's on the
    curve as before."""
    entry_to = last + DECISION_ENTRY_S
    if g is not None and g < entry_to:
        entry_to = max(g, last + CHAIN_ENTRY_TAIL_S)
    w = {"entry": (d - DECISION_LEAD_S, entry_to)}
    if g is not None and g <= last + stop + DECISION_STOP_MARGIN_S:
        w["graduation"] = (g + CHAIN_GRAD_WINDOW[0], g + CHAIN_GRAD_WINDOW[1])
        w["sale"] = (g + CHAIN_SALE_WINDOW[0], g + CHAIN_SALE_WINDOW[1])
    if g is None or g > d + stop - DECISION_STOP_MARGIN_S:
        w["stop"] = (d + stop - 120.0, last + stop + DECISION_STOP_MARGIN_S)
    return w


def chain_raw(held: float, stop: float, windows: dict[str, tuple[float, float]]) -> dict[str, tuple[str, float, float]]:
    """The raw windows around each exit moment (DECISION_RAW's) inside the chain's windows, as (the window read,
    from, to): taken from the same reads, so they cost nothing more."""
    out = {}
    a, z = windows["entry"]
    out["entry"] = ("entry", max(a, held - 10.0), min(z, held + 60.0))
    if "graduation" in windows:
        out["hybrid"] = ("graduation", *windows["graduation"])
        out["sale"] = ("sale", *windows["sale"])
    if "stop" in windows:
        s = held + stop
        out["stop"] = ("stop", s - 30.0, s + 90.0)
    return out


def _chain_window(sp, d: float, a: float, z: float) -> dict:
    """One window of a decision path from a chain read (data/chain_paths.Span): each second's last price after a
    trade (x the graduation price, seconds from the decision), the price standing at its start, coverage."""
    per_s: dict[int, float] = {}
    for r in sp.rows:   # slot order: the last trade of each second stands
        if a <= r[2] <= z and r[6] > 0:
            per_s[math.floor(r[2] - d)] = r[6] / GRAD_PRICE_SOL
    b = sp.before
    return {"from": round(a, 1), "to": round(z, 1), "covered": bool(sp.covered), "trades": len(sp.rows),
            "open": [round(b[2] - d, 1), float(f"{b[6] / GRAD_PRICE_SOL:.5g}")] if b is not None else None,
            "path": [[k, float(f"{v:.5g}")] for k, v in sorted(per_s.items())],
            **({"capped": True} if sp.capped else {}), **({"skipped": sp.skipped} if sp.skipped else {}),
            **({"mismatched": sp.mismatched} if sp.mismatched else {})}


def bot_would_buy(t, strict: bool = False) -> bool:
    """Today's rule buys this coin with a free account (Oct 21, Ideas #336): it bought it, or only paper's own state
    refused it after the look, and the rule's own checks ran on-chain (sixth review, finding 1). The report reads a
    trade recorded before that check existed by its class alone; the certification (`strict`, seventh review,
    finding 1) only counts one whose check is recorded "pass"."""
    rc = (t.features or {}).get("rule_check")
    return decision_class(t.decision) in ("bought", "account") and (rc == "pass" or (rc is None and not strict))


_SOURCES = (("pumpswap-api", "swap-api"), ("geckoterminal", "GeckoTerminal"), ("rpc", "the chain"))


def budget_skip(exc: BaseException) -> str | None:
    """Nov 29: a lookup GeckoTerminal's budget didn't send (our own pacing, nothing asked): for the rescue's clock only
    (ShadowBook._lookup_failed), never counted as a failure by the stuck-lookups alarm."""
    from ..data.gecko_shadow import BUDGET_SKIP
    from ..utils.gt_budget import GtBusy

    return BUDGET_SKIP if isinstance(exc, GtBusy) and exc.kind == "budget" else None


def lookup_failure(exc: BaseException) -> str | None:
    """Nov 23: what a shadow lookup's exception says, in words: None for a scheduled skip (not due yet, queued for the
    chain, given up, our own GeckoTerminal budget's turn), else what failed ("GeckoTerminal refusing (429)",
    "swap-api gone (410)", "GeckoTerminal HTTP 404", ...). Counts and kinds only."""
    from ..data.gecko_shadow import NotDue
    from ..utils.gt_budget import GtBusy

    if isinstance(exc, GtBusy):
        return "GeckoTerminal refusing (429)" if exc.kind == "backoff" else None
    if isinstance(exc, NotDue):
        return None
    text = str(exc)
    who = next((w for prefix, w in _SOURCES if text.startswith(prefix)), type(exc).__name__)
    status = getattr(exc, "status", None)
    if status == 429:
        return f"{who} refusing (429)"
    if status == 410:
        return f"{who} gone (410)"
    if status:
        return f"{who} HTTP {status}"
    if "failed after retries" in text:
        return f"{who} not answering (timeouts)"
    return f"{who} {type(exc).__name__}" if who != type(exc).__name__ else who


SMALL_BUYS_SOL = 0.5     # coin types at the buy (Ideas #198): the climb's average buy below this
ONE_WALLET_PCT = 40.0    # ...or one wallet did more than this share of the climb's buying
ONE_BUY_LAUNCH_SOL = 20.0   # ...or it got most of the way in a single buy this big (often the launch itself)


def climb_features(trades: list[list]) -> dict:
    """How a coin climbed from 75% to 85% of the graduation price (Ideas #198), from its curve trades up to the
    moment the bot first saw it at 85%, oldest first ([ts, wallet, is_buy, sol, tokens, ...]). The climb is the
    stretch from the last trade under 75% to the first at 85%+ after it. On the Jul-Sep climbs (per trade, three
    periods) coins pushed there by small buys (average under 0.5 SOL) or mostly by one wallet (over 40% of the
    buying) did worse and graduated less often in every period (research/coin_types_study.py); recorded so our
    own trades can confirm or kill that before any rule uses it."""
    fr = [(x, x[3] / x[4] / GRAD_PRICE_SOL) for x in trades if len(x) >= 5 and x[4] > 0]
    below = [i for i, (_, f) in enumerate(fr) if f < 0.75]
    start = below[-1] + 1 if below else 0
    i85 = next((i for i in range(start, len(fr)) if fr[i][1] >= 0.85), None)
    if i85 is None:
        return {}
    stretch = [x for x, _ in fr[start:i85 + 1]]
    buys = [x for x in stretch if x[2]]
    by_wallet: dict[str, float] = {}
    per_second: dict[float, set] = {}
    for x in buys:
        by_wallet[x[1]] = by_wallet.get(x[1], 0.0) + x[3]
        per_second.setdefault(x[0], set()).add(x[1])
    total = sum(by_wallet.values())
    vol = sum(x[3] for x in stretch)
    out = {"climb_seen": bool(below), "climb_buyers": len(by_wallet),
           "climb_avg_buy": round(total / len(buys), 4) if buys else 0.0,
           "climb_top1_pct": round(max(by_wallet.values()) / total * 100, 1) if total else 100.0,
           "climb_sell_pct": round(sum(x[3] for x in stretch if not x[2]) / vol * 100, 1) if vol else 0.0,
           "climb_bundle": max((len(v) for v in per_second.values()), default=0)}
    if below:
        out["climb_s"] = round(fr[i85][0][0] - fr[below[-1]][0][0], 1)
        # the trade the climb starts from: a huge one is usually a launch bought straight to ~90% in one go
        out["climb_start_sol"] = round(fr[below[-1]][0][3], 3)
    out["climb_type"] = coin_type(out)
    return out


def coin_type(f: dict) -> str:
    """The coin types the report groups BOOST buys by (Ideas #198)."""
    if "climb_avg_buy" not in f:
        return "unknown"
    if f.get("climb_start_sol", 0.0) >= ONE_BUY_LAUNCH_SOL:
        return "one-buy launch"
    if f["climb_avg_buy"] < SMALL_BUYS_SOL:
        return "small buys"
    if f.get("climb_top1_pct", 0.0) > ONE_WALLET_PCT:
        return "one wallet"
    return "the rest"


def feature_report(trades: list[ShadowTrade], min_trades: int = 60) -> list[str]:
    """Which recorded trigger features separate good shadow trades from bad (Ideas #80/#81/#107/#108/#172)?

    For each numeric or yes/no feature: the low and high thirds (or yes vs no), in the earlier and the later
    half of the closed trades. A feature is only called consistent when high-minus-low has the same sign in
    both halves and is more than two standard errors from zero in each. With dozens of features, expect
    one or two false "consistent" calls by luck; a real one keeps holding as the data grows."""
    rows = sorted((t for t in trades if t.closed and t.ret_pct is not None), key=lambda t: t.ts)
    if len(rows) < min_trades:
        return [f"{len(rows)} closed shadow trades; the feature report needs {min_trades}+."]
    half = len(rows) // 2
    parts = (rows[:half], rows[half:])
    keys = sorted({k for t in rows for k, v in t.features.items()
                   if isinstance(v, (int, float, bool)) and k not in ("hour", "tape_tries", "launch_gap_1h_s")})
    results = []
    for key in keys:
        vals = [t.features.get(key) for t in rows if isinstance(t.features.get(key), (int, float, bool))]
        if len(vals) < min_trades:
            continue
        if all(isinstance(v, bool) for v in vals):
            lo_sel, hi_sel, label = (lambda v: v is False), (lambda v: v is True), "yes vs no"
        else:
            s = sorted(float(v) for v in vals)
            a, b = s[len(s) // 3], s[2 * len(s) // 3]
            if a == b:
                continue
            lo_sel, hi_sel, label = (lambda v, a=a: v < a), (lambda v, b=b: v >= b), f"<{a:.3g} vs >={b:.3g}"
        diffs, grads = [], []
        for part in parts:
            has = [t for t in part if isinstance(t.features.get(key), (int, float, bool))]
            lo = [t for t in has if lo_sel(t.features[key])]
            hi = [t for t in has if hi_sel(t.features[key])]
            if len(lo) < 5 or len(hi) < 5:
                break
            lr, hr = [t.ret_pct for t in lo], [t.ret_pct for t in hi]
            se = (statistics.variance(lr) / len(lr) + statistics.variance(hr) / len(hr)) ** 0.5
            diffs.append((statistics.mean(hr) - statistics.mean(lr), se, len(lo), len(hi)))
            # graduation is yes/no: far less noisy than returns, and it is what decides a BOOST trade
            gl = sum(t.graduated_at is not None for t in lo) / len(lo)
            gh = sum(t.graduated_at is not None for t in hi) / len(hi)
            gse = (gl * (1 - gl) / len(lo) + gh * (1 - gh) / len(hi)) ** 0.5 or 1e-9
            grads.append((gh - gl, gse, gl, gh))
        if len(diffs) < 2:
            continue
        ret_ok = (diffs[0][0] > 0) == (diffs[1][0] > 0) and all(abs(d) > 2 * se for d, se, _, _ in diffs)
        grad_ok = (grads[0][0] > 0) == (grads[1][0] > 0) and all(abs(d) > 2 * se for d, se, _, _ in grads)
        strength = min(abs(d) / se for d, se, _, _ in grads)
        results.append((ret_ok or grad_ok, ret_ok, grad_ok, strength, key, label, diffs, grads))
    results.sort(key=lambda r: (not r[0], -r[3]))
    out = [f"Trigger features on {len(rows)} closed shadow trades, low vs high third (or no vs yes), in the earlier "
           f"half | the later half:"]
    for _, ret_ok, grad_ok, _, key, label, diffs, grads in results:
        tag = ("CONSISTENT " if ret_ok and grad_ok else "graduation " if grad_ok else "return     " if ret_ok
               else "           ")
        gcells = " | ".join(f"{gl:.0%}->{gh:.0%}" for _, _, gl, gh in grads)
        rcells = " | ".join(f"{d:+.0f} pts ±{2 * se:.0f}" for d, se, _, _ in diffs)
        out.append(f"  {tag}{key:28} {label:22} graduated {gcells}   return {rcells}")
    if not any(r[0] for r in results):
        out.append("  Nothing consistent yet: no feature separates good triggers from bad in both halves.")
    return out


def switch_on(rows: list[tuple[float, float | None, float | None]], window_s: float, min_trades: int,
              bar_pct: float) -> list[bool]:
    """For (trigger time, exit time, return %) rows sorted by trigger time: would the shadow switch have
    been on at each trigger? Only trades that closed in the window before it count (no look-ahead)."""
    out = []
    for ts, _, _ in rows:
        recent = [r for t2, ex, r in rows if r is not None and ex is not None and ts - window_s <= ex < ts]
        out.append(len(recent) >= min_trades and statistics.mean(recent) > bar_pct)
    return out


def backtest_lines(trades: list[ShadowTrade], saved: dict[str, dict], rules: ShadowVariant, label: str,
                   costs: SideCosts, stop_pct: float, exit_after_s: float, curve_time_stop_s: float | None,
                   window_h: float = 24.0, min_trades: int = 20, bar_pct: float = 5.0,
                   base_entry_frac: float | None = None, skip_mayhem: bool = False,
                   entry_on_close: bool = False) -> list[str]:
    """`memebot backtest-boost` (#138): the recorded triggers replayed under the current rules and under
    `rules`, from the candles the shadow book kept, with and without the shadow switch. Triggers recorded
    below `base_entry_frac` (the current trigger level) are entered when the price first reached it."""
    todo = sorted((t for t in trades if t.mint in saved), key=lambda t: t.ts)
    if not todo:
        return ["No shadow trades with saved candles yet (they are kept once a trade and its variants settle; "
                "--fetch downloads the missing ones)."]
    inf = float("inf")

    def run(v: ShadowVariant) -> list[tuple[float, float | None, float | None]]:
        rows = []
        for t in todo:
            d = saved[t.mint]
            r = replay_variant(t.ts, t.price_sol, t.frac, t.features, v, [tuple(c) for c in d["candles"]], d.get("g"),
                               inf, costs, stop_pct, exit_after_s, curve_time_stop_s, with_exit=True,
                               default_entry_frac=base_entry_frac,   # rules without their own level buy there too
                               skip_mayhem=skip_mayhem, entry_on_close=entry_on_close)
            rows.append((t.ts, r and r.get("exit_ts"), r and r["ret"]))
        return rows

    base, mine = run(ShadowVariant()), run(rules)
    day = lambda ts: datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%b %d")  # noqa: E731
    out = [f"BOOST backtest on our own shadow data: {len(todo)} triggers, {day(todo[0].ts)} to {day(todo[-1].ts)}",
           f"  {'':22}{'trades':>7}{'avg':>8}{'win':>6}{'sum':>9}   with the switch (+{bar_pct:g}%, "
           f"{window_h:g} h, {min_trades}+)"]
    for name, rows in (("current rules", base), (label, mine)):
        rets = [r for _, _, r in rows if r is not None]
        on = switch_on(rows, window_h * 3600, min_trades, bar_pct)
        sw = [r for (_, _, r), o in zip(rows, on) if o and r is not None]
        line = f"  {name[:22]:22}{len(rets):7d}"
        line += (f"{statistics.mean(rets):+7.1f}%{sum(x > 0 for x in rets) / len(rets):6.0%}{sum(rets):+8.0f}%"
                 if rets else f"{'-':>8}{'-':>6}{'-':>9}")
        line += (f"   {len(sw)} traded, avg {statistics.mean(sw):+.1f}%, sum {sum(sw):+.0f}%" if sw
                 else "   the switch never turned on")
        out.append(line)
    diffs = [(m or 0.0) - (b or 0.0) for (_, _, b), (_, _, m) in zip(base, mine)]
    if len(diffs) > 1:
        noise = 2 * statistics.stdev(diffs) / len(diffs) ** 0.5
        verdict = ("better, beyond the noise" if statistics.mean(diffs) > noise else
                   "worse, beyond the noise" if statistics.mean(diffs) < -noise else "within the noise")
        out.append(f"  difference: {statistics.mean(diffs):+.1f} points a trigger (noise ±{noise:.1f}): {verdict}")
    weeks: dict[str, list[tuple[float, float]]] = {}
    for t, (_, _, b), (_, _, m) in zip(todo, base, mine):
        wk = datetime.fromtimestamp(t.ts, tz=timezone.utc).strftime("%G week %V")
        weeks.setdefault(wk, []).append((b or 0.0, m or 0.0))
    if len(weeks) > 1:
        out.append("  by week (avg a trigger, current -> yours): " + ", ".join(
            f"{wk[-2:]}: {statistics.mean(b for b, _ in xs):+.0f}% -> {statistics.mean(m for _, m in xs):+.0f}% "
            f"({len(xs)})" for wk, xs in sorted(weeks.items())))
    out.append("  A rule that only wins on a few weeks, or by less than the noise, is luck: keep the current one.")
    return out


@dataclass
class ShadowTrade:
    mint: str
    symbol: str
    ts: float
    price_sol: float
    frac: float
    created_at: float | None
    traded: bool = False
    exit_ts: float | None = None
    ret_pct: float | None = None
    reason: str | None = None
    checks: int = 0
    graduated_at: float | None = None
    features: dict = field(default_factory=dict)
    variants: dict = field(default_factory=dict)  # rule-set name -> {"ret": %, or None for no trade, "reason"}
    fill_model: int = 0                 # the replay rules that scored it (FILL_MODEL)
    decision: str = ""                  # "bought", or why the bot didn't buy it (#154)
    no_entry: bool = False              # the buy rule never bought it (e.g. it never reached buy_frac)
    entry_ts: float | None = None       # when the buy rule bought (None: at the trigger)
    entry_price: float | None = None

    @property
    def done(self) -> bool:
        """Resolved: a result under the buy rule, or known that the rule never bought it."""
        return self.ret_pct is not None or self.no_entry
    tick_ret_pct: float | None = None   # the same trade replayed on every trade's price (#136)
    tick_reason: str | None = None
    path_tries: int = 0
    late_tries: int = 0                 # lookups of a long trade's exit on the curve's own trades (finding 5)
    # the same trigger bought at first touch of the buy level ({"ret", "entry_ts", "entry_px", "exit_ts"},
    # {"ret": None} if it never got there): the entry rules' common reference (#191) while the buy rule
    # itself enters on a candle close
    touch: dict = field(default_factory=dict)
    # the same trade under the exits the bot trades when they differ from the fixed sale above (the 30 s hybrid; outside
    # review, finding 1, Oct 15): `policy_key` names the exits that scored it, `policy_src` "ticks" or "candles"
    policy_ret_pct: float | None = None
    policy_reason: str | None = None
    policy_key: str = ""
    policy_src: str = ""

    def reference(self) -> dict | None:
        """The trade the entry rules are compared on (#191): the first-touch replay, else the shadow trade."""
        if self.touch.get("ret") is not None:
            return self.touch
        if self.ret_pct is not None:
            return {"ret": self.ret_pct, "entry_ts": self.entry_ts or self.ts,
                    "entry_px": self.entry_price or self.price_sol, "exit_ts": self.exit_ts}
        return None

    @property
    def closed(self) -> bool:
        return self.ret_pct is not None


ENTRY_RULES = ("first sight", "first sight in 1 s", "look again at +15 s", "minute close")


def runner_exit(candles: list[list], graduated_at: float, entry_px: float, sale_s: float = 300.0,
                min_mult: float = RUNNER_MIN_MULT, trail: float = RUNNER_TRAIL, lag_s: float = RUNNER_LAG_S,
                until_s: float = RUNNER_UNTIL_S) -> tuple[float, float | None] | None:
    """(price at the sale / our buy, the same for "let it run", or None when it wasn't a winner at the sale), from
    1-second closes [[t, close], ...]. None overall when the candles don't cover the sale."""
    ts = [c[0] for c in candles]

    def at(t: float) -> float | None:
        i = bisect.bisect_right(ts, t) - 1
        return candles[i][1] if i >= 0 else None
    sale = at(graduated_at + sale_s)
    if not sale or not entry_px:
        return None
    m0 = sale / entry_px
    if m0 < min_mult:
        return m0, None
    peak = m0
    for t, px in candles:
        if t <= graduated_at + sale_s:
            continue
        if t > graduated_at + until_s:
            break
        x = px / entry_px
        peak = max(peak, x)
        if x <= (1 - trail) * peak:
            fill = at(t + lag_s)
            return m0, (fill or px) / entry_px
    last = at(graduated_at + until_s)
    return m0, (last / entry_px) if last else m0


def entry_rules_on_path(path: list[list], t0: float, graduated_at: float | None, entry_ts: float,
                        entry_price: float, ret_pct: float, fixed_pct: float = 0.0, level: float = 0.85,
                        cap: float = 0.97, exit_ts: float | None = None) -> dict[str, float | None] | None:
    """Ideas #191: the entry rules of research/entry_rules_study.py replayed on one of our own shadow trades.
    `path` is the stored price path ([seconds after t0, price in SOL], one a second). Each rule decides from the
    first second at `level`+ (before graduation): at once ("first sight"), 15 s later and then once a minute
    ("look again"), or at the end of the first clock minute that closes there ("minute close"). A buy fills
    ENTRY_REACT_S after the decision, and every rule sells like the shadow trade did, so its return is the
    shadow's scaled by the entry price: {rule: net % or None if it never buys}. None if the path doesn't
    show the first touch (it starts at the level already, or never gets there)."""
    # a trade in second T (rows hold floor(T - t0)) is known from T+1 (fourth review, Oct 20: read at its own second)
    pts = sorted((math.ceil(t0) + s + 1, p / GRAD_PRICE_SOL) for s, p in path)
    if not pts or not entry_price or ret_pct is None:
        return None
    times = [t for t, _ in pts]
    end = graduated_at if graduated_at is not None else float("inf")
    if exit_ts is not None:
        end = min(end, exit_ts)   # a buy after the reference trade sold has no exit to compare on

    def at(x: float) -> float:
        return pts[max(0, bisect.bisect_right(times, x) - 1)][1]

    first = next((t for t, f in pts if f >= level and t < end), None)
    if first is None or pts[0][1] >= level or first > entry_ts + EARLY_PATH_S:
        return None
    k = 1 + ret_pct / 100 + fixed_pct / 100      # proportional costs scale with the entry price

    def ret(decided: float, react: float = ENTRY_REACT_S) -> float | None:
        fill_t = decided + react
        if fill_t >= end or fill_t > times[-1]:
            return None
        f = at(fill_t)
        return None if f > cap + 0.02 else (k * (entry_price / GRAD_PRICE_SOL) / f - 1 - fixed_pct / 100) * 100

    # Ideas #219: most jackpots graduate within seconds of the first touch, before the look; "first sight in 1 s"
    # is what a bot reading every trade as it happens would get
    out: dict[str, float | None] = {"first sight": ret(first), "first sight in 1 s": ret(first, FAST_REACT_S)}
    look = first + 15.0
    out["look again at +15 s"] = None
    while look < end and look <= first + 3600 and look <= times[-1]:
        f = at(look)
        if f >= level:
            out["look again at +15 s"] = ret(look) if f <= cap else None
            break
        look += 60.0
    out["minute close"] = None
    m = (int(first) // 60 + 1) * 60
    while m < end and m <= first + 3600 and m <= times[-1]:
        f = at(m - 0.5)
        if f >= level:
            out["minute close"] = ret(m) if f <= cap else None
            break
        m += 60
    return out


@dataclass
class ShadowStats:
    closed: int
    open: int
    avg_pct: float | None
    win_rate: float | None
    median_pct: float | None = None   # the typical trade: a rare 10x coin can't move it


class ShadowBook:
    """Every BOOST trigger, traded or not, resolved from candles. Kept in the bot's key-value store
    so a restart doesn't reset the on/off switch."""

    def __init__(self, cfg: BoostStrategyConfig, store=None, api=None, costs: CostModel | None = None,
                 sol_price_usd: float = 150.0, stop_pct: float = 30.0, exit_after_s: float = 180.0,
                 curve_time_stop_s: float | None = None, rpc=None, record_api=None, hybrid_at_s: float = 0.0,
                 hybrid_hold_x: float = HYBRID_HOLD_X) -> None:
        self.cfg = cfg
        # the bot's 30 s hybrid (#265), when on: scored as each trade's policy result (policy_once), beside the fixed sale
        self.hybrid_at_s, self.hybrid_hold_x = hybrid_at_s, hybrid_hold_x
        self.rpc = rpc  # SolanaRpc: the largest holders at each trigger
        # PumpSwapApi for curve tapes and price paths (#136/#137): a separate, slower client, so their
        # page-heavy downloads can't rate-limit the lookups that trading depends on
        self._record_api = record_api
        self.stop_pct = stop_pct
        self.exit_after_s = exit_after_s
        self.curve_time_stop_s = curve_time_stop_s
        self.store = store
        self.api = api  # PumpSwapApi
        self.costs = (SideCosts.from_model(costs, cfg.shadow_size_sol, sol_price_usd, cfg.priority_fee_sol)
                      if costs else None)
        self.realistic_costs = SideCosts.realistic(costs, cfg.shadow_size_sol, sol_price_usd) if costs else None
        self._tracer = None   # FunderTracer for entities_at_buy (Ideas #320), made on first use
        self.trades: list[ShadowTrade] = []
        self._grad: dict[str, float] = {}
        self._retry_at: dict[str, float] = {}   # "tape:mint" / "path:mint" -> earliest retry after a failure
        # Nov 6: the tape and the crowd at the buy from the chain while pump.fun's list refuses (data/chain_tape.py);
        # set by cli.boost_book's caller with a private RPC
        self.tape_chain = None
        self.path_chain = None   # Nov 21: the decision paths from the chain (data/chain_paths.ChainPaths), likewise
        # Nov 21: told of each decision path kept, with the reads it made (strategy/recorders.py, the agent's last buy);
        # it reads nothing back, and a failure is its own (_tell_path)
        self.path_listener = None
        self._policy_tries: dict[tuple[str, str], int] = {}   # (mint, policy key) -> passes that couldn't score it
        self._next_check: dict[str, float] = {}  # mint -> next lookup of a slow open trade (SLOW_CHECK_EVERY_S)
        self.last_resolved_at: float | None = None   # last successful candle lookup (caller's clock)
        # Nov 23: each lookup's outcome ("ok", "skip" or what failed), the last few hours, for the stuck alarm
        self._lookups_seen: deque = deque(maxlen=20_000)
        self.model = None                            # GradModel: scores each trigger once its tape is in
        self._model_retry_at = 0.0
        # a reader (boost_book without an api: the report, live-check) keeps all_trades' parse of the store while the
        # journal is unchanged; the bot doesn't (it writes every minute, and the copy would only hold memory)
        self.history_cache = False
        self._history: tuple | None = None
        if store is not None:
            from ..analysis.grad_model import GradModel

            self.model = GradModel.from_dict(store.kv_get(MODEL_KEY))
            old = store.kv_get(STORE_KEY)
            if old:  # move shadow trades kept in the key-value store into their own table
                store.shadow_upsert(old)
                store.kv_set(STORE_KEY, None)
            for d in store.shadow_load(time.time() - KEEP_S):
                try:
                    self.trades.append(ShadowTrade(**d))
                except TypeError:
                    continue

    def _persist(self, trades: list[ShadowTrade]) -> None:
        if self.store is not None and trades:
            self.store.shadow_upsert([asdict(t) for t in trades])

    def save(self, now: float | None = None) -> None:
        """Drop trades older than KEEP_S from memory (the store keeps them)."""
        now = now or time.time()
        self.trades = [t for t in self.trades if now - t.ts <= KEEP_S]

    def seen(self) -> dict[str, float]:
        """mint -> trigger time, for the scanner after a restart."""
        return {t.mint: t.ts for t in self.trades}

    def record(self, trig: BoostTrigger, traded: bool) -> ShadowTrade:
        st = ShadowTrade(trig.mint, trig.symbol, trig.ts, trig.price_sol, trig.frac, trig.created_at, traded,
                         features={"below_peak_pct": round(trig.below_peak_pct, 2), **trig.features,
                                   "code_version": code_version()})
        if records_entry_test(self.cfg):   # recorded with the entry-level test's variants (Ideas #347)
            st.features[LEVELS_KEY] = LEVELS_VERSION
        self.trades.append(st)
        try:
            self._persist([st])
        except Exception as exc:
            # the trade stays in memory and is written whole at its next change (its decision, the resolver): a
            # refused write raised out of the scan's trigger loop, and the scanner had marked the scan's other
            # triggers seen, so they were lost for good (the Oct 26 chaos test)
            log.error("shadow trade %s not saved yet: %s", st.symbol, exc)
        self.save(trig.ts)
        return st

    def stats(self, now: float, hours: float | None = None) -> ShadowStats:
        hours = self.cfg.shadow_window_hours if hours is None else hours
        rets = [t.ret_pct for t in self.trades if t.closed and t.exit_ts is not None
                and now - t.exit_ts <= hours * 3600]
        return ShadowStats(len(rets), sum(1 for t in self.trades if not t.done),
                           statistics.mean(rets) if rets else None,
                           sum(r > 0 for r in rets) / len(rets) if rets else None,
                           statistics.median(rets) if rets else None)

    def gate(self, now: float) -> tuple[bool, str]:
        """(may trade, why). `shadow_gate_mode` "graduation" (#222): off while the share of the last
        `shadow_grad_trades` closed shadow trades that graduated is under the fail-fast cut for that many trades
        (fewer than 1 in 10 healthy runs fall below it), so a broken BOOST stops real money while a cold streak
        between jackpots doesn't. "average": the older rule, the last `shadow_window_hours` above the floor."""
        cfg = self.cfg
        if not cfg.shadow_gate:
            return True, "shadow gate off"
        if cfg.shadow_gate_mode == "graduation":
            return self._grad_gate(now)
        s = self.stats(now)
        window = f"last {cfg.shadow_window_hours:.0f} h"
        if s.closed < cfg.shadow_min_trades:
            return False, f"warming up: {s.closed}/{cfg.shadow_min_trades} shadow trades closed in the {window}"
        if s.avg_pct is None or s.avg_pct <= cfg.shadow_min_avg_pct:
            return False, f"shadow trades averaged {s.avg_pct:+.1f}% over the {window} ({s.closed} trades)"
        return True, f"shadow trades averaged {s.avg_pct:+.1f}% over the {window} ({s.closed} trades)"

    def recent_grad_share(self, now: float, n: int) -> tuple[float | None, int]:
        """(share of the last `n` closed shadow trades, as the rule buys them, that graduated, how many there are);
        None while fewer than `n` have closed."""
        rows = sorted((t for t in self.trades if t.closed and t.exit_ts is not None and t.exit_ts <= now
                       and not self.rule_skips(t)), key=lambda t: t.exit_ts)[-n:]
        if len(rows) < n:
            return None, len(rows)
        return sum(t.graduated_at is not None for t in rows) / n, n

    def recent_pool_boosts(self, n: int = 5) -> list[float]:
        """The virtual SOL in the PumpSwap pools of the last `n` held coins that graduated (Ideas #241), oldest
        first."""
        rows = sorted((t for t in self.trades if "pool_virtual_sol" in t.features), key=lambda t: t.ts)
        return [float(t.features["pool_virtual_sol"]) for t in rows[-n:]]

    def _grad_gate(self, now: float) -> tuple[bool, str]:
        n = self.cfg.shadow_grad_trades
        share, have = self.recent_grad_share(now, n)
        if share is None:
            return False, f"warming up: {have}/{n} shadow trades closed"
        cut = (failfast_cuts(n) or (0, FAILFAST_CUTS[0][2]))[1]
        if share < cut:
            return False, (f"only {share:.0%} of the last {n} shadow trades graduated (under {cut:.0%}): the BOOST "
                           f"looks broken")
        return True, f"{share:.0%} of the last {n} shadow trades graduated (off under {cut:.0%})"

    def save_candles(self, t: ShadowTrade, candles: list[tuple], g: float | None) -> None:
        """Keep a settled trade's candles (2 hours from the trigger) for `memebot backtest-boost`."""
        if self.store is None:
            return
        keep = [[c[0]] + [float(f"{x:.6g}") for x in c[1:5]] for c in candles
                if t.ts - 120 <= c[0] <= t.ts + CANDLE_KEEP_S]
        self.store.candles_put(t.mint, t.ts, {"g": g, "candles": keep})

    def _pending_variants(self, t: ShadowTrade) -> list[str]:
        return [n for n in self.cfg.shadow_variants if n not in t.variants]

    def _touch_pending(self, t: ShadowTrade) -> bool:
        return self.cfg.buy_check_s > 0 and self.cfg.buy_frac is not None and not t.touch

    def _tape_pending(self, t: ShadowTrade) -> bool:
        return "tape_n_trades" not in t.features and t.features.get("tape_tries", 0) < TAPE_TRIES

    def _settleable(self, t: ShadowTrade) -> bool:
        """A closed trade has work to do now: re-scoring under new replay rules, or variants to settle
        (not only ones waiting for its curve tape)."""
        if t.fill_model < FILL_MODEL or self._touch_pending(t):
            return True
        pending = self._pending_variants(t)
        if not pending or not self._tape_pending(t):
            return bool(pending)
        return any(not any(k.startswith(("tape_", "grad_")) for k in (*self.cfg.shadow_variants[n].feature_min,
                                                                         *self.cfg.shadow_variants[n].feature_max))
                   for n in pending)

    async def resolve_once(self, now: float, max_checks: int = 20) -> int:
        """Look up open shadow trades that are at least 90 seconds old (slow ones every SLOW_CHECK_EVERY_S), and
        the rule variants not yet settled. Returns how many shadow trades closed (under the current rules)."""
        if self.api is None or self.costs is None:
            return 0
        todo = [t for t in self.trades if now - t.ts >= 90 and (
            not t.done and now >= self._next_check.get(t.mint, 0.0)
            or t.done and now - t.ts <= VARIANT_BACKFILL_S and self._settleable(t))]
        from ..utils.gt_budget import GT_PRIORITY, LOOK, SHADOW, VARIANTS

        self._queue_overdue_looks(now)
        ready = getattr(self.api, "chain_ready", None)
        ready = ready if callable(ready) else (lambda mint: False)
        # open trades first: the switch depends on them; Nov 23: the bot's look buys first among those asked as often
        # (the certification counts them as lost until scored), and first for GeckoTerminal's budget (GT_PRIORITY);
        # Nov 29: an open trade the chain has answered first of all (it needs no request: its answer waited up to an
        # hour behind the fewer-checked trades for the pass that applies it)
        todo.sort(key=lambda t: (t.done, t.done or not ready(t.mint), t.checks, not bot_would_buy(t, strict=True)))
        closed = 0
        # up to CLOSED_CHECKS resolved trades a pass (settling their variants), through the slow client: kept
        # for them even when 20+ trades are open, or they would never settle at a 24/7 trigger rate
        done = [t for t in todo if t.done][:min(CLOSED_CHECKS, max_checks)]
        touched = [t for t in todo if not t.done][:max_checks - len(done)] + done
        for t in touched:
            t.checks += 1
            api = self.record_api if t.done else self.api  # settling variants of a resolved trade can wait
            open_before = not t.done
            prio = GT_PRIORITY.set(VARIANTS if t.done else LOOK if bot_would_buy(t, strict=True) else SHADOW)
            try:
                g = self._grad.get(t.mint, t.graduated_at)
                if g is None:
                    g = await api.graduated_at(t.mint)
                    if g is not None:
                        self._grad[t.mint] = g
                candles = await api.candles(t.mint, *self.candle_window(t, now))
            except Exception as exc:
                log.debug("shadow trade %s: lookup failed: %s", t.symbol, exc)
                self._lookup_failed(api, t, exc, now, open_before)
                continue
            finally:
                GT_PRIORITY.reset(prio)
            self._lookups_seen.append((now, "ok"))
            self.last_resolved_at = now
            if not t.done or t.fill_model < FILL_MODEL:
                was_done = t.done
                # the buy rule: at the trigger, or once the price reached buy_frac
                r = replay_variant(t.ts, t.price_sol, t.frac, t.features, ShadowVariant(), candles, g, now,
                                   self.costs, self.stop_pct, self.exit_after_s, self.curve_time_stop_s,
                                   with_exit=True, default_entry_frac=self.cfg.buy_frac,
                                   skip_mayhem=self.cfg.skip_mayhem, entry_on_close=self.cfg.buy_check_s > 0)
                if r is not None:
                    if was_done:
                        t.variants = {}  # scored under older rules: settle them again too
                        # and replay it second by second again: the old replay used the old entry, and the
                        # readiness gate prefers it to the candle result
                        t.tick_ret_pct = t.tick_reason = None
                        t.path_tries = 0
                        t.policy_key = ""   # and under the bot's exits again (policy_once)
                        t.touch = {}   # the entry rules' reference is re-scored below
                    # graduated while we held it: a coin we sold on the curve (the time stop) that graduated later
                    # is a never-graduate for this trade, however late the bot looked it up (report audit, Oct 11)
                    t.graduated_at = g if g is None or r["ret"] is None or g <= r["exit_ts"] else None
                    t.fill_model = FILL_MODEL
                    src = getattr(api, "last_source", None)   # swap-api or its fallback (Oct 26, round 4)
                    if src:
                        t.features["candle_src"] = src
                    if r["ret"] is None:
                        t.no_entry, t.reason, t.ret_pct, t.exit_ts = True, r["reason"], None, None
                    else:
                        t.no_entry = False
                        t.exit_ts, t.ret_pct, t.reason = r["exit_ts"], r["ret"], r["reason"]
                        t.entry_ts, t.entry_price = r["entry_ts"], r["entry_px"]
                        off = off_high_pct(candles, t.entry_ts, t.entry_price)
                        if off is not None:
                            t.features["off_high_pre_pct"] = off   # the steady line (#262; lookahead fixed Oct 10)
                        closed += not was_done
            if self._touch_pending(t):
                r = replay_variant(t.ts, t.price_sol, t.frac, t.features, ShadowVariant(), candles, g, now,
                                   self.costs, self.stop_pct, self.exit_after_s, self.curve_time_stop_s,
                                   with_exit=True, default_entry_frac=self.cfg.buy_frac,
                                   skip_mayhem=self.cfg.skip_mayhem, entry_on_close=False)
                if r is not None:
                    t.touch = {k: r.get(k) for k in ("ret", "entry_ts", "entry_px", "exit_ts")}
            for name in self._pending_variants(t):
                v = self.cfg.shadow_variants[name]
                # an entry level also keeps where and when it bought (Ideas #347): the same replay, no lookups
                level = v.entry_frac is not None
                r = replay_variant(t.ts, t.price_sol, t.frac, t.features, v, candles,
                                   g, now, self.costs, self.stop_pct, self.exit_after_s, self.curve_time_stop_s,
                                   with_exit=level, default_entry_frac=self.cfg.buy_frac,
                                   skip_mayhem=self.cfg.skip_mayhem, entry_on_close=self.cfg.buy_check_s > 0)
                if r is not None:
                    t.variants[name] = level_result(r, g) if level else r
            if t.done and not self._pending_variants(t) and not self._touch_pending(t):
                self.save_candles(t, candles, g)
            if t.done:
                self._next_check.pop(t.mint, None)
            elif g is None and now - t.ts >= SLOW_CHECK_AFTER_S and (
                    not candles or candles[-1][4] < NEAR_GRAD_FRAC * GRAD_PRICE_SOL):
                self._next_check[t.mint] = now + SLOW_CHECK_EVERY_S
            if open_before:
                self._tell_rescue(api, t, candles, g)
        self._persist(touched)
        self.save(now)
        save = getattr(self.api, "save_state", None)
        if callable(save):   # the lookup counts kept across restarts (Nov 22): a journal write every few minutes
            try:
                save(now, {t.mint for t in self.trades if not t.done})
            except Exception as exc:
                log.debug("shadow lookups not saved: %s", exc)
        return closed

    def _lookup_failed(self, api, t: ShadowTrade, exc: BaseException, now: float, open_before: bool) -> None:
        """Nov 23: a lookup that raised. A scheduled skip (not due, queued for the chain, our own GeckoTerminal budget)
        is no failure; anything else is kept for the stuck-lookups alarm and, an open trade's, told to the fallback
        (a trade whose lookups keep failing goes to the chain ~7 h after its trigger). Nov 29: a lookup our own budget
        didn't send is still no failure for the alarm, but the fallback is told of it too: it is a lookup that didn't
        work, and a trade whose lookups the budget keeps refusing is never scored by GeckoTerminal either (the owner's
        doctor: 74 look buys past 7 h, none in the rescue's queue). Never raises."""
        try:
            why = lookup_failure(exc)
            self._lookups_seen.append((now, why or "skip"))
            told = why or budget_skip(exc)
            note = getattr(api, "note_failure", None) if told and open_before else None
            if callable(note):
                note(t.mint, told, t.ts)
        except Exception as e:
            log.debug("shadow trade %s: failure note: %s", t.symbol, e)

    def _queue_overdue_looks(self, now: float) -> int:
        """Nov 29: every open trade the bot's look bought that is RESCUE_AFTER_S past its trigger is told to the
        fallback (data/gecko_shadow.ShadowDataFallback.overdue), which queues it for the chain at once (look buys first,
        within the chain's daily credits), whatever its lookups did and whether or not this pass looks it up. The trade
        is scored by the book's own replay, as every rescue's is. Returns how many the chain holds; never raises."""
        tell = getattr(self.api, "overdue", None)
        if not callable(tell):
            return 0
        from ..data.gecko_shadow import RESCUE_AFTER_S

        try:
            return tell([(t.mint, t.ts, *self.candle_window(t, now)) for t in self.trades
                         if not t.done and now - t.ts >= RESCUE_AFTER_S and bot_would_buy(t, strict=True)])
        except Exception as exc:
            log.debug("shadow book: overdue look buys: %s", exc)
            return 0

    def lookup_failures(self, since: float) -> tuple[int, int, dict[str, int]]:
        """(lookups that worked, skipped, {why: failures}) since `since` (the stuck-lookups alarm, Engine)."""
        ok = skipped = 0
        why: dict[str, int] = {}
        for at, kind in self._lookups_seen:
            if at < since:
                continue
            if kind == "ok":
                ok += 1
            elif kind == "skip":
                skipped += 1
            else:
                why[kind] = why.get(kind, 0) + 1
        return ok, skipped, why

    def candle_window(self, t: ShadowTrade, now: float) -> tuple[int, float]:
        """(created_ms, before_s) of a trade's candle lookup: only the candles after the trigger matter, and a short
        window stays under the 1,000-candle limit (also the chain rescue's window, data/shadow_rescue.py)."""
        return int(max(t.created_at or 0.0, t.ts - 3600) * 1000), min(now, t.ts + HOLD_S + 120)

    def cant_close(self, t: ShadowTrade, candles: list[tuple], g: float | None) -> str | None:
        """Why an open trade's candles can never close it, whatever the time (Nov 22, the owner's yes: the chain
        rescue asks this): none at all; none after the graduation minute of a coin the book knows graduated; or
        the buy rule's replay with all the time in the world still open (nothing after its entry). None when more
        time would close it on these candles. A read only: the replay that scores the trade is unchanged."""
        if not candles:
            return "no candles"
        if g is not None and g < t.ts + HOLD_S and not any(c[0] >= g - g % 60 + 60 for c in candles):
            return "no pool candles"
        r = replay_variant(t.ts, t.price_sol, t.frac, t.features, ShadowVariant(), candles, g, float("inf"),
                           self.costs, self.stop_pct, self.exit_after_s, self.curve_time_stop_s, with_exit=True,
                           default_entry_frac=self.cfg.buy_frac, skip_mayhem=self.cfg.skip_mayhem,
                           entry_on_close=self.cfg.buy_check_s > 0)
        return "nothing after its entry" if r is None else None

    def _tell_rescue(self, api, t: ShadowTrade, candles: list[tuple], g: float | None) -> None:
        """The fallback is told how this lookup left an open trade (data/gecko_shadow.ShadowDataFallback.note):
        closed, or why its candles can't close it. Nothing comes back into the trade."""
        note = getattr(api, "note", None)
        if not callable(note):
            return
        try:
            why = None if t.done else self.cant_close(t, candles, g)
            note(t.mint, why, t.ts, t.done, bot_would_buy(t, strict=True))
        except Exception as exc:
            log.debug("shadow trade %s: rescue note: %s", t.symbol, exc)

    @property
    def record_api(self):
        return self._record_api or self.api

    def set_decision(self, st: ShadowTrade, decision: str) -> None:
        st.decision = decision
        self._persist([st])

    def decision_lines(self, now: float, days: float = 7.0) -> list[str]:
        """What each reason for (not) buying cost or saved, in shadow returns (#154). Positive for a reason
        that skipped triggers means profit missed; negative means losses avoided."""
        rows = [t for t in self.trades if t.closed and t.decision and now - t.ts <= days * 86400]
        if not rows:
            return []
        groups: dict[str, list[float]] = {}
        for t in rows:
            groups.setdefault(t.decision, []).append(t.ret_pct)
        hidden = self._hidden()
        cells = [f"{d} {len(xs)} (results hidden until its test reads them)" if d.startswith(tuple(hidden)) and hidden
                 else f"{d} {len(xs)} (avg {statistics.mean(xs):+.0f}%, sum {sum(xs):+.0f}%)"
                 for d, xs in sorted(groups.items(), key=lambda kv: -len(kv[1]))]
        out = [f"  triggers of the last {days:.0f} days by decision, with their shadow results: " + "; ".join(cells)]
        # B.1 (fourth outside review, Oct 20; research/entry_bias_study.py): the replay buys on 1-minute candles, so it
        # buys coins the bot's own look can't (graduated in its 15 s wait, or a minute that closed on a brief spike).
        # Fifth review (Oct 21): the coins the bot would buy are those of the explicit classes (bot_would_buy)
        rule = [t for t in rows if not t.no_entry and t.ret_pct is not None]
        cant = [t for t in rule if decision_class(t.decision) == "look"]
        if cant:
            can = [t for t in rule if bot_would_buy(t)]
            other = len(rule) - len(cant) - len(can)

            def avg(ts):
                return f"{statistics.mean(self.result(t) for t in ts):+.1f}%" if ts else "-"

            def ng(ts):
                return f"{sum(t.graduated_at is None for t in ts) / len(ts):.0%}" if ts else "-"
            out.append(f"  the rule's buys the bot's own look couldn't make (B.1): {len(cant)} of {len(rule)}, avg "
                       f"{avg(cant)} ({ng(cant)} never graduated); the {len(can)} the bot would buy (bought, or "
                       f"refused only by paper's slots, size or switch), avg {avg(can)} ({ng(can)})"
                       + (f"; {other} refused by the rule or undecided, left out" if other else "")
                       + f": the book reads {avg(rule)} a buy, the coins the bot would buy {avg(can)} (shadow prices, "
                         f"not paper's fills)")
        if (line := self.slot_line(now, days)) is not None:
            out.append(line)
        if (line := self._entry_parity_line(now, days)) is not None:
            out.append(line)
        if (line := self.opportunity_line(now, days)) is not None:
            out.append(line)
        return out

    def slot_line(self, now: float, days: float = 7.0) -> str | None:
        """How many of the coins the bot would buy (with a free account) 1, 2, 3 or unlimited slots take, each coin
        holding its slot from its buy to its sale (the owner's question, Oct 22; Ideas #344). The third slot's extra
        buys show their results, except those of research/slot_test.py's window until it has read them."""
        rule = [t for t in self.trades if not t.no_entry and t.entry_ts and bot_would_buy(t)
                and now - t.entry_ts <= days * 86400]
        if not rule:
            return None
        span = max(1.0, (now - min(t.entry_ts for t in rule)) / 86400)
        taken = {n: slot_replay(rule, n, now, self.curve_time_stop_s, self.hybrid_at_s, self.policy_key)
                 for n in (1, 2, 3, None)}
        mine = self.cfg.max_positions
        cells = ", ".join(f"{'no limit' if n is None else n}{' (now)' if n == mine else ''} {len(ts) / span:.1f}"
                          for n, ts in taken.items())
        two = {id(t) for t in taken[2]}
        extra = [t for t in taken[3] if id(t) not in two]
        line = (f"  slots (#344): the {len(rule)} coins the bot would buy in the last {days:.0f} days, bought a day "
                f"with {cells}")
        if not extra:
            return line + "; a third slot adds none"
        line += f"; a third slot adds {len(extra)}"
        hide = self.verdict_kept(SLOT_RECORD) is False
        shown = [t for t in extra if t.closed and not (hide and t.entry_ts >= SLOT_WINDOW_START)]
        if len(shown) < len(extra) and hide:
            line += (f" ({len(extra) - len(shown)} of them inside research/slot_test.py's window: results hidden until "
                     f"it reads them, /research slots, about Nov 20)")
        if shown:
            rets = [self.result(t) for t in shown]
            line += (f"; their results{' (the rest)' if len(shown) < len(extra) else ''}: avg "
                     f"{statistics.mean(rets):+.1f}%, sum {sum(rets) / 100:+.2f} stakes, "
                     f"{sum(t.graduated_at is None for t in shown)} never graduated")
        return line

    def opportunity_line(self, now: float, days: float = 7.0) -> str | None:
        """The bot's own funnel from the opportunity ledger (the engine's "opp" events, from Oct 20; fifth outside
        review, Part B): triggers watched, looks passed (buyable by the bot's own rule), bought, and why the others
        weren't; and how much of the window the scanner was up."""
        if self.store is None:
            return None
        a = now - days * 86400
        try:
            rows = self.store.query("SELECT ts, mint, data FROM events WHERE kind = 'opp' AND ts >= ? AND ts < ?",
                                    (a, now))
        except Exception as exc:
            log.debug("opportunity ledger: %s", exc)
            return None
        if not rows:
            return None
        by: dict[str, set] = {}
        last: dict[str, str] = {}
        up_s, ok_s, old_s, scans, bad, missed = 0.0, 0.0, 0.0, 0, 0, 0
        cut_skips: dict[str, int] = {}
        for r in rows:
            d = json.loads(r["data"])
            stage = d.get("stage")
            if stage == "up":
                span = max(0.0, min(d["to"], now) - max(d["from"], a))   # a record wholly before the window: 0
                up_s += span
                # sixth review, finding 6: the time scans worked (ok_s, ledger version 2), in the window's share
                if d.get("ok_s") is not None and d["to"] > d["from"]:
                    ok_s += d["ok_s"] * max(0.0, span) / (d["to"] - d["from"])
                elif d.get("ok_s") is None:
                    old_s += span   # version 1 kept no ok_s: its span only
                scans += d.get("scans", 0)
                bad += d.get("failed", 0) + d.get("backoff", 0) + d.get("offline", 0)
                missed += d.get("curve_missing", 0)
                for key in SCANNER_SKIPS:   # the scanner's own cuts (recorded from Nov 8): counts only
                    cut_skips[key] = cut_skips.get(key, 0) + d.get(key, 0)
                continue
            by.setdefault(stage, set()).add(r["mint"])
            if stage == "decide":
                last[r["mint"]] = "bought" if d.get("bought") else d.get("decision") or "?"
        refused: dict[str, int] = {}
        for m, why in last.items():
            if why != "bought":
                refused[why] = refused.get(why, 0) + 1
        top = ", ".join(f"{k} {n}" for k, n in sorted(refused.items(), key=lambda kv: -kv[1])[:4])
        up = (f"; scanner running {up_s / (now - a):.0%} of the window, seeing coins {ok_s / (now - a):.0%}"
              + (f" (+{old_s / (now - a):.0%} from older records that can't tell)" if old_s else "")
              + f", {bad / (scans + bad):.0%} of its scans failed" if scans + bad else "") + (
            f"; {missed} on-chain curve reads didn't answer (read again at the next scan)" if missed else "")
        cuts = ", ".join(f"{SCANNER_SKIPS[k]} {n}" for k, n in cut_skips.items() if n)
        return (f"  opportunity ledger, last {days:.0f} days: watched {len(by.get('watch', ()))}, look passed "
                f"{len(by.get('look', ()))}, bought {sum(1 for w in last.values() if w == 'bought')}"
                + (f"; not bought after the look: {top}" if top else "") + up
                + (f"; never watched, the scanner's own cuts: {cuts}" if cuts else ""))

    def _entry_parity_line(self, now: float, days: float) -> str | None:
        """Every resolved trigger both ways (fourth review, Oct 20): the replay buys it or not, the bot's rule buys it
        or not (bot_would_buy, the certification's own population since the sixth review, finding 9; Mayhem coins and
        undecided ones left out). Where both buy and paper filled, how much later and dearer the replay's entry was
        than paper's, from the decision's own recorded time."""
        undecided = sum(1 for t in self.trades if t.done and now - t.ts <= days * 86400
                        and decision_class(t.decision) == "unknown")
        trigs = [t for t in self.trades if t.done and now - t.ts <= days * 86400
                 and decision_class(t.decision) != "unknown" and not t.features.get("mayhem")
                 and not (t.decision or "").startswith("Mayhem")]
        if not trigs:
            return None
        look = bot_would_buy
        both = [t for t in trigs if not t.no_entry and look(t)]
        late, dear = [], []
        for t in both:
            f = t.features
            if f.get("buy_decided_at") is not None and t.entry_ts:
                late.append(t.entry_ts - f["buy_decided_at"])
            if f.get("buy_fill_frac") and t.entry_price:
                dear.append((t.entry_price / GRAD_PRICE_SOL / f["buy_fill_frac"] - 1) * 100)
        gaps = (f"; where both buy, the replay's entry is a median {statistics.median(late):+.0f} s from the bot's "
                f"decision ({len(late)})" if late else "")
        gaps += (f" and {statistics.median(dear):+.1f}% from paper's fill price ({len(dear)})" if dear else "")
        return (f"  every trigger both ways, last {days:.0f} days: both buy {len(both)}, only the replay "
                f"{sum(1 for t in trigs if not t.no_entry and not look(t))}, only the bot's rule "
                f"{sum(1 for t in trigs if t.no_entry and look(t))}, neither "
                f"{sum(1 for t in trigs if t.no_entry and not look(t))}"
                + (f", undecided {undecided}" if undecided else "") + gaps)

    def add_features(self, st: ShadowTrade, features: dict) -> None:
        st.features.update(features)
        self._persist([st])

    async def _holder_stats(self, st: ShadowTrade, when: str):
        """The coin's holders right now (HolderStats: the curve and other program accounts left out), or None."""
        try:
            largest = await self.rpc.get_largest_accounts(st.mint)
            addrs = [a["address"] for a in largest if a.get("address")]
            accounts = await self.rpc.get_multiple_accounts_parsed(addrs) if addrs else []
        except Exception as exc:
            log.debug("holders of %s at the %s: %s", st.symbol, when, exc)
            return None
        owners = {a: owner_from_parsed_account(acc) for a, acc in zip(addrs, accounts)}
        supply = PUMP_TOTAL_SUPPLY_TOKENS
        if hasattr(self.rpc, "get_mint_info"):  # some coins mint more than the usual 1 billion
            try:
                mi = await self.rpc.get_mint_info(st.mint)
                if mi is not None and mi.supply > 0:
                    supply = mi.supply / 10 ** mi.decimals
            except Exception as exc:
                log.debug("supply of %s: %s", st.symbol, exc)
        hs = compute_holder_stats(largest, owners, supply, st.features.get("creator"))
        if hs.program_held_pct + hs.top10_pct > 100.5:  # the supply is still wrong: don't record nonsense
            log.debug("holders of %s add up to over 100%% of the supply; not recorded", st.symbol)
            return None
        return hs

    async def holders_at_trigger(self, st: ShadowTrade) -> bool:
        """Who holds the coin at the trigger (Ideas #107, #108): the top wallet's and the top 10's share of
        the supply, and the creator's, leaving out the bonding curve and other program accounts. Must run
        at the trigger: holders change by the second. Returns whether it worked."""
        if self.rpc is None or not self.cfg.record_trigger_context:
            return False
        hs = await self._holder_stats(st, "trigger")
        if hs is None:
            return False
        # holders_obs_at: when they were read (fourth review, Oct 20: test M must know whether a feature was known at
        # the replay's buy)
        st.features.update({"holders_top1_pct": round(hs.top1_pct, 3), "holders_top10_pct": round(hs.top10_pct, 3),
                            "holders_creator_pct": round(hs.creator_pct, 3),
                            "holders_program_pct": round(hs.program_held_pct, 3), "holders_obs_at": round(time.time(), 1)})
        self._persist([st])
        return True

    async def entities_at_buy(self, st: ShadowTrade, max_new: int = ENTITY_NEW_TRACES, decided_at: float | None = None,
                              clock=time.time) -> bool:
        """Ideas #320 (Oct 16): who holds the coin at the buy point, as entities. The top 10 holders (the curve and
        other programs left out) are merged when they share a funder, funded each other, or trace back to the
        creator or the creator's funder (analysis/entities.py; a wallet's first funder is looked up once and kept;
        a funder of dozens of wallets is an exchange and links no one). The rugs in the big-losers table (a cluster
        dumps everything within a minute of the buy) need that cluster to hold much of what was bought: recorded at
        every buy so the next export can test it (research/nevergrad_entry_study.py, leads E1-E3). Measured only.
        Timing (second review, Oct 19): `decided_at` is the bot's buy decision (its clock); ent_seen_s is how long after
        it the holders were read, waiting to start included, and ent_done_s when the features were complete (the
        funder lookups too). Coverage: ent_found_pct is the share of the top 10's holding whose first funder was
        found (a wallet that couldn't be traced can't show a link: low coverage reads as no cluster); ent_public_pct
        what wallets funded by a many-wallet source hold (ignored as links)."""
        if self.rpc is None or self.store is None or not self.cfg.record_trigger_context or "ent_traced" in st.features:
            return False
        base = decided_at if decided_at is not None else clock()
        started = time.monotonic()
        hs = await self._holder_stats(st, "buy")
        if hs is None:
            return False
        seen_s = round(clock() - base, 2)
        read_s = round(time.monotonic() - started, 2)   # how long the holder lookup took (Oct 19)
        if self._tracer is None:
            self._tracer = FunderTracer(self.store, self.rpc)
        creator = st.features.get("creator")
        wallets = [w for w, _ in hs.top_wallets if not w.startswith("unknown:")]
        try:
            funders = await self._tracer.funders(wallets + ([creator] if creator else []), max_new)
        except Exception as exc:
            log.debug("funders of %s's holders: %s", st.symbol, exc)
            return False
        public = {f for f in set(funders.values()) if f and self._tracer.is_public(f)}
        top = [(w, p) for w, p in hs.top_wallets if w in wallets]
        ent = group_holders(top, funders, creator, funders.get(creator) if creator else None, public)
        # coverage over ALL of the top 10's holding: a holder whose owner couldn't be resolved is untraced, not left
        # out (third review, Oct 20: tracing the few resolved ones read as full coverage)
        held = sum(p for _, p in hs.top_wallets) or 1e-9
        st.features.update({
            "buy_top1_pct": round(hs.top1_pct, 3), "buy_top10_pct": round(hs.top10_pct, 3),
            "buy_creator_pct": round(hs.creator_pct, 3),
            "ent_largest_pct": round(ent.largest_entity_pct, 3),      # the biggest group of 2+ linked wallets
            "ent_linked_pct": round(ent.linked_pct, 3),               # everything held in groups of 2+
            "ent_creator_linked_pct": round(ent.creator_linked_pct, 3),   # the creator and the wallets tied to them
            "ent_groups": sum(1 for e in ent.entities if len(e.wallets) >= 2),
            "ent_v": ENT_VERSION, "ent_traced": ent.traced, "ent_untraced": ent.untraced, "ent_read_s": read_s,
            "ent_found_pct": round(sum(p for w, p in top if funders.get(w)) / held * 100, 1),
            "ent_public_pct": round(sum(p for w, p in top if funders.get(w) in public), 3),
            "ent_decided_at": round(decided_at, 2) if decided_at is not None else None,
            "ent_seen_s": seen_s, "ent_done_s": round(clock() - base, 2)})
        self._persist([st])
        return True

    async def crowd_at_buy(self, st: ShadowTrade, now: float, look_back_s: float = 180.0) -> bool:
        """Who bought in the minutes before the buy point, and how many of them are BOOST farmers (Ideas #180):
        wallets seen buying late on other coins before. In the research, coins crowded by them did worse in
        every period (small samples); recorded here so our own data can test it. One pump.fun request."""
        api = self.record_api
        if api is None or self.store is None or "farm_share" in st.features or not hasattr(api, "trades_before"):
            return False
        try:
            trades, _ = await api.trades_before(st.mint, now, 1)
        except Exception as exc:
            if self.tape_chain is None:
                log.debug("late buyers of %s: %s", st.symbol, exc)
                return False
            try:   # Nov 6: pump.fun's list refuses; the same 100 trades from the chain (data/chain_tape.py)
                trades, _ = await self.tape_chain.trades_before(st.mint, now, 1)
            except Exception as exc2:
                log.debug("late buyers of %s: %s; from the chain: %s", st.symbol, exc, exc2)
                return False
            st.features["crowd_src"] = "chain"
        late: dict[str, float] = {}
        for x in trades:
            if now - look_back_s <= x[0] < now and x[2]:
                late[x[1]] = late.get(x[1], 0.0) + x[3]
        seen = self.store.late_buyer_counts(list(late), now, st.mint)
        vol = sum(late.values()) or 1e-9
        st.features.update({"crowd_buyers": len(late),
                            "crowd_known": sum(1 for w in late if seen.get(w, 0) >= 2),
                            "farm_share": round(sum(v for w, v in late.items() if seen.get(w, 0) >= 3) / vol * 100, 2),
                            "crowd_obs_at": round(now, 1)})   # the trades up to this moment
        self.store.late_buyers_put(st.mint, now, list(late))
        self._persist([st])
        return True

    async def climb_at_buy(self, st: ShadowTrade, first_seen: float) -> bool:
        """The climb from 75% to 85% before the bot first saw the coin at its buy level (Ideas #198): one
        pump.fun request for the trades up to that moment (three for a busy coin), whose features go on the
        shadow trade. Through the fast client: the buy waits for it (#203), and the recording client can be
        a minute behind on page-heavy downloads."""
        api = self.api if self.api is not None and hasattr(self.api, "trades_before") else self.record_api
        if api is None or "climb_type" in st.features or not hasattr(api, "trades_before"):
            return False
        try:
            trades, complete = await api.trades_before(st.mint, first_seen + 1.0, 1)
            feats = climb_features(trades)
            if not feats.get("climb_seen") and not complete:
                # a busy coin: the ~100 trades right after the crossing fill the first page. Three pages reach
                # back to the start of the climb for 96-100% of coins seen 3-10 s after crossing 85%
                trades, _ = await api.trades_before(st.mint, first_seen + 1.0, CLIMB_PAGES)
                feats = climb_features(trades)
        except Exception as exc:
            log.debug("climb of %s: %s", st.symbol, exc)
            return False
        if not feats:
            return False
        st.features.update(feats, climb_obs_at=round(first_seen + 1.0, 1))   # the trades up to this moment
        self._persist([st])
        return True

    async def tapes_once(self, now: float, max_n: int = 3) -> int:
        """Fetch the curve trades before recent triggers that don't have them yet (Ideas #137): keep the raw
        trades in the store and their features on the shadow trade. Returns how many were saved."""
        api = self.record_api
        if api is None or not self.cfg.record_trigger_context or not hasattr(api, "trades_before"):
            return 0
        todo = [t for t in self.trades if "tape_n_trades" not in t.features
                and t.features.get("tape_tries", 0) < TAPE_TRIES
                and TAPE_DELAY_S <= now - t.ts <= VARIANT_BACKFILL_S
                and now >= self._retry_at.get(f"tape:{t.mint}", 0.0)]
        todo.sort(key=lambda t: -t.ts)  # newest first
        saved = 0
        for t in todo[:max_n]:
            t.features["tape_tries"] = t.features.get("tape_tries", 0) + 1
            try:
                trades, complete = await api.trades_before(t.mint, t.ts, TAPE_PAGES)
            except Exception as exc:
                log.debug("curve trades of %s: %s", t.symbol, exc)
                self._retry_at[f"tape:{t.mint}"] = now + RETRY_AFTER_S
                self._persist([t])
                break  # usually a rate limit: the next coin would be refused too
            self._save_tape(t, trades, complete, "pumpfun")
            saved += 1
        return saved + await self._chain_tapes(now, max_n)

    def _save_tape(self, t: ShadowTrade, trades: list, complete: bool, src: str) -> None:
        f = curve_tape_features(trades, t.ts, complete)
        t.features.update({f"tape_{k}": (round(v, 4) if isinstance(v, float) else v) for k, v in f.items()})
        t.features["tape_n_trades"] = f.get("n_trades", 0)
        t.features["tape_complete"] = complete
        t.features["tape_src"] = src
        if self.store is not None:
            self.store.tape_put(t.mint, t.ts, {"complete": complete, "trades": trades, "src": src})
        self._persist([t])

    async def _chain_tapes(self, now: float, max_n: int = 3) -> int:
        """Nov 6: the tapes pump.fun's list refused, from the chain (data/chain_tape.py), for the coins the rule passed
        only: the T and M tests' buys and the proposed test C's (every trigger's would cost ~250k Helius credits a
        month). Its own tries, so the triggers whose pump.fun tries ran out are filled in too, back to
        VARIANT_BACKFILL_S: the chain's answer holds only the trades before the trigger, whenever it is read."""
        chain = self.tape_chain
        if chain is None or not self.cfg.record_trigger_context:
            return 0
        todo = [t for t in self.trades if "tape_n_trades" not in t.features
                and decision_class(t.decision) in ("bought", "account")
                and t.features.get("tape_chain_tries", 0) < TAPE_TRIES
                and CHAIN_TAPE_DELAY_S <= now - t.ts <= VARIANT_BACKFILL_S
                and now >= self._retry_at.get(f"tape-chain:{t.mint}", 0.0)]
        todo.sort(key=lambda t: -t.ts)  # newest first
        saved = 0
        for t in todo[:max_n]:
            t.features["tape_chain_tries"] = t.features.get("tape_chain_tries", 0) + 1
            try:
                trades, complete = await chain.trades_before(t.mint, t.ts, TAPE_PAGES)
            except Exception as exc:
                log.debug("curve trades of %s from the chain: %s", t.symbol, exc)
                self._retry_at[f"tape-chain:{t.mint}"] = now + RETRY_AFTER_S
                self._persist([t])
                break
            if not trades:
                # a curve at 85% has had hundreds of trades: an empty answer is the index lagging (or a wrong
                # address), not a tape; saved, it would never be read again (REVIEW14, Nov 8)
                self._retry_at[f"tape-chain:{t.mint}"] = now + RETRY_AFTER_S
                self._persist([t])
                continue
            self._save_tape(t, trades, complete, "chain")
            saved += 1
        return saved

    def retrain(self, now: float) -> str | None:
        """Refit the graduation model once a week on every closed shadow trade (Ideas #153). Returns a line
        to log when it did. Only triggers after the fit get scored by it, so its picks stay out of sample."""
        from ..analysis.grad_model import RETRAIN_S, fit_model

        if (self.model is not None and now - self.model.trained_at < RETRAIN_S) or now < self._model_retry_at:
            return None
        return self._adopt(fit_model(self.all_trades(), now), now)

    async def retrain_async(self, now: float) -> str | None:
        """Nov 29 (the owner's doctor: event-loop stalls up to 32.7 s, most often in shadow_load): retrain, with its
        read of the whole book and the fit in a worker thread through a connection of its own (a sqlite3 connection
        works only in the thread that made it; Store.reader, as weekly_research_from): on the event loop they took
        seconds once the journal passed a gigabyte. It fits on the trades as the journal has them (the book writes
        its trades at the end of each pass). An in-memory journal (the tests) fits here, as before."""
        from ..analysis.grad_model import RETRAIN_S

        if (self.model is not None and now - self.model.trained_at < RETRAIN_S) or now < self._model_retry_at:
            return None
        path = getattr(self.store, "path", None)
        if self.store is None or not isinstance(path, str) or path in ("", ":memory:"):
            return self.retrain(now)
        import asyncio

        return self._adopt(await asyncio.to_thread(self._fit_from, path, now), now)

    def _fit_from(self, path: str, now: float):
        """fit_model on the whole book as read through its own connection to the journal at `path` (a worker thread)."""
        from ..analysis.grad_model import fit_model
        from ..portfolio.store import Store

        reader = Store.reader(path)
        try:
            twin = copy.copy(self)
            twin.store, twin.trades, twin.history_cache, twin._history = reader, [], False, None
            return fit_model(twin.all_trades(), now)
        finally:
            reader.close()

    def _adopt(self, model, now: float) -> str | None:
        if model is None:  # too few trades yet, or no scikit-learn: look again tomorrow
            self._model_retry_at = now + 86400
            return None
        self.model = model
        if self.store is not None:
            self.store.kv_set(MODEL_KEY, model.to_dict())
        return (f"Graduation model refitted on {model.n} closed shadow trades; the split-half lift check "
                f"{'passed' if model.useful else 'did not pass'}. New triggers get a score from it.")

    def score_once(self, now: float) -> int:
        """Score recent triggers whose curve tape is in (or given up on) with the graduation model:
        grad_p (chance of graduating) and grad_rank (0-1 among the training trades; 0.67+ is its top third).
        Shadow variants can then filter on them. Returns how many were scored."""
        m = self.model
        if m is None:
            return 0
        todo = [t for t in self.trades if "grad_rank" not in t.features and t.ts > m.trained_at
                and not self._tape_pending(t) and now - t.ts <= VARIANT_BACKFILL_S]
        for t in todo:
            p = m.prob(t.features)
            t.features["grad_p"] = round(p, 4)
            t.features["grad_rank"] = round(m.rank(p), 3)
        self._persist(todo)
        return len(todo)

    async def paths_once(self, now: float, max_n: int = 1) -> int:
        """Replay closed shadow trades on every trade's price instead of 1-minute candles (Ideas #136) and
        keep the price path (one price a second) in the store. Returns how many were replayed."""
        api = self.record_api
        if (api is None or self.costs is None or not self.cfg.record_trigger_context
                or not hasattr(api, "trades_between")):
            return 0

        def ends(t: ShadowTrade) -> float | None:
            ref = t.reference()
            return t.exit_ts if t.closed else ref.get("exit_ts") if ref else None

        todo = [t for t in self.trades if (e := ends(t)) is not None and t.tick_ret_pct is None
                and t.path_tries < TAPE_TRIES and now - e >= 120 and now - t.ts <= VARIANT_BACKFILL_S
                and now >= self._retry_at.get(f"path:{t.mint}", 0.0)]
        todo.sort(key=lambda t: -t.ts)
        done = 0
        for t in todo[:max_n]:
            t.path_tries += 1
            ref = t.reference() or {}
            # from before the first touch of the buy level (the entry rules' first sight, #191)
            start = min(t.entry_ts or t.ts, ref.get("entry_ts") or t.ts) if t.closed else ref.get("entry_ts") or t.ts
            exit_ts = ends(t)
            # a trade that lasted over an hour (a coin that never graduated), or a trigger only the first-touch
            # replay bought, keeps only its first 15 minutes: all the entry rules need (#191)
            early_only = not t.closed or exit_ts - t.ts > PATH_MAX_WINDOW_S
            until = start + EARLY_PATH_S if early_only else exit_ts + 120
            try:
                if t.graduated_at is None:  # trades closed by older versions didn't keep it
                    g = self._grad.get(t.mint) or await api.graduated_at(t.mint)
                    if g is not None:
                        self._grad[t.mint] = g
                    # kept only if it graduated while held, as resolve_once keeps it (report audit, Oct 11)
                    t.graduated_at = g if g is None or not t.closed or t.exit_ts is None or g <= t.exit_ts else None
                rows, covered = await api.trades_between(t.mint, start - PATH_LEAD_S, until, PATH_PAGES)
            except Exception as exc:
                log.debug("price path of %s: %s", t.symbol, exc)
                self._retry_at[f"path:{t.mint}"] = now + RETRY_AFTER_S
                self._persist([t])
                break  # usually a rate limit: the next coin would be refused too
            if not covered:
                t.path_tries, t.tick_reason = TAPE_TRIES, "too many trades to replay"
                self._persist([t])
                continue
            ticks = [(r[0], r[5]) for r in rows if r[5] and r[5] > 0]
            res = None if early_only else simulate_ticks(t.entry_ts or t.ts, ticks, t.graduated_at, until, self.costs,
                                                         self.stop_pct, self.exit_after_s, self.curve_time_stop_s)
            if early_only:
                t.path_tries, t.tick_reason = TAPE_TRIES, "first 15 minutes only (for the entry rules)"
            if res is not None:
                _, t.tick_ret_pct, t.tick_reason = res
                t.tick_ret_pct = round(t.tick_ret_pct, 3)
                t.policy_key = ""   # re-scored under the bot's exits on this path (policy_once)
                done += 1
            if self.store is not None and ticks:
                per_s: dict[int, float] = {}
                for ts, px in ticks:
                    per_s[math.floor(ts - t.ts)] = px  # the last price in each second
                self.store.path_put(t.mint, t.ts, {"t0": t.ts, "path": [[s, float(f"{p:.6g}")]
                                                                        for s, p in sorted(per_s.items())]})
            self._persist([t])
        return done

    @staticmethod
    def _dpath_held(t: ShadowTrade) -> float:
        return dpath_held(t.features)

    def _dpath_last(self, t: ShadowTrade) -> float:
        return dpath_last(t.features)

    def _dpath_todo(self, now: float, stop: float) -> list[ShadowTrade]:
        """The coins whose decision path is due (dpath_due) and not waiting on a retry. New coins first, then those an
        older version kept (read again, Nov 21), each oldest first: the old ones can wait, the new ones keep the
        record current."""
        todo = [t for t in self.trades if dpath_due(t.features, now, stop)
                and now >= self._retry_at.get(f"dpath:{t.mint}", 0.0)]
        todo.sort(key=lambda t: ("decision_path" in t.features, t.features["rule_passes"][0]))
        return todo

    def _dpath_failed(self, t: ShadowTrade, d: float, passes: list[float], exc: Exception, now: float,
                      last_try: bool, src: str) -> None:
        log.debug("decision path of %s: %s", t.symbol, exc)
        self._retry_at[f"dpath:{t.mint}"] = now + RETRY_AFTER_S
        if last_try:   # out of tries: an explicit incomplete record, not a coin that silently drops out
            self.store.decision_path_put(t.mint, d, {"v": DECISION_PATH_VERSION, "src": src, "anchor": "validated_at",
                                                     "decided_at": d, "passes": passes, "windows": {},
                                                     "complete": False, "failed": str(exc)[:200]})
            t.features["decision_path"] = DECISION_PATH_VERSION
        self._persist([t])

    def _dpath_keep(self, t: ShadowTrade, d: float, out: dict, raw: dict, now: float, final: bool) -> bool:
        """Write the record. Complete: every window reached its start and has a price to use (its opening price or a
        trade in it; ninth review: a covered window with no price passed), and every raw window was read in full.
        Final when complete or `final`; otherwise tried again later. Returns whether it is complete."""
        whole = (all(w["covered"] and (w["open"] is not None or w["path"]) for w in out["windows"].values())
                 and all(r["covered"] for r in raw.values()))
        out["complete"] = whole
        self.store.decision_path_put(t.mint, d, out)
        if hasattr(self.store, "decision_raw_put"):
            self.store.decision_raw_put(t.mint, d, {"v": DECISION_PATH_VERSION, "decided_at": d, "windows": raw})
        if whole or final:
            t.features["decision_path"] = DECISION_PATH_VERSION   # final, complete or not (the record says)
        else:
            self._retry_at[f"dpath:{t.mint}"] = now + RETRY_AFTER_S
        self._persist([t])
        return whole

    def _tell_path(self, src: str, t: ShadowTrade, d: float, g: float | None, evidence: dict) -> None:
        """The report-only recorders get the reads a decision path just made (Nov 21): nothing comes back, nothing they
        raise reaches the path."""
        if self.path_listener is None:
            return
        try:
            self.path_listener(src, t, d, g, evidence)
        except Exception as exc:
            log.debug("decision path listener: %s", type(exc).__name__)

    async def decision_paths_once(self, now: float, max_n: int = 1) -> int:
        """The prices a scorer anchored at the bot's own decision needs, for every coin the bot's rule passed, bought
        or not (sixth outside review, Part B, 1b; seventh review, finding 6). Read from the trade's rule passes (each
        kept when it happens, never overwritten: a coin that passed and was later refused still counts), anchored at
        the first pass's validated_at. From the coin's own trades, each second's last post-trade price as a share of
        the graduation price, in windows: the decision (from DECISION_LEAD_S before the anchor to DECISION_ENTRY_S
        after), the graduation (a minute before it to g+DECISION_GRAD_S: the hybrid's call, the agent's sale, a late
        fill) and/or the time stop (both when the graduation is within DECISION_STOP_MARGIN_S of it), each with its
        price at its start (the last trade before it). Plus the raw trades of short windows around each exit moment
        (slot, place in the slot, transaction, amounts, prices: DECISION_RAW, pruned after raw_retain_days) and the
        buyback agent's buys, found from what was known at each buy and, apart, from the whole window. Taken once the
        longest possible hold is over; a window whose trades didn't reach its start is tried again (TAPE_TRIES), then
        kept as incomplete. "covered" says the pages reached the start, not that pump.fun kept every trade.
        Nov 21: from the chain instead when `path_chain` is set (_chain_decision_paths); pump.fun's list otherwise."""
        if self.path_chain is not None:
            return await self._chain_decision_paths(now, max_n)
        api = self.record_api
        if api is None or self.store is None or not hasattr(api, "trades_between") or not hasattr(api, "get") \
                or not hasattr(self.store, "decision_path_put"):
            return 0
        stop = self.curve_time_stop_s or 7200.0
        tries = f"decision_path_tries_v{DECISION_PATH_VERSION}"
        done = 0
        for t in self._dpath_todo(now, stop)[:max_n]:
            passes = [float(x) for x in t.features["rule_passes"]]
            d, last, held = passes[0], self._dpath_last(t), self._dpath_held(t)
            t.features[tries] = t.features.get(tries, 0) + 1
            last_try = t.features[tries] >= TAPE_TRIES
            try:
                g = t.graduated_at or self._grad.get(t.mint) or await api.graduated_at(t.mint)
                # from the first pass to the last (or the actual entry): a buy after a slot wait is inside them
                windows = {"entry": (d - DECISION_LEAD_S, last + DECISION_ENTRY_S)}
                if g is not None and g <= last + stop + DECISION_STOP_MARGIN_S:
                    windows["graduation"] = (g - 60.0, g + DECISION_GRAD_S)
                if g is None or g > d + stop - DECISION_STOP_MARGIN_S:
                    windows["stop"] = (d + stop - 120.0, last + stop + DECISION_STOP_MARGIN_S)
                out: dict = {"v": DECISION_PATH_VERSION, "src": "pumpfun", "anchor": "validated_at", "decided_at": d,
                             "passes": passes, "bot_entry_at": t.features.get("buy_submitted_at"),
                             "replay_entry_ts": t.entry_ts, "graduated_at": g, "windows": {}}
                seen = {}   # each window's read, for the report-only recorders (_tell_path)
                for name, (a, z) in windows.items():
                    rows, covered = await api.trades_between(t.mint, a, z, DECISION_PATH_PAGES)
                    seen[name] = (a, z, rows, covered)
                    per_s: dict[int, float] = {}
                    before = [r for r in rows if r[0] < a and r[5] and r[5] > 0]
                    for r in rows:
                        if a <= r[0] <= z and r[5] and r[5] > 0:
                            per_s[math.floor(r[0] - d)] = r[5] / GRAD_PRICE_SOL
                    w = {"from": round(a, 1), "to": round(z, 1), "covered": bool(covered), "trades": len(rows),
                         # the price standing at the window's start: a quiet curve keeps its last trade's price
                         "open": ([round(before[-1][0] - d, 1), float(f"{before[-1][5] / GRAD_PRICE_SOL:.5g}")]
                                  if before else None),
                         "path": [[k, float(f"{v:.5g}")] for k, v in sorted(per_s.items())]}
                    if name == "graduation":
                        w["agent_buys_causal"] = _agent_buys_causal(rows, g)
                        w["agent_buys"] = _agent_buys(rows, g)   # the whole window's pattern (retrospective)
                    out["windows"][name] = w
                raw = {}
                for name, ref, lo, hi in DECISION_RAW:
                    base = (held if ref == "d" else g if ref == "g" else held + stop)
                    if base is None or (ref == "g" and "graduation" not in windows) or (ref == "s"
                                                                                       and "stop" not in windows):
                        continue
                    raw[name] = await _raw_trades(api, t.mint, base + lo, base + hi)
            except Exception as exc:
                self._dpath_failed(t, d, passes, exc, now, last_try, "pumpfun")
                break  # usually a rate limit
            self._dpath_keep(t, d, out, raw, now, last_try)
            self._tell_path("pumpfun", t, d, g, {"seen": seen})
            done += 1
        return done

    async def _chain_decision_paths(self, now: float, max_n: int = 1) -> int:
        """decision_paths_once from the chain (Nov 21, data/chain_paths.py: Helius's full transactions of the curve,
        the pool and the agent's vault), the same record: each window's per-second prices after each trade as a share
        of the graduation price and its opening price, the raw trades around each exit moment, the agent's buys
        (from its vault over the whole buyback, found as a scorer could know them), "covered". The pool is read only
        around the exits' moments (chain_windows), and each window but the entry needs the price standing at its
        start. Paced by the month's RPC budget and a day's allowance (ChainPaths.paused: the coin waits, no try spent).
        Only a coin's own problem (ChainError) spends a try; a refused read pauses the reads and the coin waits longer.
        A window that hit a read cap is kept as not covered at once: reading it again would cost the same and end the
        same. The chain's graduation time stays in this record: the replay and the certification keep the book's own
        (resolve_once, paths_once read self._grad)."""
        from ..data.chain_paths import ChainError

        chain = self.path_chain
        if self.store is None or not hasattr(self.store, "decision_path_put"):
            return 0
        stop = self.curve_time_stop_s or 7200.0
        tries = f"decision_path_tries_v{DECISION_PATH_VERSION}"
        done = 0
        for t in self._dpath_todo(now, stop)[:max_n]:
            if chain.paused(now):
                break
            passes = [float(x) for x in t.features["rule_passes"]]
            d, last, held = passes[0], self._dpath_last(t), self._dpath_held(t)
            n_try = t.features.get(tries, 0) + 1
            last_try = n_try >= TAPE_TRIES
            chain.begin()
            try:
                g = t.graduated_at or self._grad.get(t.mint)
                if g is None:
                    g = await chain.graduated_at(t.mint)
                windows = chain_windows(d, last, stop, g)
                out: dict = {"v": DECISION_PATH_VERSION, "src": chain.source, "anchor": "validated_at",
                             "decided_at": d, "passes": passes, "bot_entry_at": t.features.get("buy_submitted_at"),
                             "replay_entry_ts": t.entry_ts, "graduated_at": g, "windows": {}}
                spans = {}
                for name, (a, z) in windows.items():
                    spans[name] = sp = await chain.window(t.mint, a, z, g, need_open=name != "entry")
                    out["windows"][name] = _chain_window(sp, d, a, z)
                if "graduation" in windows:
                    ag = await chain.agent_buys(t.mint, g, g + DECISION_GRAD_S)
                    rows = [[r[2], r[9], r[3], r[4]] for r in ag.rows]   # [ts, wallet, buy?, SOL]
                    w = out["windows"]["graduation"]
                    w["agent_buys_causal"] = _agent_buys_causal(rows, g)
                    w["agent_buys"] = _agent_buys(rows, g)   # its whole run (retrospective)
                    w["agent_covered"] = ag.covered
                    w["covered"] = w["covered"] and ag.covered   # the agent's buys are part of the window's evidence
                    spans["agent"] = ag
                raw = {}
                for name, (win, a, z) in chain_raw(held, stop, windows).items():
                    sp = spans[win]
                    raw[name] = {"from": round(a, 1), "to": round(z, 1), "covered": sp.covered, "skipped": sp.skipped,
                                 "trades": [r for r in sp.rows if a <= r[2] <= z]}
            except ChainError as exc:   # this coin's own problem: a try spent
                chain.end(now)
                t.features[tries] = n_try
                self._dpath_failed(t, d, passes, exc, now, last_try, chain.source)
                continue
            except Exception as exc:    # the RPC's (refused, rate-limited, down, a method the plan lacks): no try spent
                chain.end(now)
                log.debug("decision path of %s from the chain: %s", t.symbol, exc)
                chain.hold(now, f"a read was refused ({type(exc).__name__}: {str(exc)[:100]})")
                self._retry_at[f"dpath:{t.mint}"] = now + CHAIN_RETRY_S   # the others go first after the pause
                self._persist([t])
                break
            t.features[tries] = n_try
            out["credits"] = chain.end(now)
            self._dpath_keep(t, d, out, raw, now, last_try or any(s.capped for s in spans.values()))
            self._tell_path(chain.source, t, d, g, {"spans": spans, "windows": windows})
            done += 1
        return done

    async def late_exits_once(self, now: float, max_n: int = 2) -> int:
        """Outside review, finding 5 (Oct 15): a trade held over an hour (nearly always a coin that never graduated, sold
        on the curve by the 2 h time stop) keeps only its first 15 minutes of trades, so the gate scored its exit on
        candles while the short trades got second-by-second prices. Its sale is now priced on the curve's own trades:
        a bonding curve's price moves only when someone trades, so the last trade before the sale moment is the price
        a sale would get then (plus our own small impact, which the book's costs already carry); the entry comes from
        the first-15-minute path already kept. One lookup a trade. Returns how many were priced."""
        api = self.record_api
        if (api is None or self.costs is None or self.store is None or self.curve_time_stop_s is None
                or not hasattr(api, "trades_between")):
            return 0
        todo = [t for t in self.trades if t.closed and t.tick_ret_pct is None and t.graduated_at is None
                and t.exit_ts is not None and t.exit_ts - t.ts > PATH_MAX_WINDOW_S and now - t.exit_ts >= 120
                and now - t.ts <= VARIANT_BACKFILL_S and t.late_tries < TAPE_TRIES
                and now >= self._retry_at.get(f"late:{t.mint}", 0.0)]
        todo.sort(key=lambda t: -t.ts)
        done = 0
        for t in todo[:max_n]:
            t.late_tries += 1
            path = self.store.path_get(t.mint)
            sale = (t.entry_ts or t.ts) + self.curve_time_stop_s + TICK_DELAY_S
            try:
                rows, _ = await api.trades_between(t.mint, None, sale + 1.0, 1)   # the last 100 trades up to the sale
            except Exception as exc:
                log.debug("late exit of %s: %s", t.symbol, exc)
                self._retry_at[f"late:{t.mint}"] = now + RETRY_AFTER_S
                self._persist([t])
                break  # usually a rate limit
            res = curve_exit(path, rows, t.entry_ts or t.ts, sale, self.costs)
            if res is not None:
                t.tick_ret_pct, t.tick_reason = round(res, 3), "time stop, priced on the curve's own trades"
                t.policy_key = ""   # scored again under the bot's exits (unchanged for a never-graduate)
                done += 1
            self._persist([t])
        return done

    def late_exit_line(self, now: float, days: float = 14.0) -> str | None:
        """Finding 5: the never-graduates' 2 h sales on the curve's own trades next to the same sales on candles."""
        rows = [t for t in self.trades if t.closed and t.graduated_at is None and t.tick_ret_pct is not None
                and (t.tick_reason or "").startswith("time stop, priced") and now - t.ts <= days * 86400]
        if len(rows) < 3:
            return None
        ticks, cand = statistics.mean(t.tick_ret_pct for t in rows), statistics.mean(t.ret_pct for t in rows)
        return (f"  never-graduates' time-stop sales, {len(rows)} in {days:.0f} days: {ticks:+.1f}% priced on the curve's "
                f"own trades vs {cand:+.1f}% on candles ({ticks - cand:+.1f} points; the gate uses the first)")

    def slippage_line(self, now: float, days: float = 14.0) -> str | None:
        """Where the bot's BOOST buys really filled vs where the shadow replay assumed (task #67)."""
        rows = [t for t in self.trades if now - t.ts <= days * 86400 and "buy_fill_frac" in t.features]
        if not rows:
            return None
        dec = statistics.mean(t.features["buy_decided_frac"] for t in rows)
        fill = statistics.mean(t.features["buy_fill_frac"] for t in rows)
        line = f"  {len(rows)} BOOST buys: decided at {dec:.1%} of the graduation price on average, filled at {fill:.1%}"
        later = [t for t in rows if "price_5s_after_buy_frac" in t.features]
        if later:
            moves = [t.features["price_5s_after_buy_frac"] / t.features["buy_fill_frac"] - 1 for t in later]
            crashed = sum(m <= -0.10 for m in moves)
            line += (f"; 5 s later the curve was {statistics.mean(moves):+.1%} from the fill on average "
                     f"({crashed} of {len(later)} had already dropped 10%+: spikes a real buy would land in)")
        shadow = [t.entry_price / GRAD_PRICE_SOL for t in rows if t.entry_price]
        if shadow:
            line += f"; the shadow replay bought the same coins at {statistics.mean(shadow):.1%}"
        return line

    def entry_rule_stats(self, now: float, days: float = 14.0) -> tuple[int, dict[str, list[float | None]]]:
        """(trades compared, {rule: each trade's net % or None}) for the entry-rule check (#191)."""
        per_rule: dict[str, list[float | None]] = {r: [] for r in ENTRY_RULES}
        if self.store is None:
            return 0, per_rule
        fixed = self.costs.fixed_pct if self.costs is not None else 0.0
        n = 0
        for t in self.trades:
            ref = t.reference()
            if ref is None or now - t.ts > days * 86400:
                continue
            data = self.store.path_get(t.mint)
            if not data or not data.get("path"):
                continue
            res = entry_rules_on_path(data["path"], data.get("t0", t.ts), t.graduated_at, ref["entry_ts"] or t.ts,
                                      ref["entry_px"], ref["ret"], fixed, exit_ts=ref.get("exit_ts"))
            if res is None:
                continue
            n += 1
            for r in ENTRY_RULES:
                per_rule[r].append(res[r])
        return n, per_rule

    @property
    def policy_key(self) -> str:
        """The exits a policy result was scored under ("" while they're the fixed sale itself)."""
        if not self.hybrid_at_s:
            return ""
        return (f"hybrid {self.hybrid_at_s:g}s {self.hybrid_hold_x:g}x, sale {self.exit_after_s:g}s"
                + f", scoring v{POLICY_SCORING_VERSION}")

    def result(self, t: ShadowTrade) -> float:
        """A closed trade's net % under the exits the bot trades: with the 30 s hybrid on, its policy result once
        scored (outside review, finding 1, Oct 15: the gate, the scorecard and the size line judged the fixed 300 s sale
        while the bot sold with the hybrid); else, or until then, the fixed sale, second by second where replayed."""
        key = self.policy_key
        if key and t.policy_key == key and t.policy_ret_pct is not None:
            return t.policy_ret_pct
        return t.tick_ret_pct if t.tick_ret_pct is not None else t.ret_pct

    def policy_once(self, now: float, max_n: int = 300, persist: bool = True) -> int:
        """Score closed trades under the bot's exits (the hybrid) from what the journal already holds: the 1-second
        price path where there is one, else the saved candles. No lookups. Returns how many were scored."""
        key = self.policy_key
        if not key or self.costs is None:
            return 0
        # the least-tried first (fourth review, Oct 20: 300 trades that can't be scored yet kept every later one waiting)
        tries = self._policy_tries
        todo = sorted((t for t in self.trades if t.closed and t.exit_ts is not None and t.policy_key != key),
                      key=lambda t: tries.get((t.mint, key), 0))[:max_n]
        for t in todo:
            try:
                res = self._policy_result(t)
            except Exception as exc:   # one bad record mustn't stop the rest, or the certification after it
                log.warning("scoring %s under the bot's exits failed: %s", t.symbol, exc)
                res = None
            if res is None:
                tries[(t.mint, key)] = tries.get((t.mint, key), 0) + 1
                continue
            t.policy_ret_pct, t.policy_reason, t.policy_src = round(res[0], 3), res[1], res[2]
            t.policy_key = key
        if persist and todo:
            self._persist(todo)
        return len(todo)

    def _policy_result(self, t: ShadowTrade) -> tuple[float, str, str] | None:
        """One closed trade under the bot's exits from what the journal holds, or None (not scorable yet)."""
        ref = t.tick_ret_pct if t.tick_ret_pct is not None else t.ret_pct
        g = t.graduated_at
        if g is None or t.exit_ts < g + self.hybrid_at_s:
            return ref, t.tick_reason or t.reason, "ticks" if t.tick_ret_pct is not None else "candles"
        if self.store is None:
            return None
        res = None
        path = self.store.path_get(t.mint)
        if path and path.get("path"):
            res = hybrid_on_path(path, g, ref, self.hybrid_at_s, self.hybrid_hold_x, self.exit_after_s,
                                 self.costs.fixed_pct)
        if res is None and t.tick_ret_pct is None:   # a 1-second call already read (hybrid_seconds_once)
            res = self._seconds_result(t)
        if res is None:
            saved = self.store.candles_get(t.mint) or {}
            res = hybrid_on_candles(saved.get("candles") or [], g, t.entry_price, t.ret_pct,
                                    self.hybrid_at_s, self.hybrid_hold_x, self.costs)
        return res

    def rule_skips(self, t: ShadowTrade) -> bool:
        """A trigger today's rule doesn't buy: a small-buy climb (with that skip on), a coin in a skipped hour (#285)
        or, with that skip on, in a slow market (#157). Every "as the rule buys them" number leaves these out; the
        shadow book still follows them."""
        return (small_climb(t, self.cfg.min_climb_avg_buy_sol) or hour_skipped(t, self.cfg.skip_hours_utc)
                or slow_market(t, self.cfg.slow_market_max_grads))

    def pace_once(self, now: float, max_n: int = 500) -> int:
        """#157: the market's pace in the hour before each settled buy, at the replay's buy time, as
        research/pace_week_study.py reads it: the count the rule's results use (the bot's own count at its decision is
        kept apart as pace_live_*). Returns how many it filled."""
        if self.store is None or not hasattr(self.store, "market_pace"):
            return 0
        # every buy at the replay's buy time, whether or not the bot recorded its own count at its decision
        todo = [t for t in self.trades if t.done and not t.no_entry and t.features.get("pace_v") != PACE_VERSION
                and now - (t.entry_ts or t.ts) >= 60][:max_n]
        for t in todo:   # older counts (the bot's own, at its decision, under the same name) are counted again
            t.features.update(pace_features(self.store.market_pace(t.entry_ts or t.ts)), pace_v=PACE_VERSION)
        self._persist(todo)
        return len(todo)

    def scorecard_sets(self, now: float, days: float = 7.0) -> tuple[list[ShadowTrade], list[ShadowTrade]]:
        """The scorecard's trades: (the ones the rule buys today, the small-buy climbs it skips or, with the skip
        off, still follows at SKIP_REF_CUT), closed in the last `days`. `memebot dashboard` reads the same sets."""
        rows = [t for t in self.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= days * 86400]
        cut = self.cfg.min_climb_avg_buy_sol
        ref = cut if cut > 0 else SKIP_REF_CUT       # with the skip off the line keeps following the same coins
        skipped = [t for t in rows if small_climb(t, ref)]
        kept = [t for t in rows if not (cut > 0 and small_climb(t, ref)) and not hour_skipped(t, self.cfg.skip_hours_utc)
                and not slow_market(t, self.cfg.slow_market_max_grads)]
        return kept, skipped

    def verdict_kept(self, record: tuple[str, str]) -> bool | None:
        """Whether a pre-registered test's first verdict is in its read-once record (research/registry.py: the JSON
        next to the journal, or the log beside it). None without a journal file (tests, readers in memory). It reads
        the record as research/registry.py does (sixth and seventh outside reviews, finding 8): anything malformed in
        either file, or a verdict that isn't one, reads as not kept, so the test's coins stay hidden until it is
        repaired."""
        path = getattr(self.store, "path", None)
        if not path or path == ":memory:":
            return None
        from .readonce import entry_ok   # the registry's own rule (eighth review: the two differed)

        name, test = record
        rec = Path(path).resolve().parent / name
        kept = False
        try:
            if rec.exists():
                data = json.loads(rec.read_text(encoding="utf-8"))
                if not isinstance(data, dict) or not all(entry_ok(k, v) for k, v in data.items()):
                    return False
                kept = test in data
            log_path = rec.with_suffix(".log")
            if log_path.exists():
                for line in log_path.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    if not (isinstance(item, list) and len(item) == 2 and entry_ok(item[0], item[1])):
                        return False
                    kept = kept or item[0] == test
        except (OSError, ValueError, TypeError):
            return False
        return kept

    def _hidden(self) -> set[str]:
        """The decisions whose shadow results the report hides: a pending skip test's own coins."""
        return ({"skipped hour"} if self.verdict_kept(NIGHT_RECORD) is False else set()) | (
            {"slow market"} if self.verdict_kept(PACE_RECORD) is False else set())

    def _night_lines(self, now: float, days: float, kept: list[ShadowTrade]) -> list[str]:
        """#285: the coins the night skip didn't buy, as the shadow book followed them, against the coins bought. A
        diagnostic only (outside review of the pre-registrations, Oct 16, finding 2): it pools means and graduation
        shares over the last `days`; whether the skip stays is research/night_test.py's one pre-registered test."""
        hours = self.cfg.skip_hours_utc
        night = [t for t in self.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= days * 86400
                 and hour_skipped(t, hours)]
        if not night:
            return []
        if "skipped hour" in self._hidden():   # the night test reads these: nobody sees them first
            return [f"  skipped hours ({hours_label(hours)} UTC, not bought, #285): {len(night)} in the shadow book; "
                    f"their results stay hidden until research/night_test.py has read them (/research night, about "
                    f"Nov 7; it decides the skip)"]
        rets = [self.result(t) for t in night]
        ng, xs = sum(t.graduated_at is not None for t in night) / len(night), statistics.mean(rets)
        line = (f"  skipped hours ({hours_label(hours)} UTC, not bought, #285): {len(night)} in the shadow book, "
                f"graduated {ng:.0%}, averaged {xs:+.0f}% (typical {statistics.median(rets):+.0f}%)")
        if not kept:
            return [line]
        kg, ka = sum(t.graduated_at is not None for t in kept) / len(kept), statistics.mean(self.result(t) for t in kept)
        out = [line + f"; the coins bought {kg:.0%} and {ka:+.0f}%"]
        decides = "a diagnostic: research/night_test.py decides the skip, once it has 20 nights"
        if len(night) < SKIP_VERDICT_N:
            out.append(f"  -> {len(night)} so far; the line reads them from {SKIP_VERDICT_N} on ({decides})")
        elif ng >= kg and xs >= ka:
            out.append(f"  -> they did at least as well as the coins bought ({decides})")
        elif ng < kg and xs < ka:
            out.append(f"  -> they did worse than the coins bought ({decides})")
        else:
            out.append(f"  -> mixed: better on one count and worse on the other ({decides})")
        return out

    def _pace_lines(self, now: float, days: float) -> list[str]:
        """#157: the buys in a slow market (P's frozen cut, PACE_REF_CUT graduations or fewer in the hour before the
        buy) against the rest, the last `days`. A diagnostic only: research/pace_week_study.py's forward check (Oct
        17 - Nov 13, read from Nov 14) decides whether the skip goes on. With the skip on, the slow ones are the coins it
        didn't buy, as the shadow book followed them."""
        cut = self.cfg.slow_market_max_grads
        ref = cut or PACE_REF_CUT
        rows = [t for t in self.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= days * 86400
                and not t.no_entry and not small_climb(t, self.cfg.min_climb_avg_buy_sol)
                and not hour_skipped(t, self.cfg.skip_hours_utc) and "pace_g" in t.features]
        cov = [t for t in rows if pace_covered(t)]   # the replay's own count (fourth review, Oct 20)
        if not cov:
            return []
        is_slow = lambda t: t.features["pace_g"] <= ref  # noqa: E731
        slow, rest = [t for t in cov if is_slow(t)], [t for t in cov if not is_slow(t)]
        if "slow market" in self._hidden():   # P's forward check reads these: nobody sees them first
            return [f"  slow market ({ref} or fewer graduations in the hour before the buy, #157): {len(slow)} buys, "
                    f"the rest {len(cov) - len(slow)}; their results stay hidden until P's forward check has read them "
                    f"(/research paceconfirm, from Nov 14; it decides the skip)"]
        part = lambda xs: (f"{len(xs)}, graduated {sum(t.graduated_at is not None for t in xs) / len(xs):.0%}, "  # noqa: E731
                           f"averaged {statistics.mean(self.result(t) for t in xs):+.1f}%" if xs else "none")
        label = "skipped, not bought" if cut > 0 else "the skip is off: the rule buys these"
        out = [f"  slow market ({ref} or fewer graduations in the hour before the buy, #157; {label}): {part(slow)}; "
               f"the rest {part(rest)}   [P, Oct 2-16: -5.5% vs +3.1% a trade]"]
        if len(rows) > len(cov):
            out.append(f"    {len(rows) - len(cov)} more buys had the feeds down part of that hour (not counted)")
        out.append("  -> a diagnostic: the forward check decides the skip (/research paceconfirm, from Nov 14)")
        return out

    def scorecard(self, now: float, days: float = 7.0) -> list[str]:
        """The few numbers that settle first, next to what the history says they should be (for a quick read of a
        paper run: `memebot report`, the daily email, Telegram /scorecard)."""
        kept, skipped = self.scorecard_sets(now, days)
        if not kept and not skipped:
            return [f"BOOST scorecard: no shadow trades closed in the last {days:.0f} days yet."]
        cut = self.cfg.min_climb_avg_buy_sol
        ref = cut if cut > 0 else SKIP_REF_CUT
        others = [t for t in kept if not small_climb(t, ref)]   # the coins the skip line compares the climbs with
        out = [f"BOOST scorecard, last {days:.0f} days (shadow trades under today's rules; [what the history says]):"]
        if self.policy_key and kept:
            scored = sum(t.policy_key == self.policy_key for t in kept)
            out.append(f"  results under the bot's exits (the {self.hybrid_at_s:g} s hybrid, then the {self.exit_after_s:g} s "
                       f"sale): {scored} of {len(kept)} scored, the rest at the fixed sale until they are")
        grad = mid = 0.0
        if kept:
            rets = [self.result(t) for t in kept]   # under the bot's exits (finding 1, Oct 15)
            avg, med, mid = statistics.mean(rets), statistics.median(rets), middle_mean(rets)
            rest = f"{statistics.mean(sorted(rets)[:-1]):+.1f}%" if len(rets) > 1 else "n/a"
            grad = sum(t.graduated_at is not None for t in kept) / len(kept)
            se = (grad * (1 - grad) / len(kept)) ** 0.5
            jack = sum(r >= 200 for r in rets)
            bar, measured = break_even_grad(kept, self.result)
            c0, c1 = self.costs, self.realistic_costs
            audited = (break_even_grad(kept, lambda t: c1.renet(c0, self.result(t), t.graduated_at is not None))[0]
                       if measured and c0 is not None and c1 is not None else None)
            out.append(f"  {len(kept)} trades: average {avg:+.1f}%, typical {med:+.1f}%, without the best one {rest}, "
                       f"middle 80% {mid:+.1f}%   [average +6.7% to +22.6% a trade]")
            out.append(f"  graduated after the buy: {grad:.0%} (+-{se:.0%})   [about {bar:.0%} needed to break even"
                       + (" on these trades' own winners and losers" if measured else "")
                       + (f", ~{audited:.0%} at audited costs (#268)" if audited is not None else "")
                       + "; October replay ~88%, ~85% audited; every new coin Sept 25-28: 74%; called coins: 84-90%]")
            out.append(f"  jackpots (3x or more): {jack} ({jack / len(kept) * 100:.1f} per 100)   [about 2-6 per 100]")
            ten = sum(r >= 900 for r in rets)
            out.append(f"  10x+ coins: {ten} ({ten / len(kept) * 100:.2f} per 100)   [~0.36 per 100 makes the month pay "
                       f"at ~88% graduating (#265); October replay: 0 in ~350]")
        if skipped:
            rets = [t.ret_pct for t in skipped]
            xs, sg = statistics.mean(rets), sum(t.graduated_at is not None for t in skipped) / len(skipped)
            label = ("small-buy climbs skipped" if cut > 0 else
                     f"small-buy climbs (under {ref:g} SOL a buy; the skip is off, so these were bought)")
            out.append(f"  {label}: {len(skipped)}, graduated {sg:.0%}, they averaged {xs:+.0f}% "
                       f"(typical {statistics.median(rets):+.0f}%) in the shadow book   [Jul-Sep: graduated 40-56%, "
                       f"-18% to -59%; October: 13 of 13 graduated in the live watches, graduates +21% vs +6%]")
            if others and len(skipped) >= SKIP_VERDICT_N:
                og = sum(t.graduated_at is not None for t in others) / len(others)
                oa = statistics.mean(t.ret_pct for t in others)
                if sg >= og and xs >= oa:
                    out.append("  -> they did at least as well as the other coins: " +
                               ("the skip is costing money (to turn it off: memebot set "
                                "strategies.boost.min_climb_avg_buy_sol=0)" if cut > 0 else "leaving the skip off is right"))
                elif sg < og and xs < oa:
                    out.append("  -> they did worse than the other coins: " +
                               ("the skip is doing its job" if cut > 0 else
                                f"the skip would help (to turn it back on: memebot set "
                                f"strategies.boost.min_climb_avg_buy_sol={SKIP_REF_CUT:g})"))
                else:
                    out.append("  -> mixed: better on one count and worse on the other; keep watching")
            elif others:
                out.append(f"  -> {len(skipped)} so far; the line compares them with the other coins from "
                           f"{SKIP_VERDICT_N} on")
        out += self._night_lines(now, days, kept)
        out += self._pace_lines(now, days)
        bought = [t for t in self.trades if now - t.ts <= days * 86400 and t.decision.startswith("bought")]
        blind = [t for t in bought if t.features.get("climb_read")]
        if blind:   # the climb read timed out or failed: bought without the small-buy check (#203)
            late = sum(t.features["climb_read"] == "timeout" for t in blind)
            out.append(f"  bought without the climb read (no small-buy check): {len(blind)} of {len(bought)} buys "
                       f"({late} timed out, {len(blind) - late} failed)")
        n, per_rule = self.entry_rule_stats(now, days)
        if n >= 5:
            coin = {r: sum(x for x in v if x is not None) / len(v) for r, v in per_rule.items()}
            out.append(f"  on {n} of our own coins: first sight {coin['first sight']:+.1f}% vs look again "
                       f"{coin['look again at +15 s']:+.1f}% a coin   [look again wins every period]")
        cuts = failfast_cuts(len(kept))
        if cuts is None:
            out.append(f"  Verdict: too early. {len(kept)} trades; one trade swings about +-117%, so it takes a few "
                       f"hundred before the average means much. The graduation share settles first: about "
                       f"{BREAK_EVEN_GRAD:.0%} is needed to break even (research/LIVE_READINESS.md).")
            return out
        cut_mid, cut_grad = cuts
        bad = ([f"only {grad:.0%} graduated (under {cut_grad:.0%})"] if grad < cut_grad else []) + \
              ([f"the middle 80% of trades averaged {mid:+.0f}% (under {cut_mid:+.0f}%)"] if mid < cut_mid else [])
        if bad:
            out.append(f"  Verdict: something looks broken: {'; '.join(bad)}. Fewer than 1 in 10 healthy runs of "
                       f"{len(kept)} trades look this bad. Check the paper-vs-shadow line and whether pump.fun "
                       f"changed the BOOST.")
            return out
        se = (grad * (1 - grad) / len(kept)) ** 0.5
        bar, _ = break_even_grad(kept, self.result)
        if grad - 1.64 * se > bar:
            money = (f"and {grad:.0%} graduating is above the ~{bar:.0%} it needs: likely profitable if "
                     f"the winners are as big as in the history")
        elif grad + 1.64 * se < bar:
            money = (f"but {grad:.0%} graduating is below the ~{bar:.0%} it needs: likely losing unless "
                     f"jackpots carry it")
        else:
            money = (f"and whether {grad:.0%} graduating beats the ~{bar:.0%} it needs is too close to "
                     f"call yet")
        out.append(f"  Verdict: nothing looks broken, {money}. Still not proof (research/LIVE_READINESS.md).")
        return out

    def steady_line(self, now: float, days: float = 14.0, cut_pct: float = STEADY_CUT_PCT) -> str | None:
        """Ideas #262: the rule's buys that came in steady (within `cut_pct` of their 30-minute high at the buy) vs
        choppy, on our own shadow trades, never-graduates included. research/entry_edge_study.py found steady beat
        choppy out of sample on October's graduates (+20% vs +5% a trade before costs) but held as many
        never-graduates in a live watch; only our own trades, with their graduation share, can settle it. The high
        comes from the resolver's 1-minute candles (off_high_pre_pct, recorded since Oct 10): the stored price paths
        start only 3 minutes before the buy, which made the first version measure a 3-minute high (audit, Oct 8),
        and the second (off_high30_pct, Oct 8-10) read the price a minute after the buy (lookahead, Oct 10)."""
        groups: dict[str, list[ShadowTrade]] = {"steady": [], "choppy": []}
        for t in self.trades:
            if (not t.closed or t.entry_ts is None or now - t.ts > days * 86400
                    or self.rule_skips(t)):
                continue
            off = t.features.get("off_high_pre_pct")
            if off is None:
                continue
            groups["steady" if off <= cut_pct else "choppy"].append(t)
        if sum(len(v) for v in groups.values()) < 10:
            return None
        cells = []
        for name, rows in groups.items():
            if rows:
                rets = [t.ret_pct for t in rows]
                grad = sum(t.graduated_at is not None for t in rows) / len(rows)
                cells.append(f"{name} {len(rows)}: {statistics.mean(rets):+.1f}% a trade (typical "
                             f"{statistics.median(rets):+.1f}%), {grad:.0%} graduated")
        return (f"  steady vs choppy at the buy (within {cut_pct:g}% of its 30-minute high or not), last {days:.0f} days: "
                + "; ".join(cells) + "   [Oct replay without lookahead: no difference (-7 points, 90% -33 to +17); "
                "Oct 8-10's line read the price a minute after the buy]")

    def entry_rule_lines(self, now: float, days: float = 14.0) -> list[str]:
        """Ideas #191: first sight vs looking again at +15 s vs the minute close, replayed on our own shadow trades'
        price paths over the last `days` (the research's comparison, kept checking on fresh coins)."""
        n, per_rule = self.entry_rule_stats(now, days)
        if n < 5:
            return []
        out = [f"  entry rules on {n} of our own shadow trades (last {days:.0f} days, price paths; a skip counts 0; "
               f"first sight fills {ENTRY_REACT_S:.0f} s after the touch, like the bot's scan):"]
        for r in ENTRY_RULES:
            vals = per_rule[r]
            bought = [x for x in vals if x is not None]
            per_coin = sum(bought) / len(vals)
            line = f"    {r:20} {per_coin:+6.1f}% a coin, bought {len(bought)}"
            if bought:
                line += (f", {statistics.mean(bought):+.1f}% a trade (typical {statistics.median(bought):+.1f}%), "
                         f"jackpots (3x+) {sum(x >= 200 for x in bought)}")
            out.append(line)
        out.append("    [history #219: the look buys 10 of 72 jackpots, first sight in 7 s 32, in 1 s 63, yet first sight "
                   "lost to the look in 2 of 3 periods even in 1 s: it also buys the spikes that crash]")
        return out

    def boost_health_line(self, now: float, days: float = 7.0) -> str | None:
        """Ideas #231: is the BOOST itself still working, on our own coins? The share that graduated after the buy,
        the price 300 s after graduation against the graduation price (stored price paths), the share at 2x+, and
        how many held coins pump.fun gave no buyback (boost_mode NONE)."""
        rows = [t for t in self.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= days * 86400
                and not self.rule_skips(t)]
        if len(rows) < 10:
            return None
        grad = [t for t in rows if t.graduated_at is not None]
        line = f"  BOOST health, last {days:.0f} days: {len(grad)} of {len(rows)} bought coins graduated ({len(grad) / len(rows):.0%})"
        mults = []
        for t in grad:
            data = self.store.path_get(t.mint) if self.store is not None else None
            if not data or not data.get("path"):
                continue
            t0 = data.get("t0", t.ts)
            pts = [(t0 + s, p) for s, p in data["path"] if p]
            before = [p for ts, p in pts if ts <= t.graduated_at + 300]
            if before and pts[-1][0] >= t.graduated_at + 300:
                mults.append(before[-1] / GRAD_PRICE_SOL)
        if mults:
            line += (f"; 300 s after graduating the price was {statistics.median(mults):.2f}x the graduation price "
                     f"(median), {sum(m >= 2 for m in mults) / len(mults):.0%} at 2x+ ({len(mults)} with a price path)")
        seen = [t.features["boost_mode_seen"] for t in grad if isinstance(t.features.get("boost_mode_seen"), dict)]
        if seen:
            none = sum("NONE" in s and "IN_PROGRESS" not in s and "COMPLETED" not in s for s in seen)
            line += f"; no buyback (boost_mode NONE) on {none} of {len(seen)} held coins"
        pools = [t.features["pool_virtual_sol"] for t in grad if "pool_virtual_sol" in t.features]
        if pools:
            line += (f"; the pool's BOOST {statistics.median(pools):.3f} SOL (median of {len(pools)}, normal "
                     f"{POOL_BOOST_SOL:g})")
        return line + ("   [Oct 4-5, every coin with the buyback: 0.92x at 300 s (median), 14% at 2x+; Sept: 10-14% at "
                       "2x+; the coins our rule buys graduate 84-90% (called), 74% (every new coin)]")

    def buyback_line(self, closed_positions, now: float, days: float = 7.0) -> str | None:
        """Ideas #287: is pump.fun's buyback still running when we sell? Solana's slots got shorter (250 ms since
        Sept 18, 200 ms planned for Oct 9): if the agent counts its rhythm in slots, the 17.58 SOL is spent sooner and
        the 300 s sale can come after it. For held coins that graduated: pump.fun's status (boost_mode, read every 10 s
        until our sale) at the 300 s sale, how many sold earlier because it said COMPLETED or NONE
        (sell_when_boost_done), and how long after graduation the bot first saw COMPLETED (boost_mode_seen on the
        shadow twin). The bot stops reading at its sale, so an end after it is never seen: the median is of the
        early ends only, and the hybrid's g+30 sales say nothing about the end."""
        seen = {t.mint: t.features["boost_mode_seen"] for t in self.trades
                if isinstance(t.features.get("boost_mode_seen"), dict)}
        at_sale: dict[str, int] = {}
        early: dict[str, int] = {}
        hybrid, done_s = 0, []
        for r in closed_positions:
            if r["strategy"] != "boost" or unwatched(r) or now - (r["closed_at"] or 0.0) > days * 86400:
                continue
            d = position_data(r)
            if d.get("migrated_at") is None:
                continue   # never graduated while we held it
            why = r["exit_reason"] or ""
            kind, mode = exit_kind(why), d.get("boost_mode") or "not read"
            if kind in ("300 s sale", "agent-timed") or why.startswith(("BOOST sale without a fresh price",
                                                                        "graduated ")):   # the sale's fallbacks
                at_sale[mode] = at_sale.get(mode, 0) + 1
            elif kind == "buyback done":
                early[mode] = early.get(mode, 0) + 1
            elif kind == "hybrid":
                hybrid += 1
            else:
                continue
            s = (seen.get(r["mint"]) or {}).get("COMPLETED")
            if s is None and kind == "buyback done" and mode == "COMPLETED" and r["closed_at"]:
                s = r["closed_at"] - d["migrated_at"]   # no shadow twin: the sale followed the read within seconds
            if s is not None:
                done_s.append(float(s))
        n = sum(at_sale.values()) + sum(early.values()) + hybrid
        if not n:
            return None
        line = f"  buyback at our sale, {n} held coins that graduated (last {days:.0f} days): "
        if at_sale:
            line += (f"at the 300 s sale {at_sale.get('IN_PROGRESS', 0)} still IN_PROGRESS, "
                     f"{at_sale.get('COMPLETED', 0)} COMPLETED"
                     + "".join(f", {v} {k}" for k, v in sorted(at_sale.items())
                               if k not in ("IN_PROGRESS", "COMPLETED")))
        else:
            line += "none reached the 300 s sale"
        if early:
            line += "; sold before it because pump.fun said: " + ", ".join(f"{k} {v}" for k, v in sorted(early.items()))
        if done_s:
            line += (f"; COMPLETED first seen {statistics.median(done_s):.0f} s after graduation (median of "
                     f"{len(done_s)}, {min(done_s):.0f}-{max(done_s):.0f} s; read every 10 s, only until our sale)")
        if hybrid:
            line += f"; {hybrid} sold by the hybrid at g+30 (not followed after)"
        return line + ("   [Sept 26, 12 coins: still IN_PROGRESS at 290-356 s, COMPLETED first seen at 338-393 s; "
                       "early October's tapes: the agent bought ~0.58 SOL every ~10-12 s for ~5 min]")

    def pool_open_line(self, closed_positions, now: float, days: float = 14.0) -> str | None:
        """Ideas #286: how high each new pool opened. Since pump.fun's Oct 8 release the buy that completes a curve
        can keep buying into the new pool at its opening price ("synthetic migration"), so a pool can open above the
        graduation price. Held coins' paper results split at POOL_OPEN_HIGH_X by the first on-chain pool price the
        bot read after graduation (Position.pool_open_x; reads later than POOL_OPEN_LATE_S left out), and, of those
        the hybrid exit judged, how many it sold. The first read comes a few seconds in (the curve's end is noticed
        on a 2 s poll, then pump.fun is asked for the pool), after the pool's first trades: near the opening, not it."""
        rows, late = [], 0
        for r in closed_positions:
            if r["strategy"] != "boost" or not r["entry_sol"] or unwatched(r) \
                    or now - (r["closed_at"] or 0.0) > days * 86400:
                continue
            d = position_data(r)
            x, s = d.get("pool_open_x"), d.get("pool_open_s")
            if x is None or s is None:
                continue
            if s > POOL_OPEN_LATE_S:
                late += 1
                continue
            sold = exit_kind(r["exit_reason"] or "") == "hybrid"
            judged = sold or bool(d.get("hybrid_held") or d.get("hybrid_sell"))   # the hybrid was on for it
            rows.append((x, s, (r["pnl_sol"] or 0.0) / r["entry_sol"] * 100, judged, sold))
        if not rows and not late:
            return None
        line = f"  pool opening (first pool price after graduation over the graduation price), last {days:.0f} days: "
        if rows:
            line += (f"{len(rows)} held coins, read {statistics.median(r[1] for r in rows):.0f} s after graduation, "
                     f"opened at {statistics.median(r[0] for r in rows):.2f}x (medians)")
            for label, grp in ((f"{POOL_OPEN_HIGH_X:g}x+", [r for r in rows if r[0] >= POOL_OPEN_HIGH_X]),
                               (f"under {POOL_OPEN_HIGH_X:g}x", [r for r in rows if r[0] < POOL_OPEN_HIGH_X])):
                rets = [r[2] for r in grp]
                line += f"; {label} {len(grp)}"
                if rets:
                    line += f": {statistics.mean(rets):+.1f}% a trade (typical {statistics.median(rets):+.1f}%)"
                judged = [r for r in grp if r[3]]
                if judged:
                    line += f", the hybrid sold {sum(r[4] for r in judged)} of {len(judged)}"
        else:
            line += "no held coin read in time"
        if late:
            line += f"; {late} first read later than {POOL_OPEN_LATE_S:.0f} s left out"
        return line + ("   [before pump.fun's Oct 8 release a pool opened at the curve's last price, 1.0x; since "
                       "then the buy that completes a curve can keep buying into it (#286)]")

    def jackpot_lines(self, now: float) -> list[str]:
        """Ideas #248: the big winners, counted. They are the strategy (our first week's 3x+ trades made more than its
        whole profit), so they're tracked over the long run, never trimmed: the last 30 days and all time."""
        cut = self.cfg.min_climb_avg_buy_sol
        out = []
        for label, days, pool in (("last 30 days", 30.0, self.trades), ("all time", None, self.all_trades())):
            rows = [t for t in pool if t.closed and t.exit_ts is not None and not self.rule_skips(t)
                    and (days is None or now - t.exit_ts <= days * 86400)]
            if not rows:
                continue
            rets = [t.ret_pct for t in rows]
            n = len(rows)
            cells = ", ".join(f"{lab} {sum(r >= x for r in rets)}" for x, lab in ((100, "2x+"), (200, "3x+"),
                                                                               (400, "5x+"), (900, "10x+")))
            best = max(rows, key=lambda t: t.ret_pct)
            total = sum(rets)
            share = sum(r for r in rets if r >= 200) / total * 100 if total > 0 else None
            out.append(f"  jackpots, {label}: {n} trades: {cells} ({sum(r >= 900 for r in rets) / n * 100:.1f} per 100 "
                       f"at 10x+); biggest {best.ret_pct:+.0f}% ({best.symbol}, "
                       f"{datetime.fromtimestamp(best.ts, tz=timezone.utc):%b %d})"
                       + (f"; the 3x+ trades made {share:.0f}% of the total" if share is not None else ""))
        if out:
            out.append("    [history and our first week: 3x+ 2-6 per 100 trades, 1000%+ ~0.4 per 100 (2 of 405 in "
                       "Jul-Sep, SI +1,593% of 169 in our first week): at ~24 trades a day, 1-3 a month]")
        return out

    def capture_line(self, now: float, days: float = 7.0) -> str | None:
        """Ideas #249: more trades means more jackpots, so how many graduations did the scanner see coming? Every
        graduation arrives on PumpPortal's migration feed; a caught one had a shadow trade before it graduated."""
        if self.store is None:
            return None
        grads = {r["mint"]: r["ts"] for r in self.store.query(
            "SELECT mint, ts FROM events WHERE kind = 'graduation' AND ts >= ?", (now - days * 86400,)) if r["mint"]}
        if len(grads) < 20:
            return None
        seen = {t.mint: t.ts for t in self.all_trades()}
        caught = sum(1 for m, g in grads.items() if m in seen and seen[m] <= g)
        share = caught / len(grads)
        return (f"  scanner capture, last {days:.0f} days: {caught} of {len(grads)} graduations were BOOST triggers "
                f"before they graduated ({share:.0%})   [Oct 4-5: only ~33% of graduations climbed like our coins "
                f"(the rest one-buy launches, Mayhem, USDC pairs), so ~{min(share / 0.33, 1.0):.0%} of the catchable "
                f"ones; under ~70% means a better scanner would buy more lottery tickets]")

    def daily_lines(self, now: float, days: int = 7) -> list[str]:
        """Ideas #242: the last `days` UTC days of closed shadow trades (as the rule buys them), one line a day, to
        see whether a week is one lucky day."""
        cut = self.cfg.min_climb_avg_buy_sol
        # from a UTC midnight: today so far and the days - 1 before it, each whole (7 x 24 h grouped by date showed
        # an 8th, half day as a quiet one; report audit, Oct 11)
        start = now - now % 86400 - (days - 1) * 86400
        by_day: dict[str, list[ShadowTrade]] = {}
        for t in self.trades:
            if t.closed and t.exit_ts is not None and t.exit_ts >= start and not self.rule_skips(t):
                by_day.setdefault(datetime.fromtimestamp(t.exit_ts, tz=timezone.utc).strftime("%a %b %d"), []).append(t)
        if not by_day:
            return []
        out = [f"  by day (UTC), last {days} days: trades, graduated, average, typical, jackpots (3x+)"]
        for day, rows in sorted(by_day.items(), key=lambda kv: min(t.exit_ts for t in kv[1])):
            rets = [t.ret_pct for t in rows]
            grad = sum(t.graduated_at is not None for t in rows) / len(rows)
            out.append(f"    {day}: {len(rows):3d} trades, {grad:4.0%} graduated, {statistics.mean(rets):+7.1f}%, "
                       f"typical {statistics.median(rets):+6.1f}%, jackpots {sum(r >= 200 for r in rets)}")
        return out

    def version_lines(self, now: float, paper_rows: list | None = None, days: float = 30.0) -> list[str]:
        """Ideas #226: results by the code version that recorded them, so a test that spans an update can be read
        both ways. Trades from before the stamping are "older"."""
        groups: dict[str, list[float]] = {}
        grads: dict[str, list[bool]] = {}
        first: dict[str, float] = {}
        for t in self.trades:
            if t.closed and t.exit_ts is not None and now - t.exit_ts <= days * 86400:
                v = t.features.get("code_version") or "older"
                groups.setdefault(v, []).append(t.ret_pct)
                grads.setdefault(v, []).append(t.graduated_at is not None)
                first[v] = min(first.get(v, t.ts), t.ts)
        if not any(v != "older" for v in groups):
            return []
        out = [f"  by code version (last {days:.0f} days), each with its date and what it changed: the trades of one version"
               f" are never mixed with another's here; `memebot report --since YYYY-MM-DD` keeps the rest of the report to"
               f" one stretch"]
        paper: dict[str, list[float]] = {}
        for r in paper_rows or []:
            try:
                v = json.loads(r["data"] or "{}").get("code_version") or "older"
            except (ValueError, TypeError):
                v = "older"
            if r["entry_sol"]:
                paper.setdefault(v, []).append((r["pnl_sol"] or 0.0) / r["entry_sol"] * 100)
        for v in sorted(groups, key=lambda v: first[v]):
            rets, g = groups[v], grads[v]
            since = datetime.fromtimestamp(first[v], tz=timezone.utc).strftime("%b %d")
            line = (f"    {v:8} from {since}: {len(rets)} shadow trades, {statistics.mean(rets):+.1f}% average, "
                    f"{sum(g) / len(g):.0%} graduated")
            if paper.get(v):
                line += f"; {len(paper[v])} paper trades, {statistics.mean(paper[v]):+.1f}% average"
            what = describe_commit(v)
            out.append(line + (f"\n             ({what})" if what else ""))
        return out

    def realistic_cost_line(self, now: float, days: float = 7.0) -> str | None:
        """Ideas #218 / #268: the last `days` of closed shadow trades re-scored at audited costs, next to the book's
        own conservative model (which the scorecard and the live gate keep using). Second-by-second results where
        replayed (their prices are the ones the audit checked against real fills), else the candles'."""
        c0, c1 = self.costs, self.realistic_costs
        if c0 is None or c1 is None:
            return None
        rows = [t for t in self.trades if t.closed and t.exit_ts is not None and t.ret_pct is not None
                and now - t.exit_ts <= days * 86400 and not self.rule_skips(t)]
        if len(rows) < 5:
            return None
        rets = sorted(c1.renet(c0, self.result(t), t.graduated_at is not None) for t in rows)
        ticks = sum(t.tick_ret_pct is not None for t in rows)
        rest = statistics.mean(rets[:-3]) if len(rets) > 3 else float("nan")
        return (f"  at audited costs (#268: the fees as charged, no slippage padding, {REALISTIC_PRIORITY_FEE_SOL:g} SOL "
                f"priority fee; {c1.round_trip_pct:.1f}% a round trip vs {c0.round_trip_pct:.1f}% in the book, which "
                f"reads ~4 points a trade low): {len(rets)} trades ({ticks} second by second) average "
                f"{statistics.mean(rets):+.1f}%, typical {statistics.median(rets):+.1f}%, without the best 3 {rest:+.1f}%")

    def _call_inputs(self, t: ShadowTrade) -> list:
        """What a stored 1-second call depends on: the graduation time and today's hybrid and sale settings."""
        return [round(t.graduated_at or 0.0, 3), self.hybrid_at_s, self.hybrid_hold_x, self.exit_after_s]

    def _call_usable(self, t: ShadowTrade, call) -> bool:
        """A stored 1-second call this book can use (fourth review, Oct 20: version 2's first records had no "seen" or
        "fill", and reusing one stopped the scoring loop; a call is also only good for the graduation time and the
        settings it was made under). Version 3 records its inputs. A version-2 "sell" still counts when its call
        follows from what it saw under today's settings: its result was already priced on 1-second prices."""
        if not isinstance(call, dict) or not t.entry_price:
            return False
        kind, v = call.get("call"), call.get("v")
        if v == HYBRID_1S_VERSION:
            need = {"sell": ("seen", "fill"), "hold": ("seen", "sale"), "late": ("sale",)}.get(kind)
            return (need is not None and all(call.get(k) is not None for k in need)
                    and call.get("in") == self._call_inputs(t))
        return (v == 2 and kind == "sell" and call.get("seen") is not None and call.get("fill") is not None
                and call["seen"] < self.hybrid_hold_x * GRAD_PRICE_SOL
                and self.hybrid_at_s <= (call.get("at_s") or -1.0) <= self.hybrid_at_s + HYBRID_LATE_S)

    def _seconds_result(self, t: ShadowTrade) -> tuple[float, str, str] | None:
        """The policy result from a stored 1-second call (hybrid_seconds_once), or None: both the hybrid's sale and a
        kept coin's fixed sale priced on the same 1-second prices, with the same fill rule."""
        call = t.features.get("hybrid_1s")
        if not self._call_usable(t, call):
            return None
        c = self.costs

        def net(px: float) -> float:
            return (px / t.entry_price * (1 - c.buy_pct / 100) * (1 - c.sell_amm_pct / 100) - c.fixed_pct / 100 - 1) * 100
        sale = f"sold {self.exit_after_s:g}s after graduation (1 s)"
        if call["call"] == "sell":
            return net(call["fill"]), (f"hybrid exit: {call['seen'] / GRAD_PRICE_SOL:.2f}x {call['at_s']:g}s after "
                                       f"graduation, under {self.hybrid_hold_x:g}x (1 s)"), "seconds"
        if call["call"] == "hold":
            return (net(call["sale"]), f"held past {self.hybrid_at_s:g}s ({call['seen'] / GRAD_PRICE_SOL:.2f}x, 1 s), "
                    + sale, "seconds")
        return (net(call["sale"]), f"held: no pool price by {self.hybrid_at_s + HYBRID_LATE_S:g}s (1 s), " + sale,
                "seconds")

    async def hybrid_seconds_once(self, now: float, max_n: int = 2) -> int:
        """The hybrid's g+30 call, again on 1-second prices, for the trades policy_once could only score on 1-minute
        candles (outside review, Oct 19: the candle score reads the price at g+30 between the minute's open and its
        CLOSE, ~30 s ahead; on 364 replayed graduates that flattered the hybrid by +2.2 points a graduate and changed the
        call on 12%). Judged as the paper bot judges it (hybrid_on_seconds). One small request a trade; a trade whose
        seconds can't be read keeps its candle score. Returns how many were rescored.
        Oct 19, second review: version 1 asked for the candles with beforeTs in milliseconds (the API takes seconds, so
        it answered with the coin's newest candles, days later, and most trades kept their candle score), read a
        candle's close at its own timestamp (its start: ~1 s ahead) and judged the last price before g+30 where paper
        takes the first quote from g+30 on. Version-1 scores are scored again."""
        api, key = self.record_api, self.policy_key
        if api is None or not hasattr(api, "get") or not key or self.costs is None:
            return 0
        for t in self.trades:   # scores from a call that can't be used now: back to the candle score, then again below
            if t.policy_src == "seconds" and not self._call_usable(t, t.features.get("hybrid_1s")):
                t.policy_key = ""
        # only trades whose fixed sale came from the same candle replay as their entry price (no tick replay). Attempts
        # count per method version (third review, Oct 20: version 1's three failed tries, asked in the wrong units,
        # left trades on their candle score for good)
        tries = f"hybrid_1s_tries_v{HYBRID_1S_VERSION}"
        todo = [t for t in self.trades if t.closed and t.policy_key == key and t.policy_src == "candles"
                and t.tick_ret_pct is None and t.graduated_at is not None and t.entry_price
                and now >= t.graduated_at + self.exit_after_s + TICK_DELAY_S + 60
                and t.features.get(tries, 0) < 3][:max_n]
        done = 0
        for t in todo:
            t.features[tries] = t.features.get(tries, 0) + 1
            g = t.graduated_at
            # through the fixed sale's fill: at most one candle a second from g-60, so 400 always reach back to g-60
            before = g + max(self.exit_after_s, self.hybrid_at_s + HYBRID_LATE_S) + TICK_DELAY_S + 2
            try:   # the newest `limit` candles before beforeTs (seconds; createdTs, in ms, doesn't page)
                rows = await api.get(f"/v2/coins/{t.mint}/candles", params={
                    "interval": "1s", "currency": "SOL", "limit": 400,
                    "createdTs": int((g - 60) * 1000), "beforeTs": int(before)})
                closes = sorted((int(x["timestamp"]) / 1000, float(x["close"])) for x in rows or [] if x.get("close"))
            except Exception as exc:
                log.debug("hybrid seconds for %s: %s", t.symbol, exc)
                continue
            call = hybrid_on_seconds(closes, g, self.hybrid_at_s, self.hybrid_hold_x, sale_s=self.exit_after_s)
            if call is None:   # the answer doesn't reach back to graduation: no reading (tried again, 3 times at most)
                t.features["hybrid_1s_miss"] = "no candles" if not closes else "starts after graduation"
                self._persist([t])
                continue
            # held, or no pool price by g+60 (which paper holds too): the fixed sale, on the same prices
            t.features["hybrid_1s"] = {"v": HYBRID_1S_VERSION, **{k: call[k] for k in ("call", "at_s", "carried")},
                                       "seen": call["seen"], "fill": call["fill"], "sale": call.get("sale"),
                                       "in": self._call_inputs(t)}
            scored = self._seconds_result(t)
            if scored is None:   # a sale price the answer couldn't give: the candle score stays
                self._persist([t])
                continue
            res, why, src = scored
            t.policy_ret_pct, t.policy_reason, t.policy_src = round(res, 3), why, src
            self._persist([t])
            done += 1
        return done

    async def runners_once(self, now: float, max_n: int = 1) -> int:
        """Ideas #249: for closed winners, read pump.fun's 1-second candles to 900 s after graduation (one request,
        the endpoint isn't rate-limited) and keep what "let it run" would have sold at. Measured, never traded."""
        api = self.record_api
        if api is None or not hasattr(api, "get"):
            return 0
        todo = [t for t in self.trades if t.closed and t.ret_pct is not None and t.ret_pct >= 60 and t.entry_price
                and t.graduated_at is not None and now >= t.graduated_at + RUNNER_UNTIL_S + 60
                and "runner" not in t.features and t.features.get("runner_tries", 0) < 3]
        done = 0
        for t in todo[:max_n]:
            t.features["runner_tries"] = t.features.get("runner_tries", 0) + 1
            try:
                rows = await api.get(f"/v2/coins/{t.mint}/candles", params={
                    "interval": "1s", "currency": "SOL", "limit": 1000,
                    "createdTs": int((t.graduated_at - 60) * 1000), "beforeTs": int(t.graduated_at + RUNNER_UNTIL_S)})
                candles = sorted({int(x["timestamp"]) / 1000: [int(x["timestamp"]) / 1000, float(x["close"])]
                                  for x in rows or []}.values())
            except Exception as exc:
                log.debug("runner candles failed for %s: %s", t.mint, exc)
                continue
            res = runner_exit(candles, t.graduated_at, t.entry_price)
            if res is not None:
                self.add_features(t, {"runner": {"sale": round(res[0], 4),
                                                 "run": round(res[1], 4) if res[1] is not None else None}})
                done += 1
        return done

    def runner_line(self, now: float, days: float = 30.0) -> str | None:
        """Ideas #249 on our own coins: holding the 2x+ winners with a trailing stop instead of selling at 300 s."""
        rows = [t for t in self.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= days * 86400
                and not self.rule_skips(t)]
        held = [t.features["runner"] for t in rows if isinstance(t.features.get("runner"), dict)
                and t.features["runner"].get("run") is not None]
        if len(rows) < 20 or len(held) < 3:
            return None
        gain = sum((r["run"] - r["sale"]) * 100 for r in held) / len(rows)
        return (f"  let winners run (#249, measured, not traded), last {days:.0f} days: {len(held)} of {len(rows)} trades "
                f"were {RUNNER_MIN_MULT:g}x+ at the sale; holding them with a {RUNNER_TRAIL:.0%} trailing stop would have "
                f"sold at {statistics.mean(r['run'] for r in held):.2f}x instead of "
                f"{statistics.mean(r['sale'] for r in held):.2f}x: {gain:+.1f} points a trade over all {len(rows)}   "
                f"[Oct 4-5: +6.5 a trade; the next day, out of sample: -2.8]")

    def dead_coin_line(self, now: float, days: float = 14.0) -> str | None:
        """Ideas #217 and #266, measured before either may trade: selling a coin once it has stayed X% below our entry
        for Y seconds, on our own closed trades' stored price paths, against holding as today, for the fast rule
        (DEAD_COIN_PCT / DEAD_COIN_S) and the slot rule (SLOT_DEAD_PCT / SLOT_DEAD_S, also how many minutes of a
        BOOST slot it would have freed). A graduate with no path counts 0; a coin that never graduated and has no
        path yet is left out and counted."""
        if self.store is None:
            return None
        rules = ((DEAD_COIN_PCT, DEAD_COIN_S, "#217", "[history: +2.2 / +5.0 / +0.6; October: sold 8% of graduates]"),
                 (SLOT_DEAD_PCT, SLOT_DEAD_S, "#266, frees slots",
                  "[October: -0.6 a trade, noise ±3; sold 2 of 288 graduates]"))
        c = self.costs
        out: list[str] = []
        for pct, hold_s, tag, note in rules:
            diffs: list[float] = []
            freed: list[float] = []
            sold = sold_grad = no_path = 0
            for t in self.trades:
                if (not t.closed or t.ret_pct is None or not t.entry_price or now - t.ts > days * 86400
                        or self.rule_skips(t)):
                    continue
                data = self.store.path_get(t.mint)
                if not data or not data.get("path"):
                    if t.graduated_at is not None:
                        diffs.append(0.0)
                        freed.append(0.0)
                    else:
                        no_path += 1
                    continue
                until = t.graduated_at if t.graduated_at is not None else (t.exit_ts or now)
                hit = dead_coin_sale(data["path"], data.get("t0", t.ts), t.entry_ts or t.ts, t.entry_price, until,
                                     pct=pct, hold_s=hold_s)
                if hit is None:
                    diffs.append(0.0)
                    freed.append(0.0)
                    continue
                px = hit[1]
                ret = ((px / t.entry_price * (1 - c.buy_pct / 100) * (1 - c.sell_curve_pct / 100) - c.fixed_pct / 100
                        - 1) * 100 if c is not None else (px / t.entry_price - 1) * 100)
                diffs.append(ret - t.ret_pct)
                freed.append(max(0.0, ((t.exit_ts or now) - hit[0]) / 60) if t.graduated_at is None else 0.0)
                sold += 1
                sold_grad += t.graduated_at is not None
            if len(diffs) < 5:
                continue
            noise = 2 * statistics.stdev(diffs) / len(diffs) ** 0.5
            line = (f"  dead-coin exit ({tag}: sell once {pct:.0f}% below our entry for {hold_s:.0f} s), on "
                    f"{len(diffs)} of our own trades (last {days:.0f} days): {statistics.mean(diffs):+.1f} points a trade "
                    f"vs holding (noise ±{noise:.1f}); it would have sold {sold}, {sold_grad} of which graduated anyway")
            if hold_s >= 60:
                line += f"; it frees {statistics.mean(freed):.0f} slot-minutes a trade"
            if no_path:
                line += f"; {no_path} coins that never graduated have no price path yet"
            out.append(line + "   " + note)
        return "\n".join(out) or None

    def exit_timing_line(self, now: float, days: float = 14.0,
                         times=(15, 30, 240, 270, 285, 315, 330, 360)) -> str | None:
        """Ideas #210: selling earlier or later than `exit_after_s` after graduation, on our own coins' stored price
        paths (one price a second, kept to 2 minutes past the sale). pump.fun's buyback (~17.6 SOL in ~30 buys)
        runs for the first ~5.5 minutes and BOOST farmers sell around 300 s; 1-minute candles couldn't time this.
        Points a trade against today's sale, with two standard errors. 15 and 30 s (#261): on October's replay a
        sale 30 s after graduation made about the same on average with a third of the spread."""
        if self.store is None:
            return None
        diffs: dict[int, list[float]] = {t: [] for t in times}
        hybrid: list[float] = []   # #265: sell at g+30 unless the coin is already at 1.1x the graduation price
        early: list[float] = []    # the same judged at g+15: ~+2 points on October's candles, within noise (Oct 10)
        for t in self.trades:
            if (not t.closed or t.graduated_at is None or t.reason != "sold into BOOST"
                    or now - t.ts > days * 86400):
                continue
            data = self.store.path_get(t.mint)
            if not data or not data.get("path"):
                continue
            data.setdefault("t0", t.ts)

            def at(x: float, data=data) -> float | None:
                return path_known_price(data, x)

            base = at(t.graduated_at + self.exit_after_s + TICK_DELAY_S)
            if not base:
                continue
            gross = 1 + (t.ret_pct or 0.0) / 100 + (self.costs.fixed_pct / 100 if self.costs else 0.0)
            for s in times:
                p = at(t.graduated_at + s + TICK_DELAY_S)
                if p:
                    diffs[s].append((p / base - 1) * gross * 100)
            for at_s, out in ((HYBRID_AT_S, hybrid), (HYBRID_EARLY_S, early)):
                seen = at(t.graduated_at + at_s)
                if seen:
                    p = base if seen >= HYBRID_HOLD_X * GRAD_PRICE_SOL else at(t.graduated_at + at_s + TICK_DELAY_S)
                    if p:
                        out.append((p / base - 1) * gross * 100)
        n = max((len(v) for v in diffs.values()), default=0)
        if n < 5:
            return None
        cells = []
        for s, v in diffs.items():
            if len(v) > 1:
                se = statistics.stdev(v) / len(v) ** 0.5
                cells.append(f"{s} s {statistics.mean(v):+.1f} (±{2 * se:.1f})")
        for at_s, vals in ((HYBRID_AT_S, hybrid), (HYBRID_EARLY_S, early)):
            if len(vals) > 1:
                se = statistics.stdev(vals) / len(vals) ** 0.5
                cells.append(f"{at_s:.0f} s unless {HYBRID_HOLD_X:g}x+ {statistics.mean(vals):+.1f} (±{2 * se:.1f})")
        return (f"  selling at other times after graduation, on {n} of our own coins' price paths, points a trade vs "
                f"{self.exit_after_s:.0f} s: " + ", ".join(cells))

    def spike_exit_line(self, now: float, days: float = 14.0) -> str | None:
        """Ideas #281, measured, not traded: before the 300 s sale, (a) take profit once the price reaches SPIKE_TP_X
        times our entry, (b) the same plus, once it has reached SPIKE_ARM_X, sell when it falls SPIKE_TRAIL from its
        high. On our own coins' stored price paths, filled TICK_DELAY_S after the moment that set it off; coins where
        nothing fires count 0. October's replay (402 of the rule's buys): +1.9 and +2.8 points a trade, positive in
        both halves, but from only 8 and 14 coins and the best of 11 rules tried."""
        if self.store is None:
            return None
        res: dict[str, list[float]] = {"tp": [], "trail": []}
        fired = {"tp": 0, "trail": 0}
        for t in self.trades:
            if (not t.closed or t.graduated_at is None or t.reason != "sold into BOOST" or not t.entry_price
                    or now - t.ts > days * 86400):
                continue
            data = self.store.path_get(t.mint)
            if not data or not data.get("path"):
                continue
            data.setdefault("t0", t.ts)

            def at(x: float, data=data) -> float | None:
                return path_known_price(data, x)

            sale_t = t.graduated_at + self.exit_after_s
            base = at(sale_t + TICK_DELAY_S)
            if not base:
                continue
            gross = 1 + (t.ret_pct or 0.0) / 100 + (self.costs.fixed_pct / 100 if self.costs else 0.0)
            start = (t.entry_ts or t.ts) + TICK_DELAY_S
            known0 = math.ceil(data["t0"]) + 1   # a trade is known once its second is over (path_known_price)
            seen = [(known0 + s, p) for s, p in data["path"] if p and start <= known0 + s < sale_t]
            hit_tp = next((x for x, p in seen if p >= SPIKE_TP_X * t.entry_price), None)
            hit_trail, high = None, 0.0
            for x, p in seen:
                if p >= SPIKE_TP_X * t.entry_price:
                    hit_trail = x
                    break
                high = max(high, p)
                if high >= SPIKE_ARM_X * t.entry_price and p <= high * (1 - SPIKE_TRAIL):
                    hit_trail = x
                    break
            for name, hit in (("tp", hit_tp), ("trail", hit_trail)):
                fill = at(hit + TICK_DELAY_S) if hit is not None else None
                res[name].append((fill / base - 1) * gross * 100 if fill else 0.0)
                fired[name] += fill is not None
        if len(res["tp"]) < 5:
            return None

        def cell(v: list[float]) -> str:
            se = statistics.stdev(v) / len(v) ** 0.5 if len(v) > 1 else 0.0
            return f"{statistics.mean(v):+.1f} (±{2 * se:.1f})"
        return (f"  spike exits before the {self.exit_after_s:.0f} s sale (#281, measured, not traded), on "
                f"{len(res['tp'])} of our own coins, points a trade vs the sale: take profit at {SPIKE_TP_X:g}x "
                f"{cell(res['tp'])}, sold {fired['tp']}; once {SPIKE_ARM_X:g}x sell on a {SPIKE_TRAIL:.0%} drop or at "
                f"{SPIKE_TP_X:g}x {cell(res['trail'])}, sold {fired['trail']}   [October replay: +1.9 / +2.8 from 8 and 14 "
                f"of 402 buys]")

    def ticks_vs_candles(self, now: float, days: float = 14.0) -> str | None:
        """How far the 1-minute candle replay (which the switch uses) is from the second-level one."""
        pairs = [(t.tick_ret_pct, t.ret_pct) for t in self.trades
                 if t.closed and t.tick_ret_pct is not None and now - t.ts <= days * 86400]
        if not pairs:
            return None
        tick, candle = statistics.mean(p[0] for p in pairs), statistics.mean(p[1] for p in pairs)
        stops = [t for t in self.trades if t.tick_ret_pct is not None and now - t.ts <= days * 86400
                 and t.reason == "stop"]
        line = (f"  second-by-second replay (2 s reaction) of {len(pairs)} shadow trades: avg {tick:+.1f}% vs "
                f"{candle:+.1f}% on 1-minute candles (gap {tick - candle:+.1f} points)")
        if stops:
            line += (f"; stops filled at {statistics.mean(t.tick_ret_pct for t in stops):+.0f}% on average, "
                     f"not {statistics.mean(t.ret_pct for t in stops):+.0f}%")
        return line

    def all_trades(self, since: float = 0.0) -> list[ShadowTrade]:
        """Every shadow trade ever recorded (the store's full history, or memory without a store); with `since`, the
        ones triggered from then on."""
        if self.store is None:
            return [t for t in self.trades if t.ts >= since]
        # Oct 26, round 4: `memebot report` parsed the whole book three times (certification, jackpots, capture), 1.3 s
        # each at 180 days. Any write since, on this connection or another (data_version), parses it again.
        conn = getattr(self.store, "conn", None)
        mark = (conn.total_changes, conn.execute("PRAGMA data_version").fetchone()[0]) \
            if self.history_cache and conn is not None and not since else None
        by_mint: dict[str, ShadowTrade] = {}
        mem = {t.mint: t for t in self.trades if t.ts >= since}   # memory is at least as fresh as the store
        if mark is not None and self._history is not None and self._history[0] == mark:
            by_mint.update(self._history[1])
        elif mem and mark is None and hasattr(self.store, "shadow_mints"):
            # Nov 29 (the owner's doctor: the event loop stalled up to 32.7 s, most often in shadow_load): the bot's
            # certification asked for the last days' trades every 30 s, and the whole journal's rows were read and
            # decoded each time although memory holds them all (the last 30 days) and wins over them below. Only the
            # rows memory lacks are read now; the same trades, in the same order
            keep = self.store.shadow_mints(since)
            got: dict[str, ShadowTrade] = {}
            for d in self.store.shadow_get([m for m in keep if m not in mem]):
                try:
                    got[d["mint"]] = ShadowTrade(**d)
                except (TypeError, KeyError):
                    continue
            for m in keep:
                t = mem[m] if m in mem else got.get(m)
                if t is not None:
                    by_mint[m] = t
        else:
            for d in self.store.shadow_load(since):
                try:
                    by_mint[d["mint"]] = ShadowTrade(**d)
                except (TypeError, KeyError):
                    continue
            if mark is not None:
                self._history = (mark, dict(by_mint))
        by_mint.update(mem)
        return sorted(by_mint.values(), key=lambda t: t.ts)

    def gate_trades(self, now: float) -> list[ShadowTrade]:
        """The trades the real-money gate judges: closed shadow trades with an exit in the last live_min_shadow_days,
        as the rule buys them (the small-buy skip applied, like every other "as the rule buys them" number: counting
        the climbs it skips could open the gate on coins real money would never buy; report audit, Oct 11)."""
        days, cut = self.cfg.live_min_shadow_days, self.cfg.min_climb_avg_buy_sol
        return [t for t in self.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= days * 86400
                and not small_climb(t, cut) and not hour_skipped(t, self.cfg.skip_hours_utc)
                and not slow_market(t, self.cfg.slow_market_max_grads)]

    def readiness(self, now: float) -> tuple[bool, str]:
        """May BOOST trade real money? Only after enough shadow trades, over enough days, came out ahead."""
        cfg = self.cfg
        closed = [t for t in self.trades if t.closed and t.exit_ts is not None]
        if not closed:
            return False, "no shadow trades have closed yet"
        days = cfg.live_min_shadow_days
        span = (now - min(t.ts for t in closed)) / 86400
        if span < days:
            return False, f"{span:.1f} of {days:.0f} days of shadow trades so far"
        trades = self.gate_trades(now)
        # the trades it averages must cover the period themselves: one old trial trade doesn't make 9 days 14 (a day's
        # slack for the first trade's exact time; report audit, Oct 11)
        covered = (now - min(t.ts for t in trades)) / 86400 if trades else 0.0
        if covered < days - 1:
            return False, (f"the last {days:.0f} days' shadow trades start only {covered:.1f} days ago (the bot "
                           f"wasn't running before that)")
        # The second-by-second replay where it exists: the candles flatter crashes (#136, #171).
        window = [self.result(t) for t in trades]   # under the bot's exits (the hybrid), second by second where replayed
        if len(window) < cfg.live_min_shadow_trades:
            return False, f"{len(window)} of {cfg.live_min_shadow_trades} shadow trades in the last {days:.0f} days"
        avg = statistics.mean(window)
        # ...and above the bar by more than luck: a few big winners can carry a small sample.
        low = avg - cfg.live_min_shadow_sd * statistics.stdev(window) / len(window) ** 0.5
        if low <= cfg.live_min_shadow_avg_pct:
            if avg <= cfg.live_min_shadow_avg_pct:
                return False, f"shadow trades averaged {avg:+.1f}% over the last {days:.0f} days"
            return False, (f"shadow trades averaged {avg:+.1f}% over the last {days:.0f} days, but that could be luck "
                           f"(low end {low:+.1f}%)")
        return True, f"{len(window)} shadow trades over the last {days:.0f} days averaged {avg:+.1f}% (low end {low:+.1f}%)"

    def export_csv(self, path: str) -> int:
        """Every shadow trade with its trigger features, one row each. Returns the row count."""
        trades = self.all_trades()
        feats = sorted({k for t in trades for k in t.features})
        names = list(dict.fromkeys(n for t in trades for n in t.variants))
        # time_utc is the TRIGGER; buy_time_utc the rule's buy (outside review of the pre-registrations, Oct 16:
        # an hour or day of the buy must come from it). `graduated` means graduated while the rule held the coin;
        # `variant graduated: x` the same for variant x (recorded from Oct 16; empty before)
        base = ["mint", "symbol", "time_utc", "frac", "traded", "closed", "ret_pct", "reason", "graduated",
                "minutes_to_graduation", "tick_ret_pct", "tick_reason", "bought_by_rule", "minutes_to_buy", "decision",
                "policy_ret_pct", "policy_key", "buy_time_utc", "policy_src"]
        stamp = lambda ts: datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")  # noqa: E731

        def var(t: ShadowTrade, n: str):
            r = t.variants.get(n)
            return None if r is None else ("no trade" if r["ret"] is None else round(r["ret"], 2))

        def var_grad(t: ShadowTrade, n: str):
            r = t.variants.get(n)
            return None if r is None or r.get("ret") is None else r.get("grad")

        with open(path, "w", newline="", encoding="utf-8") as f:   # coin names hold emoji
            w = csv.writer(f)
            w.writerow(base + feats + [f"variant: {n}" for n in names] + [f"variant graduated: {n}" for n in names])
            for t in sorted(trades, key=lambda t: t.ts):
                w.writerow([t.mint, t.symbol, stamp(t.ts),
                            round(t.frac, 3), t.traded, t.closed, None if t.ret_pct is None else round(t.ret_pct, 2),
                            t.reason, t.graduated_at is not None,
                            None if t.graduated_at is None else round((t.graduated_at - t.ts) / 60, 2),
                            t.tick_ret_pct, t.tick_reason, not t.no_entry if t.done else None,
                            None if t.entry_ts is None else round((t.entry_ts - t.ts) / 60, 2), t.decision,
                            t.policy_ret_pct, t.policy_key or None,
                            stamp(t.entry_ts or t.ts) if t.done and not t.no_entry else None,
                            (t.policy_src or None) if t.policy_key else None]
                           + [t.features.get(k) for k in feats] + [var(t, n) for n in names]
                           + [var_grad(t, n) for n in names])
        return len(trades)

    def breakdown(self, now: float, hours: float = 168.0) -> list[str]:
        """Where the shadow results come from, in plain lines (report and daily email)."""
        rows = [t for t in self.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= hours * 3600]
        if not rows:
            return []
        m = lambda xs: statistics.mean(xs) if xs else 0.0  # noqa: E731

        def part(name: str, sel) -> str | None:
            xs = [t.ret_pct for t in rows if sel(t)]
            if not xs:
                return None
            return f"{name} {len(xs)} ({len(xs) / len(rows):.0%}) avg {m(xs):+.0f}%"

        grad = [t for t in rows if t.graduated_at is not None]
        out = [f"  where the last {hours / 24:.0f} days' {len(rows)} shadow trades came from: "
               f"{len(grad) / len(rows):.0%} of the coins graduated"]
        out.append("    " + ", ".join(p for p in (
            part("sold into BOOST", lambda t: t.reason == "sold into BOOST"),
            part("stopped, then graduated anyway", lambda t: t.reason == "stop" and t.graduated_at is not None),
            part("stopped, never graduated", lambda t: t.reason == "stop" and t.graduated_at is None),
            part("time stop", lambda t: t.reason == "time stop"),
            part("6 h", lambda t: t.reason == "6 h")) if p))
        boost = [t.ret_pct for t in rows if t.reason == "sold into BOOST"]
        if boost:
            wins = [x for x in boost if x > 0]
            out.append(f"    BOOST sales: {len(wins)} of {len(boost)} in profit, the winners averaged {m(wins):+.0f}%")
        # Ideas #187: the 85% rule's profit comes from rare coins that 3-15x within minutes of graduating; how
        # often they turn up decides whether it works at all
        jackpots = [t.ret_pct for t in rows if t.ret_pct >= 200]
        rest = [t.ret_pct for t in rows if t.ret_pct < 200]
        out.append(f"    jackpots (3x or more): {len(jackpots)} of {len(rows)} ({len(jackpots) / len(rows) * 100:.1f} per 100)"
                   + (f"; without them the rest averaged {m(rest):+.1f}%" if rest else ""))

        def bucket(name: str, key, edges, fmt, grad: bool = False) -> None:
            cells = []
            for lo, hi in zip(edges, edges[1:]):
                sel = [t for t in rows if key(t) is not None and lo <= key(t) < hi]
                if sel:
                    xs = [t.ret_pct for t in sel]
                    g = (f", {sum(t.graduated_at is not None for t in sel) / len(sel):.0%} graduated"
                         if grad else "")
                    cells.append(f"{fmt(lo, hi)}: {m(xs):+.0f}% ({len(xs)}{g})")
            if cells:
                out.append(f"    by {name}: " + ", ".join(cells))

        bucket("coin age", lambda t: t.features.get("age_min"), (0, 5, 30, 120, 1e9),
               lambda lo, hi: f"{lo:g}-{hi:g} min" if hi < 1e9 else f"{lo / 60:g} h+")
        bucket("hour (UTC)", lambda t: datetime.fromtimestamp(t.ts, tz=timezone.utc).hour, (0, 6, 12, 18, 24),
               lambda lo, hi: f"{lo:02d}-{hi:02d}")
        # Ideas #247: the fill's price against the graduation price. On Oct 4-5's graduates the cheaper half of the
        # buys did ~20 points better; on the next day's it reversed (+6% vs +41%). Kept as a measurement only
        bucket("entry level (the buy's price / graduation price)",
               lambda t: (t.entry_price or t.price_sol) / GRAD_PRICE_SOL if (t.entry_price or t.price_sol) else None,
               (0, 0.88, 0.91, 0.94, 9.0), lambda lo, hi: f"under {hi:.0%}" if lo == 0 else
               (f"{lo:.0%}-{hi:.0%}" if hi < 9 else f"{lo:.0%}+"), grad=True)
        # Ideas #209: pump.fun's BOOST is virtual SOL in the graduated coin's pool; did our coins get it?
        pools = [t.features["pool_virtual_sol"] for t in rows if "pool_virtual_sol" in t.features]
        if pools:
            got = [x for x in pools if x > 1.0]
            out.append(f"    BOOST in the pool after graduation: {len(got)} of {len(pools)} held coins had virtual SOL"
                       + (f" (avg {statistics.mean(got):.1f} SOL)" if got else "")
                       + ("" if len(got) == len(pools) else "; coins without it had no BOOST to sell into"))
        # Ideas #198: how the coin climbed from 75% to 85%. In the research, climbs made of small buys or mostly
        # one wallet's did worse in all three periods; this is the check on our own trades
        typed = [t for t in rows if t.features.get("climb_type") in ("small buys", "one wallet", "one-buy launch",
                                                                      "the rest")]
        if typed:
            cells = []
            for name in ("small buys", "one wallet", "one-buy launch", "the rest"):
                sel = [t for t in typed if t.features["climb_type"] == name]
                if sel:
                    g = sum(t.graduated_at is not None for t in sel) / len(sel)
                    cells.append(f"{name} {m([t.ret_pct for t in sel]):+.0f}% ({len(sel)}, {g:.0%} graduated)")
            out.append("    by how it climbed to 85% (#198): " + ", ".join(cells)
                       + f" [small buys = average under {SMALL_BUYS_SOL:g} SOL, one wallet = over "
                         f"{ONE_WALLET_PCT:.0f}% of the buying, one-buy launch = a single {ONE_BUY_LAUNCH_SOL:g}+ SOL "
                         f"buy took it most of the way]")
        return out

    def variant_lines(self, now: float, days: float = 14.0, min_triggers: int = 50) -> list[str]:
        """The rule variants next to the current rules, on the same closed triggers (#152).

        "vs current" is the average difference per trigger, with a variant that skips a trigger
        counting 0 for it, so it compares total profit. The noise band is two standard errors of that
        paired difference; a variant only "leads" or "trails" outside it, on `min_triggers`+ triggers."""
        names = list(self.cfg.shadow_variants)
        # the coins the current rules skip (small-buy climbs, skipped hours) are left out on both sides: counted, the
        # "current rules" were charged with coins they never buy and a variant that dropped them read backwards (report
        # audit, Oct 11). With the night skip on, "skip 00-06 UTC" equals the rules; the scorecard's night line follows
        # the night instead
        rows = [t for t in self.trades if t.done and now - t.ts <= days * 86400
                and all(n in t.variants for n in names) and not self.rule_skips(t)]
        base = [t.ret_pct for t in rows if t.ret_pct is not None]
        if not names or not rows or not base:
            return []
        out = [f"  rule variants on the same {len(rows)} shadow triggers (last {days:.0f} days); the current "
               f"rules bought {len(base)} and averaged {statistics.mean(base):+.1f}% a trade:"]
        width = max(len(n) for n in names)
        # research/entry_level_test.py reads these two levels: nobody sees their results first (Ideas #347)
        hidden = set(ENTRY_TEST_LEVELS) if self.verdict_kept(ENTRY_RECORD) is False else set()
        for n in names:
            # a trigger the variant couldn't judge (its feature wasn't recorded, e.g. before the graduation
            # model existed) is left out of its comparison rather than counted as a skip
            mine = [t for t in rows if t.variants[n].get("reason") != "no data"]
            taken = [t.variants[n]["ret"] for t in mine if t.variants[n]["ret"] is not None]
            line = f"    {n:<{width}}  {len(taken):3d} trades"
            if n in hidden:
                out.append(line + "; results hidden until research/entry_level_test.py reads them (/research levels)")
                continue
            if not mine:
                out.append(line + "; no triggers with its data yet")
                continue
            diffs = [(t.variants[n]["ret"] or 0.0) - (t.ret_pct or 0.0) for t in mine]
            d = statistics.mean(diffs)
            noise = 2 * statistics.stdev(diffs) / len(diffs) ** 0.5 if len(diffs) > 1 else float("inf")
            if taken:
                line += f", avg {statistics.mean(taken):+6.1f}%, win {sum(x > 0 for x in taken) / len(taken):4.0%}"
            line += f"; vs current {d:+.1f} points a trigger (noise ±{noise:.1f})"
            if len(mine) < len(rows):
                line += f" on {len(mine)} triggers"
            if len(mine) >= min_triggers and abs(d) > noise:
                line += "  LEADS" if d > 0 else "  TRAILS"
            out.append(line)
        if len(rows) < min_triggers:
            out.append(f"    (too few triggers to call a leader: {len(rows)} of {min_triggers})")
        return out

    def alarm_line(self, closed_positions) -> str | None:
        """What the insider alarm (#179) did or would have done. Sold paper trades are compared with their shadow
        twins (which held); in watch mode, selling at the recorded alarm price is compared with holding, over
        every watched trigger the buy rule bought. Positive means the alarm saves money."""
        shadow = {t.mint: self.result(t) for t in self.trades if t.closed}   # under the bot's exits (Oct 15)
        pairs = [((r["pnl_sol"] or 0.0) / r["entry_sol"] * 100, shadow[r["mint"]]) for r in closed_positions
                 if r["strategy"] == "boost" and (r["exit_reason"] or "").startswith("insiders sold")
                 and r["mint"] in shadow and r["entry_sol"]]
        parts = []
        if pairs:
            sold, held = statistics.mean(p for p, _ in pairs), statistics.mean(h for _, h in pairs)
            saved = sum(p - h for p, h in pairs)
            parts.append(f"sold {len(pairs)} paper trades on the curve, avg {sold:+.1f}% (holding: {held:+.1f}%, "
                         f"{'saved' if saved >= 0 else 'cost'} {abs(saved):.0f} points in total)")
        watched = [t for t in self.trades if t.closed and t.entry_price and t.features.get("insider_watch_pct")]
        if watched and self.costs is not None:
            c = self.costs
            for key, label in (("alarm_px_frac", "at once"), ("alarm120_px_frac", "after 2 min")):
                fired = [t for t in watched if t.features.get(key)]
                if not fired:
                    continue
                d = [((t.features[key] * GRAD_PRICE_SOL / t.entry_price) * (1 - c.buy_pct / 100)
                      * (1 - c.sell_curve_pct / 100) - c.fixed_pct / 100 - 1) * 100 - t.ret_pct for t in fired]
                parts.append(f"{label}: would have fired on {len(fired)} of {len(watched)} watched trades, "
                             f"{statistics.mean(d):+.1f} points each vs holding ({sum(d) / len(watched):+.1f} a trade)")
        return ("  insider alarm: " + "; ".join(parts)) if parts else None

    def paper_vs_shadow(self, closed_positions) -> str | None:
        """Paper BOOST trades next to their shadow twins (same coin) under the same exits (Oct 19: the twin's result
        under the bot's exits, the hybrid; it was the fixed 300 s sale, so the hybrid's own effect read as a gap). If
        paper keeps trailing, fills are worse than the shadow replay assumes and the switch is too optimistic."""
        shadow = {t.mint: self.result(t) for t in self.trades if t.closed}
        pairs = []
        kinds: dict[str, list[float]] = {}
        for r in closed_positions:
            if r["strategy"] == "boost" and r["mint"] in shadow and r["entry_sol"]:
                pairs.append(((r["pnl_sol"] or 0.0) / r["entry_sol"] * 100, shadow[r["mint"]]))
                why = (r["exit_reason"] if "exit_reason" in r.keys() else None) or ""
                kinds.setdefault(exit_kind(why), []).append(pairs[-1][0] - pairs[-1][1])
        if not pairs:
            return None
        paper, twin = statistics.mean(p for p, _ in pairs), statistics.mean(s for _, s in pairs)
        line = (f"  paper vs shadow: {len(pairs)} paper BOOST trades averaged {paper:+.1f}%, their shadow twins "
                f"{twin:+.1f}% (gap {paper - twin:+.1f} points)")
        if set(kinds) - {"300 s sale"}:   # an exit other than the shadow's own: its gap is what it adds or costs
            line += "; by exit: " + ", ".join(f"{k} {len(v)} {statistics.mean(v):+.1f}"
                                               for k, v in sorted(kinds.items(), key=lambda kv: -len(kv[1])))
        return line

    def twin_call(self, t: ShadowTrade) -> tuple[str, str]:
        """(the shadow twin's g+30 call: "sell" / "hold" / "late" / "", how it was read: "1-second path", "1-second
        candles" or "1-minute candles"), from the stored 1-second call where there is one (structured), else from
        the policy reason (third review, Oct 20: parsing prose dropped the "late" calls)."""
        call = t.features.get("hybrid_1s")
        if t.policy_src == "seconds" and self._call_usable(t, call):
            return call.get("call") or "", "1-second candles"
        why = t.policy_reason or ""
        c = ("hold" if why.startswith("held past") else "sell" if why.startswith("hybrid exit")
             else "late" if why.startswith("held: no pool price") else "")
        return c, "1-second path" if t.policy_src == "ticks" else "1-minute candles"

    def hybrid_call_line(self, closed_positions) -> str | None:
        """The hybrid's g+30 call, paper next to its shadow twin, coin by coin (outside review, Oct 19): how often they
        agree, how each twin was read, and what each disagreement cost. Paper decides on the first pool price in
        g+30..g+60 (none: kept, "late"). Third review, Oct 20: "decision cost" prices paper's call on the twin's own
        prices (paper kept a coin the twin sold: the twin's fixed sale against its hybrid sale), so it leaves out the
        entry and fill differences the total gap carries; the clock counts only moves after the call."""
        twins = {t.mint: t for t in self.trades if t.closed and t.policy_key and t.policy_key == self.policy_key}
        rows, how = [], {}
        for r in closed_positions:
            if r["strategy"] != "boost" or r["mint"] not in twins or not r["entry_sol"]:
                continue
            try:
                d = json.loads(r["data"]) if "data" in r.keys() and r["data"] else {}
            except (TypeError, ValueError):
                d = {}
            paper = d.get("hybrid_call") or ""
            t = twins[r["mint"]]
            twin, method = self.twin_call(t)
            if not (paper and twin):
                continue
            how[method] = how.get(method, 0) + 1
            ref = t.tick_ret_pct if t.tick_ret_pct is not None else t.ret_pct
            decision = (ref - self.result(t)) if paper in ("hold", "late") and twin == "sell" else None
            moved = (d.get("migrated_moved_s") or 0.0) - (d.get("hybrid_moved_s") or 0.0) \
                if d.get("hybrid_moved_s") is not None else None
            rows.append({"paper": paper, "twin": "hold" if twin == "late" else twin, "method": method,
                         "pnl": (r["pnl_sol"] or 0.0) / r["entry_sol"] * 100, "twin_ret": self.result(t),
                         "decision": decision, "moved": moved})
        if not rows:
            return None
        same = [x for x in rows if (x["paper"] == "late" and x["twin"] == "hold") or x["paper"] == x["twin"]]
        line = (f"  g+30 call, paper vs shadow: {len(rows)} coins (twins read on "
                + ", ".join(f"{k} {v}" for k, v in sorted(how.items())) + f"), the same call on {len(same)} "
                f"({len(same) / len(rows):.0%})")
        for p, s in (("hold", "sell"), ("late", "sell"), ("sell", "hold")):
            xs = [x for x in rows if x["paper"] == p and x["twin"] == s]
            if xs:
                dec = [x["decision"] for x in xs if x["decision"] is not None]
                line += (f"; paper {'kept (no pool price by g+60)' if p == 'late' else p}, shadow {s}: {len(xs)}, "
                         f"paper {statistics.mean(x['pnl'] for x in xs):+.0f}% vs shadow "
                         f"{statistics.mean(x['twin_ret'] for x in xs):+.0f}%"
                         + (f", the call itself {statistics.mean(dec):+.1f} points on the shadow's prices" if dec else ""))
        late = [x for x in rows if x["moved"] is not None and x["moved"] > 5]
        if late:
            line += f"; graduation clock moved back 5 s+ after the call on {len(late)}"
        return line

    def recording_line(self, now: float, hours: float = 24.0) -> str | None:
        """How many recent triggers got their curve trades and holders recorded (#137)."""
        recent = [t for t in self.trades if now - t.ts <= hours * 3600 and now - t.ts >= 300]
        if not recent:
            return None
        tape = sum("tape_n_trades" in t.features for t in recent)
        holders = sum("holders_top10_pct" in t.features for t in recent)
        line = (f"  recorded for the last {hours:.0f} h's {len(recent)} triggers: curve trades {tape}, "
                f"holders {holders}")
        if not holders:
            line += " (holders need a private RPC: HELIUS_API_KEY in .env)"
        gecko = sum(t.features.get("candle_src") == "gecko" for t in recent if t.closed)
        if gecko:   # the swap-api fallback scored some (Oct 26, round 4): the two sources can be told apart
            line += f"; results from GeckoTerminal's candles (swap-api failed): {gecko}"
        chain = sum(t.features.get("candle_src") == "chain" for t in recent if t.closed)
        if chain:   # ...and the coin's own on-chain trades scored the ones GeckoTerminal gave up on (Nov 9)
            line += f"; from on-chain trades (GeckoTerminal gave up): {chain}"
        # Nov 22, counts only: pump.fun's own candles (swap-api answering) and the triggers still open, so a fall in
        # GeckoTerminal's count can be told from swap-api answering again or from nothing being scored
        own = sum(t.features.get("candle_src") == "pumpfun" for t in recent if t.closed)
        if own:
            line += f"; from pump.fun's own candles: {own}"
        still = sum(1 for t in recent if not t.done)
        if still:
            line += f"; not scored yet: {still}"
        return line

    def tape_coverage_line(self, now: float, since: str = "2026-10-30") -> str | None:
        """Nov 7: how many of the rule's buys since pump.fun's trade list started refusing (~Oct 30) have their tape,
        the curve trades before the trigger T and M read (STATUS item 6: they wait for it). Counts only."""
        start = datetime.strptime(since, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        rule = [t for t in self.trades if t.ts >= start and now - t.ts >= 600
                and decision_class(t.decision) in ("bought", "account")]
        if not rule:
            return None
        have = sum(1 for t in rule if t.features.get("tape_n_trades"))
        # given up: its chain tries are spent, or it is older than the backfill reaches (REVIEW14: those stayed
        # "waiting" for ever, and the ~90% could never be reached)
        gave_up = sum(1 for t in rule if "tape_n_trades" not in t.features
                      and (t.features.get("tape_chain_tries", 0) >= TAPE_TRIES or now - t.ts > VARIANT_BACKFILL_S))
        return (f"tapes for the rule's buys since {since[5:].replace('-', '/')}: {have} of {len(rule)}"
                + (f", {gave_up} given up" if gave_up else "")
                + (" (T and M can be read: /research entities)" if have >= 0.9 * len(rule) else
                   " (T and M wait until ~90% have one)"))

    def weekly_research(self, now: float) -> str:
        """The week's research in one message (Ideas #139): this week vs last, the rule variants, the trigger
        features that hold up, the graduation model, and the fill checks."""
        day = lambda ts: datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%b %d")  # noqa: E731
        lines = [f"BOOST research, week to {day(now)}"]
        trades = self.all_trades()
        for label, lo, hi in (("this week", now - 7 * 86400, now), ("last week", now - 14 * 86400, now - 7 * 86400)):
            week = [t for t in trades if lo <= t.ts < hi]
            rets = [t.ret_pct for t in week if t.ret_pct is not None]
            never = sum(t.no_entry for t in week)
            line = f"{label}: {len(week)} triggers watched, {len(rets)} bought by the rule"
            if never:
                line += f", {never} never reached the buy level"
            if rets:
                line += f"; avg {statistics.mean(rets):+.1f}%, win rate {sum(r > 0 for r in rets) / len(rets):.0%}"
            lines.append(line)
        health = self.boost_health_line(now)
        if health:
            lines.append(health.strip())
        closed = self.store.closed_positions() if self.store is not None else []
        for extra in (self.buyback_line(closed, now), self.pool_open_line(closed, now)):
            if extra:
                lines.append(extra.strip())
        lines += self.daily_lines(now) + self.jackpot_lines(now)
        cap = self.capture_line(now)
        if cap:
            lines.append(cap)
        lines += self.variant_lines(now)
        feats = feature_report(trades)
        flagged = [x for x in feats[1:] if x.strip().split(" ")[0] in ("CONSISTENT", "graduation", "return")]
        lines.append("Trigger features that hold in both halves of our data: "
                     + (f"{len(flagged)}" if flagged else "none yet"))
        lines += flagged[:6]
        try:
            from ..analysis.grad_model import graduation_model_report

            model = graduation_model_report(trades)
            lines += [model[0]] + [x for x in model[1:] if "AUC" in x or "Verdict" in x or "live picks" in x]
        except Exception as exc:  # the model is optional (scikit-learn)
            lines.append(f"Graduation model: not available ({exc})")
        if self.model is not None:
            lines.append(f"  the model scoring new triggers was fitted {day(self.model.trained_at)} on {self.model.n} "
                         f"trades (lift check {'passed' if self.model.useful else 'not passed'}); it is refitted weekly")
        lines.extend(self.entry_rule_lines(now))
        for extra in (self.realistic_cost_line(now), self.exit_timing_line(now), self.spike_exit_line(now),
                      self.steady_line(now),
                      self.dead_coin_line(now),
                      self.ticks_vs_candles(now),
                      self.slippage_line(now),
                      self.alarm_line(self.store.closed_positions()) if self.store is not None else None):
            if extra:
                lines.append(extra)
        if self.store is not None:
            try:
                from ..analysis.grad_baseline import baseline_line

                base = baseline_line(self.store, now)
                if base:
                    lines.append(base)
            except Exception:  # no migration_curves table in this journal
                pass
        ready, why = self.readiness(now)
        lines.append(f"Ready for real money: {'yes' if ready else 'not yet'} ({why})")
        return "\n".join(lines)

    def weekly_research_from(self, path: str, now: float) -> str:
        """weekly_research for a worker thread (it reads for seconds): through its own connection to the journal at
        `path`, since a sqlite3 connection only works in the thread that made it, and on the trades read from
        there rather than the ones the bot keeps changing meanwhile."""
        from ..portfolio.store import Store

        reader = Store.reader(path)
        try:
            twin = copy.copy(self)
            twin.store, twin.trades = reader, []
            for d in reader.shadow_load(now - KEEP_S):
                try:
                    twin.trades.append(ShadowTrade(**d))
                except TypeError:
                    continue
            return twin.weekly_research(now)
        finally:
            reader.close()

    def summary_line(self, now: float) -> str:
        s = self.stats(now)
        day = self.stats(now, 24.0)
        if not day.closed:
            return f"BOOST shadow trades: none closed in the last 24 h ({s.open} open)"
        return (f"BOOST shadow trades, last 24 h: {day.closed} closed, avg {day.avg_pct:+.1f}% (typical "
                f"{day.median_pct:+.1f}%), win rate {day.win_rate:.0%} ({s.open} open)")
