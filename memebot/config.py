"""Configuration: one YAML file for settings, one .env file for secrets.

Every setting has a safe default, so the bot runs with an empty config file
(in paper mode). Secrets such as API keys and the wallet key are read from
environment variables only and are never written to logs.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator

LIVE_CONFIRM_ENV = "MEMEBOT_I_UNDERSTAND_THE_RISKS"
PUBLIC_RPC_HOST = "api.mainnet-beta.solana.com"  # free, but refuses heavy calls like getTokenLargestAccounts


class ApiConfig(BaseModel):
    rpc_url: str = f"https://{PUBLIC_RPC_HOST}"
    ws_rpc_url: str | None = None
    jupiter_base_url: str = "https://api.jup.ag"
    dexscreener_base_url: str = "https://api.dexscreener.com"
    rugcheck_base_url: str = "https://api.rugcheck.xyz"
    pumpportal_ws_url: str = "wss://pumpportal.fun/api/data"
    pumpportal_trade_url: str = "https://pumpportal.fun/api/trade-local"
    geckoterminal_base_url: str = "https://api.geckoterminal.com/api/v2"
    # Requests per second. Jupiter's free tier is 1 req/s per organisation.
    jupiter_rps: float = 0.9
    dexscreener_rps: float = 4.0
    rugcheck_rps: float = 2.0
    rpc_rps: float = 8.0
    # Oct 26, round 4 (utils/usage.py, research/RPC_BUDGET_OCT26.md): the RPC plan's credits a month (Helius free 1M,
    # Developer 10M; 0 = no budget) and the day they reset. `memebot doctor` and an alert compare the month's projection
    # with it; past it, rpc_throttle slows the recording-only RPC features (never prices, buy checks or sales).
    rpc_monthly_credits: float = Field(default=1_000_000, ge=0)
    rpc_cycle_day: int = Field(default=1, ge=1, le=28)
    rpc_throttle: bool = True
    timeout_s: float = 10.0
    # Secrets are pulled from the environment at runtime (see Secrets).


class DiscoveryConfig(BaseModel):
    pumpportal_new_tokens: bool = True
    pumpportal_migrations: bool = True
    # Metered: 0.01 SOL per 10k events. Needed for the curve strategy's flow analysis.
    pumpportal_token_trades: bool = False
    dexscreener_profiles: bool = True
    dexscreener_boosts: bool = True
    jupiter_trending: bool = True
    jupiter_trending_interval: Literal["5m", "1h", "6h", "24h"] = "1h"
    poll_interval_s: float = 30.0
    # How long a candidate stays on the watchlist being re-evaluated.
    watch_minutes: float = 45.0
    reevaluate_every_s: float = 20.0
    eval_concurrency: int = 8         # tokens checked at the same time (safety checks wait on the network)
    max_watchlist: int = 400


class SafetyConfig(BaseModel):
    require_mint_authority_revoked: bool = True
    require_freeze_authority_revoked: bool = True
    reject_dangerous_token2022: bool = True
    max_transfer_fee_bps: int = 0
    # Largest single real wallet (program vaults excluded), percent of supply.
    max_top1_holder_pct: float = 12.0
    # Top 10 real wallets combined, percent of supply.
    max_top10_holder_pct: float = 40.0
    max_creator_holding_pct: float = 10.0
    # RugCheck normalised score is 0-100 (higher = riskier); raw score >= 5000 is "Danger".
    max_rugcheck_score_normalised: float = 60.0
    reject_rugcheck_danger_risks: bool = True
    reject_jupiter_sus: bool = True
    min_organic_score: float = 20.0
    # Serial launchers: creators who launched more than this many tokens in 24h.
    max_creator_launches_24h: int = 3
    max_dev_initial_buy_pct: float = 12.0
    check_sell_route: bool = True
    max_sell_route_impact_pct: float = 15.0
    # Pre-trade round trip at the real position size: quote buy, then quote selling what we'd get.
    max_roundtrip_loss_pct: float = 12.0
    # FDV this many times larger than pool liquidity = one seller can crater it (fragility filter).
    max_fdv_to_liquidity: float = 60.0
    # Entity-linked holders (#61): right before a buy, top holders funded by the same wallet (or by
    # the creator) are counted as ONE holder against the limits below.
    check_linked_holders: bool = True
    max_linked_pct: float = 40.0     # all linked groups together
    public_funder_min: int = 30      # a funder of this many wallets is an exchange, not a team
    use_rugcheck: bool = True


class ScoringWeights(BaseModel):
    ml: float = 1.5  # only used once a trained model passes its quality gate
    momentum: float = 1.0
    volume_accel: float = 1.2
    buy_pressure: float = 1.2
    organic: float = 1.3
    liquidity: float = 1.0
    distribution: float = 1.0
    social: float = 0.6
    # Real outcomes of 26,996 graduated tokens (research/REAL_DATA_RESULTS.md): after graduation,
    # social links did NOT predict better returns (tokens with none did slightly better). So links
    # count before graduation only.
    social_graduated: float = 0.0
    flow_quality: float = 1.2
    # Hot-narrative bonus (see analysis/narrative.py). 0 = data collection only until the bot's
    # own results show that riding a hot narrative helps.
    narrative: float = 0.0


class StrategyToggle(BaseModel):
    enabled: bool = True
    min_score: float = 60.0
    # Expected move (%) this strategy targets; used for the cost/edge check.
    expected_move_pct: float = 40.0
    # The signal must fire on this many consecutive evaluations before buying
    # (filters one-tick spikes and fake pumps).
    confirmations: int = 2
    # Don't chase: skip if the price already jumped more than this in 5 minutes.
    max_chase_5m_pct: float = 25.0
    # Priority fee for this strategy's buys on the bonding curve (None = execution.priority_fee_sol).
    priority_fee_sol: float | None = None
    # Stop distance used to size positions (None: the strategy's own stop). A strategy without a stop
    # would otherwise get tiny positions that fees eat.
    sizing_stop_pct: float | None = None
    # Pause the strategy after a bad run (risk.strategy_review_trades), and count its losses toward the
    # loss-streak cooldown. Off only for strategies that switch themselves on and off.
    auto_pause: bool = True
    loss_streak_cooldown: bool = True


class MigrationStrategyConfig(StrategyToggle):
    # Off: on 2,344 unbiased graduations it loses 7.1% a trade after fees. Its picks beat random
    # entries by under 3 points and a round trip costs 6 (research/POSTMORTEM.md).
    enabled: bool = False
    # pump.fun BOOST buys for the first 5 minutes after graduation, then stops. Entering before
    # minute 7 means buying a price the protocol is propping up (CROWD_RESEARCH.md, section A).
    min_minutes_after_migration: float = 7.0
    max_minutes_after_migration: float = 90.0
    min_liquidity_usd: float = 20_000
    max_drawdown_from_peak_pct: float = 45.0
    # Skip tokens that ever fell this far below the first price the bot saw after graduation. 0 = off.
    # Off by default: tokens that fell 60%+ usually die (MELT, 41k graduations), but the ones that
    # then recovered enough to pass this strategy's other checks were its BEST trades in the
    # 462-pool candle replay (avg +11% vs -6%), so the filter cut winners (research/REAL_DATA_RESULTS.md).
    max_drop_from_first_pct: float = 0.0
    # Only buy while the market cap is at most this multiple of the graduation market cap (~411 SOL).
    # Tokens that already ran far above it had less room left in the candle replay. 0 = off.
    max_mcap_vs_graduation: float = 0.0
    expected_move_pct: float = 50.0


class MomentumStrategyConfig(StrategyToggle):
    # Off: in the 462-graduation candle replay it did no better than random entries (avg -5.1% a
    # trade vs -4.4% random, research/REAL_DATA_RESULTS.md), and it lost on its first live paper day.
    enabled: bool = False
    min_age_hours: float = 2.0
    min_liquidity_usd: float = 60_000
    min_market_cap_usd: float = 300_000
    max_market_cap_usd: float = 60_000_000
    min_volume_1h_usd: float = 40_000
    max_price_change_1h_pct: float = 150.0
    expected_move_pct: float = 30.0


class CurveStrategyConfig(StrategyToggle):
    enabled: bool = False  # highest risk: off by default
    confirmations: int = 1  # curve moves fast; flow features already smooth over time
    max_chase_5m_pct: float = 200.0
    min_progress: float = 0.30
    max_progress: float = 0.80
    min_unique_buyers: int = 25
    min_age_s: float = 45.0
    max_age_minutes: float = 30.0
    min_score: float = 68.0
    expected_move_pct: float = 80.0


class CopyTradeStrategyConfig(StrategyToggle):
    enabled: bool = False
    confirmations: int = 1
    wallets: list[str] = Field(default_factory=list)
    min_distinct_wallets: int = 2
    window_minutes: float = 20.0
    min_score: float = 55.0
    expected_move_pct: float = 50.0
    # follow = buy when tracked wallets buy. fade = the opposite: never enter a token that a
    # tracked wallet bought in the last `fade_minutes` (with home latency, copying = buying their exit).
    mode: Literal["follow", "fade"] = "follow"
    fade_minutes: float = 30.0
    # --- not being the leader's exit liquidity (strategy/copyguard.py) ---
    fast_path: bool = True             # copy a leader's buy the moment it's seen (pump.fun coins)
    only_first_buy: bool = True        # copy a leader's first buy of a coin, not its adds
    max_price_move_pct: float = 15.0   # skip if the price is already this far above the leader's buy
    mirror_sells: bool = True          # the leader sells any of a coin we copied: sell all of ours at once
    min_leader_hold_s: float = 60.0    # skip leaders whose recent holds are shorter (they flip into copiers)
    leader_hold_sample: int = 5        # ... judged on their last this many round trips
    drop_after_copies: int = 5         # drop a leader after this many closed copies ...
    drop_below_avg_pct: float = -5.0   # ... averaging below this


# Established Solana memecoins for the swing strategy: symbol -> mint (checked against their pools).
SWING_COINS = {
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    "POPCAT": "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr",
    "FARTCOIN": "9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump",
    "PENGU": "2zMMhcVQEXDtdE6vsFS7S7D5oUodfJHE8vd1gnBouauv",
    "TRUMP": "6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN",
    "MEW": "MEW1gQWJ3nEXg2qgERiKu7FAFj79PHvQVREQUzScPP5",
    "MOODENG": "ED5nyyWEzpPPiWimP8vYm7sD7TD3LAt3Q3gRTWHzPJBY",
    "GOAT": "CzLSujWBLFsSjncfkh59rUFqvafWcY5tzedWJSuypump",
    "PNUT": "2qEHjDLDLbuBgRYvsxhc5D6uDWAivNFZGan56P1tpump",
    "BOME": "ukHH6c7mMyiWCf1b9pnWe25TSpkDDt3H5pQZgZ74J82",
    "GIGA": "63LfDmNb3MQ8mw9MtZ2To9bEA2M71kZUUGq5tiJxcqj9",
    "USELESS": "Dz9mQ9NzkBcCsuGPFJ3r1bS4wgqKMHBPiVuniW8Mbonk",
    "CHILLGUY": "Df6yfrKC8kZE3KNkrHERKzAetSxbrWeniQfyJY4Jpump",
    "MELANIA": "FUAfBo2jgks6gB4Z4LfZkqSZgzNucisEHqnNebaRxM1P",
    "ZEREBRO": "8x5VqbHA8D7NkD52uNuS5nnt3PwA8pLD34ymskeSo2Wn",
}


class SwingStrategyConfig(StrategyToggle):
    """Daily trend-following on established memecoins (research/PROFITABLE_BOTS.md): buy when a coin's
    daily close crosses above its `sma_days` average while the memecoin market (an equal-weight index of
    `coins`) is above its own `market_sma_days` average; sell when the close drops back below. Pool fees
    on these coins are ~0.3% instead of ~1.25%, and daily moves don't need a fast bot."""

    enabled: bool = False
    coins: dict[str, str] = Field(default_factory=lambda: dict(SWING_COINS))
    sma_days: int = 20
    market_filter: bool = True
    market_sma_days: int = 20
    check_interval_s: float = 3600.0
    min_liquidity_usd: float = 250_000
    max_positions: int = 3
    expected_move_pct: float = 30.0


class ShadowVariant(BaseModel):
    """One alternative BOOST rule set, replayed on every shadow trade next to the current rules (#152).
    Unset fields keep the current rules (exit_overrides.boost and strategies.boost)."""

    stop_pct: float | None = None             # stop-loss, % below the entry (100: no stop)
    entry_frac: float | None = None           # enter later, once the price reaches this share of graduation
    split_stop: tuple[float, float] | None = None  # half the position stops at the first %, half at the second
    exit_after_s: float | None = None         # sell this many seconds after graduation
    curve_time_stop_min: float | None = None  # give up on a coin still on the curve after this many minutes
    take_pct: float | None = None             # sell early if the price is up this much after graduation...
    take_after_s: float = 120.0               # ...from this many seconds after graduation
    confirm_pct: float | None = None          # buy a minute later, only if the price is still at this % of the trigger
    max_below_peak_pct: float | None = None   # only triggers within this % of the coin's high
    min_frac: float | None = None             # only triggers at or above this share of the graduation market cap
    max_climb_min: float | None = None        # only coins that climbed from 60% to the trigger within this many minutes
    skip_hours_utc: list[int] = Field(default_factory=list)  # no trades triggered in these UTC hours
    # only triggers whose recorded features (see `memebot export-shadow`) are at least / at most these
    feature_min: dict[str, float] = Field(default_factory=dict)
    feature_max: dict[str, float] = Field(default_factory=dict)


def _default_variants() -> dict[str, ShadowVariant]:
    """Around the current rules (buy at 85%, no stop, sell 300 s after graduation). A variant without its own
    entry_frac buys at buy_frac too."""
    return {
        "stop -30%": ShadowVariant(stop_pct=30),
        "stop -50%": ShadowVariant(stop_pct=50),
        "sell 180 s after grad.": ShadowVariant(exit_after_s=180),
        "sell 240 s after grad.": ShadowVariant(exit_after_s=240),
        "sell 360 s after grad.": ShadowVariant(exit_after_s=360),
        "30-min curve time stop": ShadowVariant(curve_time_stop_min=30),
        "buy at the trigger (60%+)": ShadowVariant(entry_frac=0.6),
        "buy at 70%": ShadowVariant(entry_frac=0.7),
        "buy at 80%": ShadowVariant(entry_frac=0.8),
        # Oct 26 (Ideas #347, the owner: "a better number could be like 87.2%"): finer levels around 85%. 87.5% and
        # 90% are research/entry_level_test.py's two registered alternatives: keep them as they are (the bot stamps
        # its triggers only while it records both; the report hides their rows until that test reads)
        "buy at 87.5%": ShadowVariant(entry_frac=0.875),
        "buy at 90%": ShadowVariant(entry_frac=0.9),
        "buy at 92.5%": ShadowVariant(entry_frac=0.925),
        # SOL traded in the minute before the trigger predicted graduation both ways between our journal and
        # the history (AUC ~0.56; top vs bottom third +21% vs -26% and +10% vs -18% buying at 60% with no stop)
        "busy last minute, buy at trigger": ShadowVariant(entry_frac=0.6, feature_min={"tape_vol_1m_sol": 55}),
        "busy last minute, buy at 85%": ShadowVariant(feature_min={"tape_vol_1m_sol": 55}),
        # Ideas #103: coins that reach the trigger within a minute or two of launch (bundled launches?)
        "coin 2+ min old": ShadowVariant(feature_min={"age_min": 2}),
        # slow climbers graduate less often; within 3 min: +2.0 / +11.2 / +9.1% vs +0.7 / +6.1 / +7.6% (noise)
        "climbed from 60% in <= 3 min": ShadowVariant(max_climb_min=3),
        # Ideas #153: the bot's own graduation model, refitted weekly; only triggers after each fit are scored
        "graduation model's top third": ShadowVariant(feature_min={"grad_rank": 0.67}),
        # Oct 10: 00-06 UTC was the worst quarter of the day on the home PC's shadow trades (-21% vs +2-3%, 118 of
        # 684) and on October's graduates (median -13% vs +2 to +12%); measured here before any rule uses it
        "skip 00-06 UTC": ShadowVariant(skip_hours_utc=[0, 1, 2, 3, 4, 5]),
    }


class BoostStrategyConfig(StrategyToggle):
    """Buy late on the bonding curve, sell into pump.fun's post-graduation BOOST buyback
    (research/POSTMORTEM.md, research/DEEP_RESEARCH.md #11).

    A scanner polls pump.fun's most recently traded curve coins. The first time a coin's market cap
    reaches `entry_frac` of the graduation market cap (~411 SOL) while it is within
    `max_below_peak_pct` of its all-time high, that is a trigger. Every trigger is recorded as a
    shadow trade and later resolved from pump.fun's 1-minute candles with the same exits. Real
    entries are only taken while the shadow trades that closed in the last `shadow_window_hours`
    average above `shadow_min_avg_pct`: the strategy switches itself off when it stops working.
    """

    enabled: bool = True
    confirmations: int = 1
    scan_interval_s: float = 5.0
    # Where the scanner finds its coins (research/ONCHAIN_DISCOVERY_OCT26.md). "board": pump.fun's graduating board, a
    # web API behind Cloudflare (it refuses cloud servers; home connections, unknown). "fallback": the board,
    # and the RPC node's curve feed (programSubscribe, no pump.fun web API) while the board has failed for
    # `chain_fallback_after_s`. "chain": the feed only. Each trigger records its source (scan_source). Anything but
    # "board" changes which coins trigger when the board is down, so it is in the certification's fingerprint.
    scan_source: Literal["board", "fallback", "chain"] = "board"
    chain_fallback_after_s: float = Field(default=300.0, ge=0)
    # Where the shadow book's results (the graduation time, the 1-minute candles) come from when pump.fun's swap-api
    # fails (Oct 26, round 4; research/SHADOW_DATA_FALLBACK_OCT26.md). "pumpfun": swap-api only (shadow trades stay
    # open while it is refused, and the scorecard, certification and readiness stall). "fallback": swap-api, and
    # GeckoTerminal's candles of the curve and the pool once swap-api has failed for `shadow_fallback_after_s`; each
    # trade records which scored it (features.candle_src). "gecko": GeckoTerminal only (to compare the two at home).
    # Not in the certification's fingerprint: the same replay runs on either source, and the two agreed on the Sept
    # 25-Oct 16 trades (the note's cross-check). Off ("pumpfun") until the owner decides whether results scored on
    # GeckoTerminal count for the certification and the registered tests (they read ~0.7 points a trade higher).
    shadow_data_source: Literal["pumpfun", "fallback", "gecko"] = "pumpfun"
    shadow_fallback_after_s: float = Field(default=120.0, ge=0)
    # Nov 9 (data/chain_candles.py, the owner's yes): a shadow trade GeckoTerminal gave up on is scored from the coin's
    # own on-chain trades (1-minute candles from the curve's and the pool's events, the same replay and costs; the trade
    # records candle_src "chain"). Only with the fallback on; ~60-150 RPC credits a coin. Outside the fingerprint.
    shadow_chain_rescue: bool = True
    # Nov 6 (data/chain_tape.py): the curve trades before a trigger (the tape: T and M read it) and the crowd at the
    # buy, read from the chain (Helius's getTransactionsForAddress) when pump.fun's trade list refuses, for the coins
    # the rule passed only (~70k credits a month at ~60 a day). Recording only: not in the certification's fingerprint.
    chain_tape: bool = True
    # Nov 21 (data/chain_paths.py): the decision paths (the prices the decision-anchored scorer replays every rule pass
    # on) from the chain instead of pump.fun's trade list, which refuses the home PC. Helius only; ~80-110 credits a
    # graduate, at most 5,000 a day, nothing while the month's RPC budget is tight. Recording only: not in the
    # certification's fingerprint.
    chain_paths: bool = True
    # Watching and buying are separate. Every coin first seen between `entry_frac` and `max_frac` of the
    # graduation market cap is a trigger: it becomes a shadow trade and its curve trades and holders are
    # recorded (the most informative moment, and every entry level stays testable as a variant). The bot
    # buys once the price reaches `buy_frac`: the Sept 28 sweep (research/boost_sweep.py, realistic fills)
    # found 85% with no stop the best region (+3.2% a trade on the history, 83% chance of being above zero)
    # where buying at 60% with a -30% stop lost 5.2% (1% chance). Still paper: not proven.
    entry_frac: float = 0.60           # watch: market cap / graduation market cap that makes a trigger
    max_frac: float = 0.97             # ...first seen no later than this
    buy_frac: float | None = 0.85      # buy when the price reaches this share of graduation (None: at the trigger)
    max_buy_frac: float = 0.97         # don't buy a coin already past this (it's about to graduate)
    buy_wait_minutes: float = 120.0    # stop waiting for the buy level after this long
    # Ideas #182: if above 0 (and buy_check_s is 0), buy once the coin has been at buy_frac for this long, at the
    # first scan after that in range, even if it fell back and came up again in between. 0 = off.
    buy_confirm_s: float = 0.0
    # Ideas #184: look again this many seconds after first seeing buy_frac and buy only if the price is at
    # buy_frac..max_buy_frac at that look; if not, look again every 60 s (until it graduates or buy_wait_minutes
    # pass). 0 = buy at first sight. Many coins spike to 85% on bundled buys for a few seconds and collapse; a
    # buyer at first sight lands in the crash. Replayed trade by trade on all 2,373 climbs (research/
    # entry_rules_study.py), per buyable coin, Jul-Aug / Aug-Sep / Sep 25-28: first sight -10.3 / -2.7 / -12.7%,
    # a look at +15 s +1.8 / +3.0 / +6.7% (buying ~33-40% of the coins; +4.8 / +7.7 / +16.4% a trade). Better
    # in every period; not proven (POSTMORTEM "Final numbers").
    buy_check_s: float = 15.0
    max_below_peak_pct: float = 15.0   # skip coins already rejected well below a higher price
    max_age_hours: float = 12.0        # coin age; stuck old curves behave differently
    max_positions: int = 2
    expected_move_pct: float = 60.0
    # Scale BOOST buys by the market-regime multiplier (0.25-1.25, built for the older momentum strategies and
    # never tested on BOOST). Off: on a 0.8 SOL bankroll the normal BOOST size (~0.053 SOL) sits just above the
    # 0.04 SOL floor, so a "cold" regime silently skipped buys as "size too small" (seen in a live smoke test).
    regime_sizing: bool = False
    # the self-check (shadow trades)
    shadow_gate: bool = True
    # Ideas #222: what the switch reads. "graduation": off while the share of the last `shadow_grad_trades` closed
    # shadow trades that graduated is under the fail-fast cut for that many (~64% at 50; healthy runs rarely
    # fall below it, a broken BOOST does). "average": the older rule below (the last `shadow_window_hours` above
    # `shadow_min_avg_pct`). On today's rule the average is a few jackpots no recent record foresees: replayed,
    # it kept or threw away most of the profit depending on the window (research/EXTERNAL_STRATEGIES.md).
    shadow_gate_mode: str = "graduation"
    shadow_grad_trades: int = 50
    shadow_window_hours: float = 24.0
    shadow_min_trades: int = 20
    # +5% rather than 0%: on the Jul-Sep replay, every window (12/24/48 h) did better with a margin
    # of +2.5% to +7.5% (24 h: +7.2% a trade and a 50% worst drawdown, vs +5.1% and 78% at 0%).
    shadow_min_avg_pct: float = 5.0
    # Paper mode buys every coin the rule picks even while the switch is off, so a paper run measures the rule
    # itself (the 85% rule's results come from rare 10x coins, which a 24 h average mostly can't anticipate).
    # The switch's own record stays in `memebot report` / backtest-boost; real money always obeys it.
    paper_ignores_switch: bool = True
    # Ideas #195: pump.fun lets creators set their own fee (1.5-3% a side on 5 of 100 coins checked, against
    # ~0.3% by default). Skip coins whose creator-set fee is above this (bps), read from the curve at the buy.
    max_creator_fee_bps: int = 100
    # Ideas #198/#203: skip a coin whose climb from 75% to 85% was made of small buys (average under this, SOL),
    # read from its trades just before the buy (one pump.fun request; if it fails the bot buys anyway). Such
    # climbs graduated less often in all three history periods; any cut from 0.2 to 0.5 SOL added +2 to +7
    # points a coin in every period, 0.3 skips 5-13% of buys and a quarter to a third of the coins that never
    # graduated. 0 = off. Skipped coins show as "small-buy climb" in the report, with their shadow results.
    # OFF by default since Oct 13: in October the skipped coins did better every time it was checked (the live
    # watches, 13 of 13 graduating; the 272 replayed graduates, +20.8% vs +5.8% a trade; the home PC's 112, 90%
    # graduating, +24%; the watches again Oct 11, 0 of 14 never graduated). Jul-Sep's opposite didn't hold.
    min_climb_avg_buy_sol: float = 0.0
    # Ideas #285: no buys (paper or real) in these UTC hours; the shadow book still records every coin then, so the
    # night keeps being measured ("skipped hour" in the report, and the "skip 00-06 UTC" variant). On by default
    # since Oct 14 at the owner's call, before the rule set Oct 10 (10+ new nights) was met: night was worse in every
    # set so far (the home PC's week -21% a trade vs +2-3%; October's graduates +1% vs +6 to +26%; the watches 77%
    # graduating vs 86%; Oct 12 +10.8% a graduate vs +29.9%). [] = buy at any hour.
    skip_hours_utc: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5])

    # Ideas #157 (research/pace_week_study.py, test P): no buys (paper or real) while the market is slow: at most this
    # many coins graduated in the hour before the buy (PumpPortal's migration feed), with the feeds up that whole hour
    # (no gap over 2 minutes between launches; without them the bot buys). The shadow book still follows every coin
    # ("slow market" in the report). 0 = off. P's discovery run (the home PC, buys Oct 2-16) found the slowest third,
    # 40 or fewer, -5.5% a trade against +3.1% for the rest (-8.6 points, 90% interval -15.1 to -2.5; worse on 7 of 9
    # days). Its pre-registered forward check reads Oct 17 - Nov 13 (28 days since Oct 20; `/research paceconfirm`
    # from Nov 14): OFF until it HOLDS with the skip's gain shown (SLOW's own mean below 0, amended Oct 20), then 40,
    # the frozen cut. Turning it on starts a new certification test
    # (strategy/certify.py).
    slow_market_max_grads: int = Field(default=0, ge=0)

    @field_validator("skip_hours_utc")
    @classmethod
    def _hours(cls, v: list[int]) -> list[int]:
        if any(not 0 <= h <= 23 for h in v):
            raise ValueError("skip_hours_utc takes UTC hours 0-23, e.g. [0, 1, 2, 3, 4, 5]")
        return sorted(set(v))

    shadow_size_sol: float = 0.07      # trade size the shadow trades' fees are computed for
    # Entries aren't a race (the research bought up to a minute after the trigger), so the buy pays a
    # lower priority fee: 0.0003 SOL less per trade is ~0.5 points on a 0.05-0.07 SOL trade. Sells keep
    # the normal fee: a stop-loss must land fast.
    priority_fee_sol: float | None = 0.0001
    # The most the curve price may move between the decision and the fill (Ideas #218). Sandwich bots take up to
    # a buy's slippage tolerance, and execution.curve_slippage_bps is 15%. Measured on 430 history buys, the
    # price 1-2 s after the decision was more than 8% higher on 0-1.2% of them (5%: 2.3-4.2%), so 8% costs almost
    # no fills. Paper's simulated slippage never reaches it; it protects real money.
    buy_slippage_bps: int | None = 800
    # The BOOST sale's limit (a graduated coin, not an emergency; real money only, paper never hits it). At
    # execution.default_slippage_bps (3%) the sale lands under its limit and fails on ~13-26% of trades, selling
    # 10 s later into the dump (-1.2 points a trade); at 10% ~3% fail, and 0 of 1,202 sales of our size were
    # sandwiched (research/cost_audit_study.py, Ideas #268). None = execution.default_slippage_bps.
    sell_slippage_bps: int | None = 1000
    # Live money only after the shadow trades have proven themselves (paper mode ignores this):
    # this many closed over at least this many days, averaging above this (second-by-second results where
    # replayed), with the average minus `live_min_shadow_sd` standard errors still above it.
    live_gate: bool = True
    live_min_shadow_trades: int = 200
    live_min_shadow_days: float = 14.0
    live_min_shadow_avg_pct: float = 0.0
    live_min_shadow_sd: float = 1.0
    # BOOST wins ~30% of trades (about +90%) and loses the rest (about -36%). Four losses in a row, or
    # a profit factor under 0.8 over 25 trades, are routine for that shape, so the usual pause and
    # cooldown would stop it for good on day one (they did on the Jul-Sep history). The shadow switch
    # decides instead; the daily loss limit and the kill switch still apply.
    auto_pause: bool = False
    loss_streak_cooldown: bool = False
    # BOOST has no stop (exit_overrides.boost); size it as if the stop were 30% away (~5% of equity), the
    # size the research assumed. A losing trade loses ~88% of that.
    sizing_stop_pct: float | None = 30.0
    # Other rule sets replayed on the same shadow trades, for the report only: nothing switches to a
    # variant by itself. After a few weeks, a variant that keeps leading by more than its noise band on
    # 100+ triggers is worth adopting by hand. {} turns the comparison off.
    shadow_variants: dict[str, ShadowVariant] = Field(default_factory=_default_variants)
    # Record what each trigger looked like (Ideas #137, #107, #108): the largest holders at that moment
    # (two RPC calls) and the last 300 curve trades before it (up to three pump.fun requests); and replay
    # each closed shadow trade on every trade's price (#136, up to 30 requests). Saved with the shadow
    # trade for `memebot export-shadow` and the report; nothing trades on it yet.
    record_trigger_context: bool = True
    # pump.fun's Mayhem coins (its AI agent trades them for 24 hours) don't get the BOOST buyback, per its
    # docs; none of the forward test's 5 Mayhem coins bought at 85% graduated. Watched and recorded, not bought.
    skip_mayhem: bool = True
    # Ideas #179: while a bought coin is still on the curve, watch its largest holders at the buy (RPC:
    # largest token accounts, programs left out) and sell as soon as they have sold `insider_alarm_share`
    # of their bag. Needs a private RPC (HELIUS_API_KEY). Paper trades use it the same way.
    insider_alarm: bool = False
    insider_alarm_share: float = 0.10
    insider_alarm_top_k: int = 19
    insider_alarm_poll_s: float = 2.0
    insider_alarm_min_age_s: float = 0.0   # selling only: ignore insider selling this soon after the buy
    # With a private RPC, run the alarm on every trigger that reaches the buy point (bought or not) without
    # selling, and record when it would have fired: the report compares selling then with holding.
    insider_alarm_watch: bool = True
    # How often watch mode (insider_alarm off) reads the holders. Recording doesn't need the selling alarm's 2 s:
    # at 24/7 trigger rates that poll alone was ~4k RPC calls an hour, over Helius's free ~1M a month.
    insider_watch_poll_s: float = 10.0
    # The buyback monitor (strategy/buyback_watch.py, research/BOOST_MONITOR_OCT26.md): ten minutes after each of the
    # bot's own graduations and this many others an hour, pump.fun's buyback read from the chain (SOL a coin, buys,
    # their rhythm, who signs, the share boosted; ~3 RPC requests a coin, its own client); a message when they change.
    # Alerts only: nothing in the trading reads it (only the on-chain switch, boost_enabled, pauses buys).
    buyback_watch: bool = True
    # Nov 7, crowding watch D (strategy/crowd_watch.py): who else sells into the buyback before our sale, on ~10 of
    # the bot's boosted coins a day (tokens, counts and times only; ~25k Helius credits a month; Helius only)
    crowd_watch: bool = True
    buyback_watch_per_hour: float = Field(default=12.0, ge=0)
    # Nov 8 (strategy/pump_channel_watch.py): pump.fun's developer channel (t.me/s/pump_tech_updates, public HTML),
    # read every 6 h; a message for each new post. pump.fun announces program changes there days ahead.
    pump_channel_watch: bool = True
    # Nov 8, the RPC cut (research/RPC_CUT_NOV08.md; neither is in the certification's fingerprint):
    # feed_reads: with the scanner finding coins on-chain, the node already pushes every write to a curve, so a held
    # coin's 2 s curve read, a quiet watched coin's read and the insider watch's curve read take the feed's last write
    # where it is the chain's state (data/feed_prices.py), with a backstop read on-chain every 10 s (held) or 5 min
    # (watched). quiet_pool_reads: a graduated coin is priced from its pool every 10 s between the hybrid's verdict
    # (g+60) and 10 s before the buyback agent's window (g+284), 2 s elsewhere: no exit acts on a price in between.
    # feed_narrow: the feed subscribes to writes from its lookup level (45%) up only, one subscription per byte value
    # (125 instead of 2): ~85% fewer websocket bytes while up, but the public node dropped the connection every ~40 s
    # with them (none with two) and delivered fewer writes than the level predicts: OFF until tried on Helius with
    # the doctor watching the feed's drops. A node that refuses them gets the two broad ones.
    feed_reads: bool = True
    quiet_pool_reads: bool = True
    feed_narrow: bool = False


class StrategiesConfig(BaseModel):
    boost: BoostStrategyConfig = Field(default_factory=BoostStrategyConfig)
    migration: MigrationStrategyConfig = Field(default_factory=MigrationStrategyConfig)
    momentum: MomentumStrategyConfig = Field(default_factory=MomentumStrategyConfig)
    curve: CurveStrategyConfig = Field(default_factory=CurveStrategyConfig)
    copytrade: CopyTradeStrategyConfig = Field(default_factory=CopyTradeStrategyConfig)
    swing: SwingStrategyConfig = Field(default_factory=SwingStrategyConfig)


class TakeProfitLevel(BaseModel):
    gain_pct: float        # e.g. 100 = price doubled
    sell_fraction: float   # fraction of the ORIGINAL position to sell at this level


class ExitConfig(BaseModel):
    stop_loss_pct: float = 25.0
    take_profits: list[TakeProfitLevel] = Field(
        default_factory=lambda: [
            TakeProfitLevel(gain_pct=100, sell_fraction=0.5),  # take the initial stake out at 2x
            TakeProfitLevel(gain_pct=300, sell_fraction=0.25),
        ]
    )
    trailing_activate_pct: float = 40.0
    trailing_distance_pct: float = 25.0
    # Trail tightens as gains grow: distance shrinks by this factor per doubling above activation.
    trailing_tighten: float = 0.85
    min_trailing_distance_pct: float = 12.0
    # Volatility-adaptive trail: distance = mult x the token's own 5-minute volatility (0 = off).
    trailing_vol_mult: float = 0.0
    trailing_vol_max_pct: float = 35.0
    breakeven_after_first_tp: bool = True
    time_stop_minutes: float = 45.0
    time_stop_min_gain_pct: float = 10.0
    max_hold_hours: float = 24.0
    emergency_liquidity_drop_pct: float = 50.0
    emergency_price_crash_pct: float = 45.0
    exit_on_creator_sell: bool = True
    # --- exit speed ---
    check_interval_s: float = 2.0     # how often open positions are re-priced from the price feed
    # Read held tokens' price straight from the pool on-chain (no indexer delay) this often.
    # Costs one RPC call per interval while you hold something (Helius free = 1M calls/month:
    # 2 s is about 1.3M/month if you hold positions around the clock, so keep >= 2 s on the free tier).
    fast_price: bool = True
    fast_price_interval_s: float = 2.0
    # Holding a bonding-curve token when it graduates: sell this % of it during the BOOST window
    # (the protocol buys for 5 minutes after graduation). 0 = off.
    sell_into_boost_pct: float = 0.0
    # Sell at once when pump.fun says the buyback for this coin is finished (COMPLETED) or isn't coming
    # (NONE), instead of waiting for boost_sell_after_s: there's no buyer left to sell into.
    sell_when_boost_done: bool = False
    # ...this many seconds after graduation (the window closes 30 s before BOOST ends at 300 s). Selling
    # later in the window did better in the Aug-Sep 2026 data (research/DEEP_RESEARCH.md, #11).
    boost_sell_after_s: float = 20.0
    # Ideas #263: from boost_agent_from_s after graduation, sell when pump.fun's buyback agent is next seen buying (its
    # buys lift the price ~1.9% for ~3 s, every ~12 s; research/margin_study.py: ~+0.4-0.8 points a trade), at
    # the latest at boost_agent_deadline_s. Off, or a boost_sell_after_s outside that window: the sale stays at
    # boost_sell_after_s. On for BOOST since Oct 13 (Ideas #310).
    boost_sell_on_agent_buy: bool = False
    boost_agent_from_s: float = 294.0
    boost_agent_deadline_s: float = 306.0
    # Nov 9 (Ideas #393, research/SALE_TIMING_NOV08.md; built on the owner's yes, OFF until a held-changes midnight:
    # turning it on is a settings change, a new certification test): with boost_sell_on_agent_buy, sell on the agent's
    # buy that leaves at most this much SOL in the pool's boost vault, from boost_vault_from_s, instead of its first
    # buy from boost_agent_from_s; boost_agent_deadline_s stays the last resort. Keyed to the agent's money, a faster
    # agent can't push the sale past its last buy (the clock rule's risk: one more Nov 4-sized speed-up would put ~39%
    # of 294-306 s sales after it, -4.45 points a graduate). ~3.1 SOL is ~5 buys to come, where the clock rule sold on
    # F. A vault never read falls back to the clock rule. 0 = off (and then outside the fingerprint).
    boost_vault_sale_sol: float = Field(default=0.0, ge=0)
    boost_vault_from_s: float = Field(default=240.0, ge=0)
    # Ideas #216/#217: sell a coin still on the bonding curve once its price has stayed this % below our entry for
    # dead_coin_hold_s (coins that sink that far almost never graduate; the bot otherwise holds them to the curve
    # time stop, ~-70 to -90%, and they block a slot). 0 = off.
    dead_coin_pct: float = 0.0
    dead_coin_hold_s: float = 5.0
    # Ideas #265: the hybrid exit. boost_hybrid_at_s after graduation, sell unless the coin is already at
    # boost_hybrid_hold_x its graduation price (most of October's 3x+ coins were by 30 s); otherwise hold to the normal
    # BOOST sale. Cuts the slow sliders, keeps most jackpots. 0 = off.
    boost_hybrid_at_s: float = 0.0
    boost_hybrid_hold_x: float = 1.1
    # Sell whatever is left this many seconds after graduation (a failed BOOST sell gets a second
    # try once the window closes). 0 = off.
    exit_after_graduation_s: float = 0.0
    # Move a take-profit that lands just above a crowd wall (2x/3x/5x/10x the graduation market cap,
    # round market caps) to just below it, so we sell before the crowd's orders fill.
    front_run_walls: bool = False
    wall_window_pct: float = 8.0   # a target up to 8% above a wall counts as "just above"
    wall_buffer_pct: float = 3.0   # sell this far below the wall


class StrategyExitOverrides(BaseModel):
    migration: dict = Field(default_factory=lambda: {"stop_loss_pct": 22.0})
    momentum: dict = Field(
        default_factory=lambda: {
            "stop_loss_pct": 15.0,
            "trailing_activate_pct": 25.0,
            "trailing_distance_pct": 15.0,
            "time_stop_minutes": 120.0,
            "time_stop_min_gain_pct": 5.0,
            "max_hold_hours": 72.0,
        }
    )
    curve: dict = Field(default_factory=lambda: {"stop_loss_pct": 30.0, "time_stop_minutes": 20.0})
    copytrade: dict = Field(default_factory=dict)
    # BOOST trades: stop at -30%, sell everything 3 minutes after graduation (into the buyback), no
    # other exits. Liquidity "drops" when the coin moves from the curve to its pool, so that
    # emergency is off; a price crash still sells.
    boost: dict = Field(default_factory=lambda: {
        # No stop: coins crash through a stop within a second, so stops filled near -50% and cost more than
        # they saved (Sept 28 sweep). The one-update crash exit is a stop too, so it's off as well.
        "stop_loss_pct": 100.0, "emergency_price_crash_pct": 1e9,
        "take_profits": [], "trailing_activate_pct": 1e9, "breakeven_after_first_tp": False,
        # a coin still on the curve after 2 hours isn't going to graduate soon; free the slot
        "time_stop_minutes": 120.0, "time_stop_min_gain_pct": 1e9,
        "max_hold_hours": 6.0, "exit_on_creator_sell": False,
        # sell 300 s after graduation: the buyback runs until ~340-390 s (Ideas #78); 270-300 s beat 180 s
        "emergency_liquidity_drop_pct": 1e9, "sell_into_boost_pct": 100.0, "boost_sell_after_s": 300.0,
        "exit_after_graduation_s": 360.0, "sell_when_boost_done": True,
        # the 300 s sale lands just after one of the buyback agent's buys (#263): confirmed Oct 13 on a fresh day's
        # 53 held coins, +1.06 points a graduate [90% +0.24, +1.94] (research/LEADS_OCT13.md, Ideas #310)
        "boost_sell_on_agent_buy": True,
        # the hybrid (#265): at g+30 sell a coin under 1.1x its graduation price, hold the rest to the sale above.
        # The exit every study since Oct 10 measures against; on by default since Oct 13 (it was opt-in)
        "boost_hybrid_at_s": 30.0,
    })
    # Swing trades are closed by the daily rule; these only guard against a crash between checks.
    swing: dict = Field(default_factory=lambda: {
        "stop_loss_pct": 30.0, "take_profits": [], "trailing_activate_pct": 1e9, "breakeven_after_first_tp": False,
        "time_stop_minutes": 1e9, "max_hold_hours": 24.0 * 180, "exit_on_creator_sell": False,
        # big coins trade in many pools; a switch of the price feed's pool is not a rug
        "emergency_liquidity_drop_pct": 90.0,
    })


class RiskConfig(BaseModel):
    starting_balance_sol: float = 5.0  # paper mode bankroll
    risk_per_trade_pct: float = 1.5    # % of equity lost if the stop loss is hit
    max_position_pct: float = 8.0      # hard cap on a single position (% of equity)
    min_position_sol: float = 0.05
    max_position_sol: float = 2.0
    max_pool_share_pct: float = 1.5    # never be more than this % of pool liquidity
    max_open_positions: int = 5
    max_positions_per_strategy: int = 3
    max_total_exposure_pct: float = 35.0
    daily_loss_limit_pct: float = 8.0
    # Ideas #293: hit the daily loss limit this many times within weekly_window_days and new entries pause for
    # weekly_pause_days more days (0 = off). Simulated (research/pause_rule_study.py) it trims the worst runs when bad
    # days come in stretches and costs a little when they don't; at 1% a trade it hardly ever fires.
    weekly_limit_hits: int = 3
    weekly_window_days: int = 7
    weekly_pause_days: int = 3
    max_drawdown_pct: float = 25.0     # from equity peak: kill switch
    # In paper mode the kill switch, the daily loss limit and the loss-streak cooldown only report when real
    # money would have stopped; paper keeps buying. BOOST is a lottery (many small losses, rare 10x coins):
    # replayed over 300 trades at the paper size (~5-7% a trade) a 25-30% drawdown kill switch tripped in
    # 97-100% of runs, good months included, so a paper test that obeyed it would stop before it measured
    # anything (research/coin_types_study.py, POSTMORTEM "Kill switch"). Real money always obeys them.
    paper_ignores_pauses: bool = True   # (and with it, paper trades the minimum size when a drawdown makes the
                                         # computed size smaller, instead of stopping; real money skips those)
    consecutive_loss_cooldown: int = 4
    cooldown_minutes: float = 60.0
    token_reentry_cooldown_minutes: float = 120.0
    reserve_sol: float = 0.05          # always keep for fees
    min_edge_multiple: float = 2.5     # expected move must be >= cost * this
    # Thin overnight hours (06-10 UTC = 2-6 AM Eastern): spreads ~40% wider. >0 = demand this edge
    # multiple instead during those hours.
    quiet_hours_edge_multiple: float = 0.0
    quiet_hours_utc: list[int] = Field(default_factory=lambda: [6, 10])
    # A position that can't be sold for this long (every attempt failed while online) is written
    # off: it stops blocking a position slot. The tokens stay in the wallet.
    unsellable_after_minutes: float = 30.0
    unsellable_min_attempts: int = 12
    # Auto-pause a strategy whose recent trades lose money (profit factor below the floor).
    strategy_review_trades: int = 25
    strategy_min_profit_factor: float = 0.8


class ExecutionConfig(BaseModel):
    # "jupiter" for everything, or "auto" = PumpPortal for bonding-curve tokens, Jupiter otherwise.
    # "build": every swap from Jupiter's fee-free router (/build: pump.fun curve, PumpSwap, all DEXes),
    # assembled, signed and sent by the bot: no PumpPortal 0.5% and no Jupiter fee (Ideas #86). Check it
    # first with `memebot swap-check`.
    # Oct 5: "build" is the default (#218: ~1 point a trade cheaper); `memebot live-check --swap` dry-runs it
    router: Literal["jupiter", "auto", "build"] = "build"
    # the most compute units a "build" swap may ask for: each one asks for what its simulation used x1.3 (+10k), up to
    # this; the priority fee in SOL is the same either way, spread over fewer units (live audit, Oct 10)
    build_compute_units: int = 300_000
    # Live only, off (0): ask Jupiter's /build for a blockhash that expires this many slots out instead of ~150, so
    # a dropped sale is known dead and rebuilt sooner (40: ~8-10 s instead of ~30 s; web round, Oct 11). Too short
    # and a slow RPC lets sends expire before they land: check the first real fills before turning it on.
    build_blockhash_slots: int = 0
    # Simulate every transaction the bot builds from a third-party API (PumpPortal) before sending it, and
    # refuse one that would fail or move more SOL out of the wallet than the order allows (Ideas #133). Since Oct 15
    # a third-party transaction is simulated whatever this says, urgent sales included (live-path audit, finding 1).
    simulate_before_send: bool = True
    # A second RPC node (another provider than api.rpc_url): a transaction record counts, and a fill is booked from
    # it, only when this node returns the same one. Set it before real money (outside review, round 5: one dishonest
    # node could report a sale that never landed). Empty: the main node is trusted.
    verify_rpc_url: str = ""
    # Live only: price the priority fee from what recent transactions on the trade's own pool paid (Ideas #132;
    # pump.fun's program when the pool isn't known) instead of the fixed priority_fee_sol: this percentile, for a
    # trade of this many compute units, clamped. Buys
    # that set a lower fee (BOOST) keep the lower one; urgent sells still pay 3x.
    dynamic_priority_fee: bool = False
    priority_fee_percentile: float = 75.0
    priority_fee_compute_units: int = 200_000
    priority_fee_min_sol: float = 0.00005
    # the ceiling: 0.003 until Oct 13 was 6% of a 0.05 SOL trade; 0.0005 is 1% (research/LIVE_READINESS.md, #132)
    priority_fee_max_sol: float = 0.0005
    default_slippage_bps: int = 300
    curve_slippage_bps: int = 1500
    emergency_slippage_bps: int = 2500
    # Sells and PumpPortal / build trades; x3 when urgent. 0.0001 since Oct 5: pump.fun transactions pay a
    # fraction of the old 0.0005 and BOOST sales aren't a race (#218, research/COSTS.md)
    priority_fee_sol: float = 0.0001
    jito_tip_sol: float = 0.0          # extra tip on PumpPortal trades (not used by Jupiter routes)
    # Jupiter picks its own priority fee. This is our estimate of it per transaction, used by the
    # cost model and paper trading. Kept conservative on purpose.
    jupiter_tx_cost_sol: float = 0.0005
    # Every new token needs a token account (~0.002 SOL deposit). Close it after a full exit to get
    # the deposit back. On a small bankroll these deposits add up fast.
    close_empty_accounts: bool = True
    aggregator_fee_bps: int = 50     # PumpPortal trade-local fee (0.5%)
    confirm_timeout_s: float = 45.0
    max_retries: int = 2
    # Let Jupiter pick slippage (RTSE) instead of passing slippageBps.
    jupiter_auto_slippage: bool = True
    # Retried non-emergency sells never widen past this for their first 3 tries (loose slippage
    # invites sandwich bots). Emergencies and stuck exits can go wider.
    max_normal_slippage_bps: int = 1200
    # The widest any sale ever goes, whatever the other limits say. A normal retried sale stops at
    # emergency_slippage_bps; an urgent one (a crash, a rug) may widen to this. It was 9,900 (a 99% loss allowed) for
    # both after 6 failed tries: a stuck exit signed away almost all of the quote (live-path audit Oct 15, finding 4).
    max_slippage_bps: int = 5000
    # Live only: this often (0 = never) the wallet's tokens are compared with the open positions, since an order
    # whose outcome was unknown can leave tokens without a position, or a position whose tokens are gone. Tokens
    # worth reconcile_min_sol or more held without a position get one alert each (and are sold through the normal
    # sell path if reconcile_sell_orphans is on); a position with no tokens on two checks in a row is closed.
    reconcile_interval_s: float = 600.0
    reconcile_min_sol: float = 0.001
    reconcile_sell_orphans: bool = False
    # Live only (Oct 26, round 4): the wallet's SOL, tokens and the vault's stablecoin against the journal's books,
    # this often (0 = never) and 30 s after each trade; report only (portfolio/books_check.py). An alert when what
    # the books can't explain stays over books_drift_alert_sol on two checks in a row (`memebot reconcile`).
    books_check_interval_s: float = 300.0
    books_drift_alert_sol: float = 0.005


class PaperConfig(BaseModel):
    latency_ms: int = 900
    fail_rate: float = 0.04        # chance a transaction fails to land
    extra_slippage_bps: int = 80   # random adverse slippage on top of modeled impact
    seed: int | None = None


class PaperTestsConfig(BaseModel):
    """The registered paper tests of Nov 15 (the owner's "A"; research/PAPER_TESTS_NOV15.md), one flag each. Each
    keeps a paper book of its own in the journal (table paper_tests): no order, no position, nothing in the paper
    wallet, the vault, BOOST's slots, its certification or its fingerprint. They run in paper mode, on the on-chain
    curve feed (strategies.boost.scan_source "fallback" or "chain"). Their rules are frozen in the code
    (strategy/late_curve.py): only on/off is a setting."""

    l99: bool = True     # the late-curve rule on the 5-s look (`memebot l99`)
    # Nov 21 (the owner's "1"; research/PAPER_TEST_SD300_NOV21.md): the free-plan sudden-death filter as a flag on
    # today's buys (strategy/sd300.py, `memebot sd300`). It records and scores; it never changes a buy. It needs
    # paper mode and a Helius RPC (getTransactionsForAddress)
    sd300: bool = True


class RecordersConfig(BaseModel):
    """Nov 21 (the owner's "Part 1"; research/quant/RECORDERS_NOV21.md; strategy/recorders.py): report-only recorders
    for a later registered study. They keep what the bot already reads or is pushed (no RPC request of their own), in
    the journal table recorder_rows; nothing about trading reads them, and nothing they keep is shown (doctor: counts
    only). `part1` switches all of them; each item has its own switch under it."""

    part1: bool = True
    looks: bool = True          # 1: the curve at each scan for 2 min after each look, and when the curve completed
    shadow_flags: bool = True   # 2: why the shadow book didn't trade a look-buy (race cut, no candle entry, other)
    agent: bool = True          # 3: the buyback agent's last buy, from the decision paths' reads
    fills: bool = True          # 4: each paper fill against its decided price and the trades in its 2 s
    watch: bool = True          # 5: the changepoint sale and the insider watch's balance series, never acted on
    retain_days: float = 120.0  # rows older than this are deleted (0 = kept forever)


class NotifyConfig(BaseModel):
    weekly_research: bool = True       # a weekly research summary next to the daily one (Ideas #139)
    # Nov 12 (the owner: "remind me"): a message (kind "status") the first time each registered test turns READY,
    # with its one command (memebot/today.py's calendar; never a result)
    test_reminders: bool = True
    # Nov 16 (the owner's yes): the certification's and the warning's verdicts alone (no score or result), for /today
    # and one message the day either turns (memebot/today.py verdict_words, in a separate process every 6 h)
    verdicts: bool = True
    telegram_enabled: bool = False
    # Accept commands (/status, /pause, /sellall ...) from your Telegram chat. Only the chat id
    # in TELEGRAM_CHAT_ID is obeyed; messages from anyone else are ignored.
    telegram_commands: bool = True
    # /update from your Telegram chat: download the newest version of the bot (a fast-forward `git pull`)
    # and restart it on the new code. For a home PC you can't reach during the week. Needs `memebot
    # supervise` (it starts the bot again). Off by default; /restart works either way.
    telegram_allow_update: bool = False
    notify_on: list[str] = Field(
        default_factory=lambda: ["buy", "sell", "halt", "error", "daily", "status", "review"])
    # Email reports (set EMAIL_ADDRESS and EMAIL_APP_PASSWORD in .env; test with `memebot test-email`)
    email_enabled: bool = True
    email_smtp_host: str = "smtp.gmail.com"
    email_smtp_port: int = 465
    email_instant: list[str] = Field(default_factory=lambda: ["halt", "error", "status", "review"])
    email_digest: list[str] = Field(default_factory=lambda: ["buy", "sell"])
    email_digest_minutes: float = 60.0   # buys/sells are bundled into one email this often (0 = each)
    email_max_per_hour: int = 12         # beyond this, alerts are folded into the digest


class StorageConfig(BaseModel):
    db_path: str = "data/memebot.db"
    log_dir: str = "logs"
    # Old skip/error events and evaluation snapshots are deleted after this many days so the
    # database doesn't grow forever. Trades, positions, equity and ML observations are kept.
    retain_days: float = 45.0
    # The raw curve trades and price paths saved at BOOST triggers (#136/#137) are the bulkiest tables;
    # their features stay on the shadow trades. Deleted after this many days (0 = keep forever).
    raw_retain_days: float = 120.0
    warn_size_mb: float = 2000.0       # the daily summary warns when the journal is bigger than this
    # Ideas #229: every night a copy of the journal goes to <its folder>/backups (SQLite's online backup, safe
    # while running); this many newest copies are kept (0 = no backups). A power cut can't take the record with it.
    backup_keep: int = 7


class CrowdConfig(BaseModel):
    """Free trade feed for graduated tokens (GeckoTerminal) and crowd-footprint checks."""

    pool_trades: bool = True
    rps: float = 0.4                 # GeckoTerminal's free limit is ~30/min; stay well below
    loop_interval_s: float = 15.0
    position_poll_s: float = 30.0    # open positions: creator sells, crowd exits
    candidate_poll_s: float = 60.0
    min_score_to_poll: float = 45.0  # only candidates that could plausibly become trades
    max_polls_per_cycle: int = 6
    flow_window_minutes: float = 30.0  # flow stats for graduated tokens use this recent window
    # Save every graduation's price each minute (`memebot migration-curve`, the after-graduation baseline)
    record_migration_curves: bool = True
    # minutes after each graduation to record; 120 feeds the after-graduation baseline (Ideas #160)
    migration_curve_minutes: int = 120


class NarrativeConfig(BaseModel):
    """Narrative radar: bursts of launches sharing a keyword = something just went viral."""

    enabled: bool = True
    window_minutes: float = 10.0
    min_launches: int = 5       # launches with the keyword inside the window
    min_heat: float = 4.0       # ... and at least this many times its normal rate


class ResilienceConfig(BaseModel):
    """Running unattended on a home PC: internet drops, crashes, restarts."""

    offline_after_s: float = 45.0   # no API call got through for this long = offline
    resume_grace_s: float = 120.0   # after reconnecting, wait this long (fresh data) before new trades
    heartbeat_interval_s: float = 300.0  # ping HEARTBEAT_URL (healthchecks.io) this often
    downtime_alert_minutes: float = 10.0  # on start, report downtime longer than this
    keep_awake: bool = True         # ask Windows/macOS not to idle-sleep while the bot runs (ends with the bot)
    sleep_gap_s: float = 90.0       # a gap this long between the bot's 5 s checks = the computer slept (or froze)
    popup_when_blocked: bool = True  # Windows: a message box when a web filter blocks the bot (VPN dropped)


class MLConfig(BaseModel):
    """Our own prediction models (memebot train / memebot import-redpump)."""

    enabled: bool = True
    model_dir: str = "models"
    record_observations: bool = True   # collect training data (features + outcomes) while running
    rug_block_threshold: float = 0.85  # reject if P(rug) is at least this
    min_auc: float = 0.62              # quality gate: out-of-sample ROC-AUC needed before a model is used
    min_samples: int = 300
    # Curve strategy: only watch launches whose P(graduate) is at least this multiple of the base rate.
    min_graduation_lift: float = 2.0
    fetch_launch_metadata: bool = True


class ReputationConfig(BaseModel):
    """Dev wallet reputation database."""

    enabled: bool = True
    max_creator_rugs: int = 2          # hard reject a creator whose tokens collapsed this many times
    max_funder_rugger_creators: int = 2  # hard reject if the creator's funder also funded this many ruggers
    trace_funders: bool = True         # 2 RPC calls per new creator evaluated (cached forever)
    graduation_bonus_points: float = 4.0
    prune_days: float = 30.0
    # Look up the creator's full launch history on pump.fun (one cached request per creator). In real
    # data, serial launchers' coins and coins from creators whose earlier coins all died did 5-10 points
    # a trade worse (research/DEEP_RESEARCH.md, #4). 0 turns a rule off.
    creator_history: bool = True
    max_creator_launches: int = 20              # reject creators with this many earlier launches
    max_launches_without_graduation: int = 5    # ...or this many earlier launches and none graduated


class MoneyManagerConfig(BaseModel):
    """Ideas #292, your idea: grow the trading bankroll with its own profits (nothing banked) until it reaches
    `target_sol`, then bank everything above that in the profit vault. "auto" is the bankroll at which one BOOST
    trade reaches its best size, where its own price impact takes half the edge (memebot/portfolio/capacity.py,
    research/capacity_study.py: ~1 SOL a trade at a 4% edge, ~20 SOL of bankroll at 5% a trade); more money than
    that can't be put to work. Off by default; with it on, profit_sweep's stable_pct is not used."""

    enabled: bool = False
    target_sol: float | Literal["auto"] = "auto"
    assumed_edge_pct: float = 4.0      # a trade's edge at small size after fees (paper measures the real one)
    cap_size_at_optimum: bool = True   # and never buy more than the best size, whatever the bankroll


class ProfitSweepConfig(BaseModel):
    """Move part of every profit into a stablecoin vault the bot never trades."""

    enabled: bool = True
    stable_pct: float = 50.0           # % of each realized profit swept to USDC
    min_sweep_sol: float = 0.1         # batch small profits until at least this much is pending
    only_above_start: bool = True      # never sweep while the account is below its starting bankroll
    stable_mint: str = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"  # USDC


class ColdSweepConfig(BaseModel):
    """Ideas #32 (Oct 26, round 4; research/COLD_SWEEP_OCT26.md): what the trading bankroll holds above `keep_sol`, and
    the vault's USDC, goes to a cold wallet you hold (hardware or phone), in one plain transfer the bot builds and
    checks itself. Its address is pinned at the PC with `memebot cold-address set`, outside this file and never from
    Telegram; the bot never holds its key. Off by default; live only (paper says once a day what it would move)."""

    enabled: bool = False
    keep_sol: float = 5.0          # the trading bankroll to keep (cash and open positions at cost): the stake budget
    min_sweep_sol: float = 0.1     # less than this above keep_sol stays (each transfer pays a fee)
    daily_cap_sol: float = 2.0     # at most this much SOL leaves in any 24 hours, whatever the excess
    usdc: bool = True              # also move the profit vault's USDC (all of it: the bot never trades it)
    min_sweep_usdc: float = 10.0
    daily_cap_usdc: float = 500.0
    hold_hours: float = 24.0       # a new or changed address gets nothing for this long after the bot first sees it


class ReviewConfig(BaseModel):
    """Nightly trade review written by Claude (needs ANTHROPIC_API_KEY)."""

    enabled: bool = True
    hour_utc: int = 0
    model: str = "claude-opus-5-5"   # Nov 9, the owner: Opus 5.5 (cheaper than Opus 5, same features used here)
    effort: Literal["low", "medium", "high", "xhigh", "max"] = "high"
    lookback_hours: float = 24.0
    out_dir: str = "reports"


class RegimeConfig(BaseModel):
    enabled: bool = True
    min_multiplier: float = 0.25
    max_multiplier: float = 1.25
    update_interval_s: float = 300.0


class Config(BaseModel):
    mode: Literal["paper", "live"] = "paper"
    api: ApiConfig = Field(default_factory=ApiConfig)
    discovery: DiscoveryConfig = Field(default_factory=DiscoveryConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    scoring: ScoringWeights = Field(default_factory=ScoringWeights)
    strategies: StrategiesConfig = Field(default_factory=StrategiesConfig)
    exits: ExitConfig = Field(default_factory=ExitConfig)
    exit_overrides: StrategyExitOverrides = Field(default_factory=StrategyExitOverrides)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    paper: PaperConfig = Field(default_factory=PaperConfig)
    paper_tests: PaperTestsConfig = Field(default_factory=PaperTestsConfig)
    recorders: RecordersConfig = Field(default_factory=RecordersConfig)
    notify: NotifyConfig = Field(default_factory=NotifyConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    resilience: ResilienceConfig = Field(default_factory=ResilienceConfig)
    narrative: NarrativeConfig = Field(default_factory=NarrativeConfig)
    crowd: CrowdConfig = Field(default_factory=CrowdConfig)
    regime: RegimeConfig = Field(default_factory=RegimeConfig)
    ml: MLConfig = Field(default_factory=MLConfig)
    reputation: ReputationConfig = Field(default_factory=ReputationConfig)
    profit_sweep: ProfitSweepConfig = Field(default_factory=ProfitSweepConfig)
    money_manager: MoneyManagerConfig = Field(default_factory=MoneyManagerConfig)
    cold_sweep: ColdSweepConfig = Field(default_factory=ColdSweepConfig)
    review: ReviewConfig = Field(default_factory=ReviewConfig)

    @field_validator("mode")
    @classmethod
    def _mode_lower(cls, v: str) -> str:
        return v.lower()

    def exits_for(self, strategy: str) -> ExitConfig:
        """Base exit config merged with the strategy's built-in overrides and then the user's. A user's
        exit_overrides.<strategy> section only changes the keys it names: before Oct 8 it replaced the built-in dict,
        so `memebot set exit_overrides.boost.boost_hybrid_at_s=30` silently gave BOOST a 25% stop and no 300 s sale.
        Values are type-checked (a "50%" fails at load, not inside every exit decision)."""
        field = StrategyExitOverrides.model_fields.get(strategy)
        builtin = field.default_factory() if field is not None and field.default_factory else {}
        user = getattr(self.exit_overrides, strategy, None) or {}
        merged = {**builtin, **user}
        if not merged:
            return self.exits
        return ExitConfig.model_validate({**self.exits.model_dump(), **merged})

    def strategy_config(self, name: str) -> StrategyToggle:
        return getattr(self.strategies, name)


class Secrets(BaseModel):
    """Read from the environment only. Never logged or persisted."""

    wallet_private_key: str | None = None  # base58 secret key
    wallet_keypair_path: str | None = None  # or a Solana CLI JSON keypair file
    jupiter_api_key: str | None = None
    rugcheck_api_key: str | None = None
    pumpportal_api_key: str | None = None  # metered data (account/token trades) for copy trading
    helius_api_key: str | None = None
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    anthropic_api_key: str | None = None
    email_address: str | None = None       # Gmail address that sends the reports
    email_app_password: str | None = None  # Gmail app password (not your normal password)
    email_to: str | None = None            # where reports go (defaults to email_address)
    heartbeat_url: str | None = None       # healthchecks.io ping URL: emails you if the bot goes silent
    totp_secret: str | None = None         # memebot totp-setup: Telegram's second factor (Oct 26 security review)

    @classmethod
    def from_env(cls) -> "Secrets":
        return cls(
            wallet_private_key=os.getenv("MEMEBOT_WALLET_PRIVATE_KEY") or None,
            wallet_keypair_path=os.getenv("MEMEBOT_WALLET_KEYPAIR_PATH") or None,
            jupiter_api_key=os.getenv("JUPITER_API_KEY") or None,
            rugcheck_api_key=os.getenv("RUGCHECK_API_KEY") or None,
            pumpportal_api_key=os.getenv("PUMPPORTAL_API_KEY") or None,
            helius_api_key=os.getenv("HELIUS_API_KEY") or None,
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID") or None,
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
            email_address=(os.getenv("EMAIL_ADDRESS") or "").strip() or None,
            # Google shows app passwords as "abcd efgh ijkl mnop"; the spaces are not part of it.
            email_app_password=(os.getenv("EMAIL_APP_PASSWORD") or "").replace(" ", "").strip() or None,
            email_to=(os.getenv("EMAIL_TO") or "").strip() or None,
            heartbeat_url=(os.getenv("HEARTBEAT_URL") or "").strip() or None,
            totp_secret=(os.getenv("MEMEBOT_TOTP_SECRET") or "").strip() or None,
        )

    def __repr__(self) -> str:  # never leak secrets through repr/logging
        present = [k for k, v in self.model_dump().items() if v]
        return f"Secrets(set={present})"

    __str__ = __repr__

    def __rich_repr__(self):  # pydantic's own __rich_repr__ (console.print, pretty_repr) lists every value
        yield "set", [k for k, v in self.model_dump().items() if v]

    def secret_values(self) -> list[str]:
        """The secrets themselves (8+ characters, longest first), to take out of any text verbatim."""
        vals = {v for k, v in self.model_dump().items() if v and len(v) >= 8 and k != "telegram_chat_id"}
        return sorted(vals, key=len, reverse=True)


def load_dotenv(path: str | Path = ".env") -> None:
    """Minimal .env loader (KEY=VALUE lines). Existing env vars win. Empty values are skipped, and if a key
    appears twice the last line with a value wins: `.env.example` ships with empty lines such as
    `HELIUS_API_KEY=`, and a key pasted further down must not lose to them."""
    p = Path(path)
    if not p.exists():
        return
    values: dict[str, str] = {}
    for raw in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():   # Notepad may add a BOM
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if value:
            values[key] = value
    for key, value in values.items():
        if not os.environ.get(key):
            os.environ[key] = value


def load_config(path: str | Path | None = "config.yaml") -> Config:
    data: dict = {}
    if path is not None and Path(path).exists():
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig")) or {}
    cfg = Config.model_validate(data)
    for name in StrategyExitOverrides.model_fields:   # a bad exit override fails here, not in every exit decision
        cfg.exits_for(name)
    helius = os.getenv("HELIUS_API_KEY")
    if helius and cfg.api.rpc_url == ApiConfig().rpc_url:
        cfg.api.rpc_url = f"https://mainnet.helius-rpc.com/?api-key={helius}"
    return cfg


# Defaults that research changed, and why: a config.yaml written before the change silently keeps the old
# behaviour. (path, test on the user's explicit value, why the default changed)
STALE_SETTINGS = (
    (("strategies", "migration", "enabled"), lambda v: v is True,
     "the migration strategy loses ~7% a trade after fees on 2,344 graduations (research/POSTMORTEM.md); "
     "the default is now off"),
    (("strategies", "momentum", "enabled"), lambda v: v is True,
     "momentum did no better than random entries on real data; the default is off"),
    (("strategies", "boost", "enabled"), lambda v: v is False,
     "BOOST is the one strategy still being paper-tested; its shadow switch keeps it from trading "
     "while its shadow trades lose"),
    (("strategies", "boost", "shadow_gate_mode"), lambda v: v not in ("graduation", "average"),
     "unknown switch mode: use \"graduation\" (the default) or \"average\""),
    (("strategies", "boost", "shadow_gate"), lambda v: v is False,
     "without the shadow switch, BOOST keeps trading through its losing stretches"),
    (("strategies", "boost", "shadow_min_avg_pct"), lambda v: isinstance(v, (int, float)) and v < 5,
     "a +5% bar (not 0%) cut the worst replayed drawdown from 78% to 50% (research/POSTMORTEM.md)"),
    (("execution", "router"), lambda v: v in ("auto", "jupiter"),
     "the fee-free route is the default since Oct 5 (~1 point a trade cheaper, Ideas #218); switch with "
     "`memebot set execution.router=build`"),
    (("execution", "priority_fee_sol"), lambda v: isinstance(v, (int, float)) and v > 0.0001,
     "0.0001 SOL is the default since Oct 5 (pump.fun transactions pay a fraction of more, Ideas #218); "
     "`memebot set execution.priority_fee_sol=0.0001`"),
    (("strategies", "boost", "priority_fee_sol"), lambda v: isinstance(v, (int, float)) and v > 0.0001,
     "0.0001 SOL is the default since Oct 5 (Ideas #218); `memebot set strategies.boost.priority_fee_sol=0.0001`"),
    (("strategies", "boost", "max_frac"), lambda v: isinstance(v, (int, float)) and v <= 0.85,
     "the bot now watches coins first seen up to 97% and buys at buy_frac (85%); a lower max_frac skips the "
     "coins that move fastest"),
)


def stale_settings(raw: dict) -> list[str]:
    """Warnings for settings in a config file that override a default research has since changed, and for an
    exits.<strategy> section, which the bot never reads (BOOST's exits are exit_overrides.boost)."""
    out = []
    for name, section in ((raw.get("exits") or {}) if isinstance(raw.get("exits"), dict) else {}).items():
        if name in StrategyExitOverrides.model_fields and isinstance(section, dict):
            out.append(f"config.yaml has an exits.{name} section, which the bot ignores: move its lines to "
                       f"exit_overrides.{name} (e.g. memebot set exit_overrides.{name}.KEY=VALUE).")
    for path, is_stale, why in STALE_SETTINGS:
        node = raw
        for key in path:
            node = node.get(key) if isinstance(node, dict) else None
        if node is not None and is_stale(node):
            out.append(f"config.yaml sets {'.'.join(path)}: {node!r}, but {why}.")
    return out


def setting_problem(key: str) -> str | None:
    """Why the dotted `key` names nothing the bot reads, or None. Settings the config doesn't know are ignored without
    a word, so `memebot set exits.boost.x=...` saved fine and changed nothing (BOOST's exits are
    exit_overrides.boost; Oct 8). exit_overrides.<strategy>.<key> takes the exits' keys; other dicts take any key."""
    import types
    import typing

    node: object = Config
    parts = key.split(".")
    for i, part in enumerate(parts):
        here = ".".join(parts[:i + 1])
        if isinstance(node, type) and issubclass(node, BaseModel):
            fields = node.model_fields
            if part not in fields:
                hint = (f"; a strategy's own exits are exit_overrides.{'.'.join(parts[1:])}"
                        if parts[0] == "exits" and part in StrategyExitOverrides.model_fields else "")
                if parts[0] == "cold_sweep" and part == "address":   # Oct 26, round 4: pinned outside config.yaml
                    hint = "; the cold address is pinned at the PC with `memebot cold-address set ADDRESS`"
                return f"{here} is not a setting{hint}"
            ann = fields[part].annotation
            if typing.get_origin(ann) in (typing.Union, types.UnionType):   # `X | None`: the model, if one
                ann = next((a for a in typing.get_args(ann) if isinstance(a, type) and issubclass(a, BaseModel)),
                           ann)
            node = ExitConfig if node is StrategyExitOverrides else ann   # exit_overrides.<strategy>.<exit setting>
        else:
            # a dict (variants, extra headers) takes any key; past a plain value nothing more can follow
            is_dict = node is dict or typing.get_origin(node) is dict
            return None if is_dict else f"{'.'.join(parts[:i])} is a single value, not a section"
    return None


def live_trading_confirmed() -> bool:
    return os.getenv(LIVE_CONFIRM_ENV, "").strip().lower() == "yes"
