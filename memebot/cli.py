"""Command line interface.

  memebot init                 create config.yaml and .env from the examples
  memebot check <MINT>         full safety + score report for one token (no trading)
  memebot run                  start the bot (paper mode unless config says live)
  memebot supervise            start the bot and restart it if it crashes/freezes (use this 24/7)
  memebot update               list a new version, install exactly it once you type yes, restart
  memebot test-email           send a test email (Gmail reports)
  memebot simulate             run the bot on a synthetic market (offline)
  memebot fetch-history        download real 1-minute candles (GeckoTerminal) for backtesting
  memebot backtest             replay real candles through entry rules + the bot's exit logic
  memebot report               performance stats from the trade journal
  memebot status               equity, today's PnL, halts and open positions
  memebot train                train rug/pump models on the bot's own labeled journal
  memebot migration-curve      typical price path in the first 20 min after graduations (BOOST check)
  memebot import-redpump       train the launch graduation model on the RED-PUMP-2026 dataset
  memebot review               Claude reviews recent trading and proposes config changes
  memebot resume-strategy X    un-pause a strategy that was auto-paused for losing
  memebot wallet new|show      create a fresh trading wallet / show balance
  memebot wallet reclaim       close empty token accounts to get their deposits back
  memebot reset-kill-switch    re-enable trading after the drawdown kill switch fired
  memebot reconcile            live: the books against the wallet; `accept` a deposit/withdrawal as yours
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import shutil
import signal
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .config import LIVE_CONFIRM_ENV, PUBLIC_RPC_HOST, Config, Secrets, live_trading_confirmed, load_config, load_dotenv

console = Console()
log = logging.getLogger("memebot")


# ---------------------------------------------------------------- builders
def build_live_components(cfg: Config, secrets: Secrets, store=None):
    from .analysis.flow import CreatorRegistry
    from .analysis.reputation import ReputationDB
    from .analysis.safety import SafetyInspector
    from .data.dexscreener import DexScreener
    from .data.jupiter import Jupiter
    from .data.provider import LiveMarketData
    from .data.rugcheck import RugCheck
    from .data.solana_rpc import SolanaRpc

    a = cfg.api
    dex = DexScreener(a.dexscreener_base_url, a.dexscreener_rps, timeout_s=a.timeout_s)
    jup = Jupiter(a.jupiter_base_url, a.jupiter_rps, api_key=secrets.jupiter_api_key, timeout_s=a.timeout_s)
    rpc = SolanaRpc(a.rpc_url, a.rpc_rps, timeout_s=a.timeout_s)
    rug = RugCheck(a.rugcheck_base_url, a.rugcheck_rps, api_key=secrets.rugcheck_api_key, timeout_s=a.timeout_s) \
        if cfg.safety.use_rugcheck else None
    creators = CreatorRegistry()
    reputation = ReputationDB(store, rpc) if (store is not None and cfg.reputation.enabled) else None
    pumpfun = None
    if cfg.reputation.enabled and cfg.reputation.creator_history:
        from .data.pumpfun import PumpFunApi

        pumpfun = PumpFunApi(timeout_s=a.timeout_s)
    inspector = SafetyInspector(cfg.safety, rpc, jup, rug, creators, reputation, cfg.reputation, pumpfun=pumpfun)
    market = LiveMarketData(dex, jup, inspector)
    market.reputation = reputation
    clients = [c for c in (dex, jup, rpc, rug, pumpfun) if c is not None]
    return market, dex, jup, rpc, creators, clients


# ---------------------------------------------------------------- commands
def cmd_init(args: argparse.Namespace) -> int:
    from .profiles import apply_overrides, bankroll_overrides

    root = Path(__file__).resolve().parent.parent
    overrides = bankroll_overrides(args.bankroll) if args.bankroll else {}
    for src, dst in (("config.example.yaml", args.config), (".env.example", ".env")):
        if Path(dst).exists():
            console.print(f"[yellow]{dst} already exists, leaving it alone[/]")
            if overrides and dst == args.config:
                console.print(f"  To use the {args.bankroll} SOL settings, delete {dst} and run this again.")
            continue
        s = root / src
        if not s.exists():
            console.print(f"[red]{src} not found[/]")
            continue
        if overrides and dst == args.config:
            Path(dst).write_text(apply_overrides(s.read_text(encoding="utf-8"), overrides), encoding="utf-8")
            console.print(f"[green]created {dst}[/] tuned for a {args.bankroll} SOL bankroll:")
            for (sec, key), val in overrides.items():
                console.print(f"  {sec}.{key} = {val}")
        else:
            shutil.copy(s, dst)
            console.print(f"[green]created {dst}[/]")
    if args.bankroll:
        _print_fee_drag(load_config(args.config) if Path(args.config).exists() else Config())
    console.print("Next: edit .env (Jupiter API key, RPC), then run [bold]memebot check <mint>[/] or "
                  "[bold]memebot run[/].")
    return 0


def _print_fee_drag(cfg: Config) -> None:
    """What a typical position pays in costs, so small accounts see the fee drag up front."""
    from .models import Stage
    from .risk.costs import CostModel

    r = cfg.risk
    b = r.starting_balance_sol
    size = b * r.risk_per_trade_pct / cfg.exits.stop_loss_pct
    size = max(r.min_position_sol, min(size, r.max_position_sol, b * r.max_position_pct / 100.0))
    cost = CostModel(cfg.execution).round_trip(size, Stage.MIGRATED, 60_000, 130.0, 250_000, "pumpswap", 1.0)
    console.print(
        f"Typical position: {size:.3f} SOL. Buying and selling a fresh pump.fun graduate costs about "
        f"{cost.total_pct:.1f}% of it (pool fees {cost.venue_pct:.1f}%, Jupiter {cost.aggregator_pct:.1f}%, "
        f"network fees {cost.fixed_pct:.1f}%, price impact + slippage {cost.impact_pct + cost.slippage_pct:.1f}%). "
        f"A trade is only taken when its target move is at least {r.min_edge_multiple}x that "
        f"(about {cost.total_pct * r.min_edge_multiple:.0f}%)."
    )


async def _check(cfg: Config, secrets: Secrets, mint: str, size_sol: float) -> int:
    import time

    from .analysis.scoring import score_token
    from .discovery.sources import resolve_stage
    from .models import Candidate
    from .risk.costs import CostModel
    from .strategy.base import EvalContext
    from .strategy.strategies import build_strategies

    market, dex, jup, rpc, creators, clients = build_live_components(cfg, secrets)
    try:
        now = time.time()
        snaps = await market.snapshots([mint])
        snap = snaps.get(mint)
        cand = Candidate(mint=mint, source="manual")
        if snap:
            cand.stage = resolve_stage(cand, snap, now)
            cand.symbol = mint[:6]
        safety = await market.safety(cand, snap, None)
        if safety.passed:
            ok, why = await market.pretrade_check(cand, snap)
            safety.checks["honeypot_test_sell"] = "ok" if ok else why
            if not ok:
                safety.fail(why)
        t = Table(title=f"Token check: {mint}", show_lines=False)
        t.add_column("item")
        t.add_column("value")
        if snap:
            t.add_row("stage", cand.stage.value)
            t.add_row("price", f"${snap.price_usd:.10g}" if snap.price_usd else "?")
            t.add_row("market cap", f"${snap.market_cap_usd:,.0f}" if snap.market_cap_usd else "?")
            t.add_row("liquidity", f"${snap.liquidity_usd:,.0f}" if snap.liquidity_usd else "?")
            t.add_row("volume 1h", f"${snap.volume_1h:,.0f}" if snap.volume_1h else "?")
            t.add_row("change 5m / 1h", f"{snap.price_change_5m}% / {snap.price_change_1h}%")
            t.add_row("organic score", f"{snap.organic_score}")
            t.add_row("holders", f"{snap.holder_count}")
            t.add_row("socials", ", ".join(sorted(snap.socials)) or "none")
        else:
            t.add_row("market data", "[yellow]not found on DexScreener/Jupiter[/]")
        verdict = "[green]PASS[/]" if safety.passed else "[red]FAIL[/]"
        t.add_row("safety", verdict)
        for r in safety.hard_fails:
            t.add_row("  hard fail", f"[red]{r}[/]")
        for r in safety.warnings:
            t.add_row("  warning", f"[yellow]{r}[/]")
        for k, v in safety.checks.items():
            t.add_row(f"  {k}", str(v))
        if snap and safety.passed:
            score = score_token(snap, cand.stage, cfg.scoring, safety, None, cand.socials)
            t.add_row("score", f"[bold]{score.total:.0f}[/]/100  {' '.join(score.reasons)}")
            for k, v in score.components.items():
                t.add_row(f"  {k}", f"{v:.2f}")
            ctx = EvalContext(cand=cand, snap=snap, safety=safety, score=score, now=now)
            for s in build_strategies(cfg.strategies):
                sig = s.evaluate(ctx) if s.enabled else None
                t.add_row(f"strategy {s.name}", ("[green]BUY: " + sig.reason + "[/]") if sig else
                          ("-" if s.enabled else "disabled"))
            cost = CostModel(cfg.execution).round_trip(size_sol, cand.stage, snap.liquidity_usd, snap.sol_price_usd,
                                                       snap.market_cap_usd, snap.dex_id, snap.age_hours(now))
            t.add_row(f"round-trip cost @ {size_sol} SOL",
                      f"{cost.total_pct:.1f}% (fees {cost.venue_pct + cost.aggregator_pct:.1f}%, "
                      f"tx {cost.fixed_pct:.1f}%, impact {cost.impact_pct:.1f}%)")
        console.print(t)
        return 0 if safety.passed else 1
    finally:
        for c in clients:
            await c.close()


def cmd_check(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    return asyncio.run(_check(cfg, Secrets.from_env(), args.mint, args.size))


async def _run(cfg: Config, secrets: Secrets, config_path: str | None = None) -> int:
    from .data.pumpportal import PumpPortalStream, PumpPortalTrader
    from .discovery.sources import poll_dexscreener, poll_jupiter
    from .engine import Engine
    from .execution.paper import PaperExecutor
    from .notify.telegram import MultiNotifier, Notifier, TelegramNotifier
    from .portfolio.store import Store
    from .supervisor import HEARTBEAT_ENV, RESTART_ENV
    from .utils.net import NET
    from .utils.usage import METER

    store = Store(cfg.storage.db_path)
    market, dex, jup, rpc, creators, clients = build_live_components(cfg, secrets, store)
    # every request counted, the RPC's credits against the month's budget (Oct 26, round 4: utils/usage.py)
    METER.configure(cfg.api.rpc_url, cfg.api.rpc_monthly_credits, cfg.api.rpc_cycle_day, cfg.api.rpc_throttle, store)
    from .utils.pressure import PRESSURE

    # Nov 22: the background readers share one bucket on the billed node and yield a busy second to the others
    PRESSURE.billed_host, PRESSURE.second_count = METER.billed_host, METER.second_count
    d = cfg.discovery
    stream = None
    if d.pumpportal_new_tokens or d.pumpportal_migrations or cfg.strategies.copytrade.enabled:
        stream = PumpPortalStream(cfg.api.pumpportal_ws_url, new_tokens=d.pumpportal_new_tokens,
                                  migrations=d.pumpportal_migrations, api_key=secrets.pumpportal_api_key)
        if cfg.strategies.copytrade.enabled and not secrets.pumpportal_api_key:
            console.print("[yellow]Copy trading is on but PUMPPORTAL_API_KEY is empty: PumpPortal's wallet-trade "
                          "feed is metered and needs a key, so copied wallets' trades may never arrive.[/]")
    pollers = []
    if d.dexscreener_profiles or d.dexscreener_boosts:
        pollers.append(lambda: poll_dexscreener(dex, d.dexscreener_profiles, d.dexscreener_boosts))
    if d.jupiter_trending:
        pollers.append(lambda: poll_jupiter(jup, d.jupiter_trending_interval))

    wallet_balance = None
    if cfg.mode == "live":
        from .execution.live import LiveExecutor
        from .execution.wallet import Wallet

        if cfg.execution.router != "build":
            console.print(f"[red]Not starting real money with execution.router {cfg.execution.router!r}:[/] it signs "
                          "transactions built whole by Jupiter's /order or PumpPortal, which the bot can only "
                          "simulate, not check instruction by instruction (outside review, round 5). Set it back: "
                          "`memebot set execution.router=build`.")
            return 1
        wallet = Wallet.from_secrets(secrets)
        pp = PumpPortalTrader(cfg.api.pumpportal_trade_url, 2.0)
        clients.append(pp)
        verify = None
        if cfg.execution.verify_rpc_url:
            from .data.solana_rpc import SolanaRpc

            verify = SolanaRpc(cfg.execution.verify_rpc_url, cfg.api.rpc_rps, timeout_s=cfg.api.timeout_s)
            verify.meter_tag = "rpc:verify"
            clients.append(verify)
        else:
            console.print("[yellow]No second RPC node (execution.verify_rpc_url): fills are booked from one node's "
                          "word. Set one from another provider before trading real money.[/]")
        executor = LiveExecutor(cfg.execution, wallet, rpc, jup, pp, verify_rpc=verify)
        why = paper_journal_reason(store)
        if why:
            console.print(f"[red]Not starting real money on this journal:[/] {why}. Paper positions, the paper kill "
                          f"switch and paper equity would carry into live trading. Start a fresh journal for real "
                          f"money (`memebot new-journal` keeps the paper one), then run again.")
            return 1
        bal = await rpc.get_balance_sol(wallet.pubkey)
        console.print(f"[bold red]LIVE TRADING[/] with wallet {wallet.pubkey} (balance {bal:.4f} SOL)")
        wallet_balance = lambda: rpc.get_balance_sol(wallet.pubkey)  # noqa: E731
    else:
        executor = PaperExecutor(cfg.paper, cfg.execution)
        console.print(f"[bold green]PAPER TRADING[/] with a simulated {cfg.risk.starting_balance_sol} SOL bankroll")

    channels: list[Notifier] = []
    tg_out = None
    if cfg.notify.telegram_enabled and secrets.telegram_bot_token and secrets.telegram_chat_id:
        tg_out = TelegramNotifier(secrets.telegram_bot_token, secrets.telegram_chat_id, cfg.notify.notify_on)
        channels.append(tg_out)
    emailer = None
    if cfg.notify.email_enabled and secrets.email_address and secrets.email_app_password:
        from .notify.email import EmailNotifier

        emailer = EmailNotifier(cfg.notify, secrets.email_address, secrets.email_app_password, secrets.email_to)
        channels.append(emailer)
        console.print(f"Email reports on: to {emailer.to}")
    notifier = MultiNotifier(channels, cfg.notify.notify_on)
    ml = None
    if cfg.ml.enabled:
        from .ml.model import MLScorer, sklearn_available

        if sklearn_available():
            ml = MLScorer(cfg.ml.model_dir)
            if ml.models:
                console.print(f"ML models active: {', '.join(sorted(ml.models))}")
        else:
            console.print('[dim]ML disabled (scikit-learn not installed: pip install -e ".[ml]")[/]')
    metadata = None
    if cfg.strategies.curve.enabled and cfg.ml.fetch_launch_metadata:
        from .data.metadata import MetadataFetcher

        metadata = MetadataFetcher()
    engine = Engine(cfg, market, executor, store, notifier=notifier, stream=stream, discovery_pollers=pollers,
                    wallet_balance=wallet_balance, creators=creators, reputation=market.reputation, ml=ml,
                    metadata=metadata, net=NET)
    engine.config_path = config_path
    engine.telegram_out = tg_out
    if cfg.mode == "live":
        engine.portfolio.cash_sol = bal   # the wallet, not the paper bankroll, until the next balance read
    if cfg.exits.fast_price:
        from .data.pool_price import PoolPriceWatcher

        engine.pool_prices = PoolPriceWatcher(rpc)
        # the vault-keyed sale (#393) reads each held pool's boost vault in the same request
        engine.pool_prices.read_boost_vault = cfg.exits_for("boost").boost_vault_sale_sol > 0
    if cfg.crowd.pool_trades:
        from .data.geckoterminal import GeckoTerminal

        gt = GeckoTerminal(cfg.api.geckoterminal_base_url, rate_per_s=cfg.crowd.rps, timeout_s=cfg.api.timeout_s)
        clients.append(gt)
        engine.pool_feed = gt
    if cfg.strategies.swing.enabled:
        from .data.geckoterminal import GeckoTerminal
        from .strategy.swing import SwingPlanner

        swing_gt = GeckoTerminal(cfg.api.geckoterminal_base_url, rate_per_s=0.2, timeout_s=cfg.api.timeout_s)
        clients.append(swing_gt)
        engine.swing = SwingPlanner(cfg.strategies.swing, swing_gt)
    if cfg.strategies.boost.enabled:
        from .data.pumpfun import PumpFunApi, PumpSwapApi
        from .risk.costs import CostModel
        from .strategy.boost import BoostScanner

        scan_api = PumpFunApi(rate_per_s=0.5, timeout_s=cfg.api.timeout_s)  # own rate limit: never waits on lookups
        scan_api.max_retries = 0  # a missed scan is replaced by the next one seconds later
        swap_api = PumpSwapApi(timeout_s=cfg.api.timeout_s)
        record_api = PumpSwapApi(rate_per_s=0.5, timeout_s=cfg.api.timeout_s)  # tapes and price paths only
        scan_api.meter_tag, record_api.meter_tag = "pumpfun:scan", "pumpswap-api:record"
        clients += [scan_api, swap_api, record_api]
        book_api, book_record = swap_api, record_api
        if cfg.strategies.boost.shadow_data_source != "pumpfun":
            # the shadow book's results from GeckoTerminal's candles while swap-api fails (Oct 26, round 4;
            # research/SHADOW_DATA_FALLBACK_OCT26.md); tapes and 1-second paths still need swap-api
            from .data.gecko_shadow import GeckoShadowApi, ShadowDataFallback
            from .data.geckoterminal import GeckoTerminal

            gt = GeckoTerminal(cfg.api.geckoterminal_base_url, rate_per_s=0.4, timeout_s=max(cfg.api.timeout_s, 30.0))
            gt.meter_tag = "geckoterminal:shadow"   # Nov 22: its answers by status in the doctor, apart from the others
            from .utils.gt_budget import GT_BUDGET

            # Nov 23: the process's one GeckoTerminal budget, the shadow book's trades first and the follow-ups from
            # what's left; a 429 backs everything off instead of a 20-60 s wait inside each request
            gt.budget = GT_BUDGET
            clients.append(gt)
            gecko, bcfg = GeckoShadowApi(gt), cfg.strategies.boost
            chain = None
            if bcfg.shadow_chain_rescue:   # Nov 9: a coin GeckoTerminal gives up on is scored from its on-chain trades
                from .data.chain_candles import ChainCandles
                from .data.shadow_rescue import ChainRescue
                from .data.solana_rpc import SolanaRpc

                candle_rpc = SolanaRpc(cfg.api.rpc_url, 0.3 if PUBLIC_RPC_HOST in cfg.api.rpc_url else 2.0,
                                       timeout_s=max(cfg.api.timeout_s, 30.0), max_retries=1)
                candle_rpc.meter_tag = "rpc:candles"
                candle_rpc.background = True   # Nov 22: yields to the scanner and the exits (utils/pressure.py)
                clients.append(candle_rpc)
                # Nov 22: read in the background, one coin at a time and paced (data/shadow_rescue.py); the book's
                # pass only asks and never waits for the chain
                chain = ChainRescue(ChainCandles(candle_rpc), store)
                engine.extra_runners.append(chain.run)
            book_api = ShadowDataFallback(swap_api, gecko, bcfg.shadow_data_source, bcfg.shadow_fallback_after_s,
                                          tertiary=chain, store=store)
            book_record = ShadowDataFallback(record_api, gecko, bcfg.shadow_data_source, bcfg.shadow_fallback_after_s,
                                             tertiary=chain)
        holder_rpc = None
        if cfg.strategies.boost.record_trigger_context and PUBLIC_RPC_HOST not in cfg.api.rpc_url:
            # its own client: a rate-limited holder lookup must not pause the RPC that prices open positions
            from .data.solana_rpc import SolanaRpc

            holder_rpc = SolanaRpc(cfg.api.rpc_url, 2.0, timeout_s=cfg.api.timeout_s, max_retries=0)
            holder_rpc.meter_tag = "rpc:holders"
            clients.append(holder_rpc)
            console.print("BOOST: recording the largest holders at every trigger (private RPC)")
        elif cfg.strategies.boost.record_trigger_context:
            console.print("[yellow]BOOST: not recording holders at triggers: the public Solana RPC refuses that "
                          "lookup. Set HELIUS_API_KEY in .env (free at helius.dev) to record them.[/]")
        engine.boost_api = scan_api
        engine.pumpswap = swap_api
        engine.shadow = boost_book(cfg, store, api=book_api, costs=CostModel(cfg.execution), rpc=holder_rpc,
                                   record_api=book_record)
        if hasattr(book_api, "restore_state"):
            # Nov 22: the lookup counts kept in the journal come back (a restart no longer starts a coin's 19 over),
            # and the trades open before this version are seeded from their age; the chain's reader learns the book
            import time as _time

            if getattr(book_api, "tertiary", None) is not None:
                book_api.tertiary.book = engine.shadow
            try:
                restored, seeded = book_api.restore_state(engine.shadow.trades, _time.time())
                if restored or seeded:
                    console.print(f"BOOST: shadow lookups kept for {restored} coin(s), {seeded} open trade(s) seeded "
                                  f"from their age")
            except Exception as exc:   # the counts start afresh: nothing else depends on them
                console.print(f"[yellow]BOOST: the shadow lookups kept in the journal couldn't be read ({exc})[/]")
        if cfg.strategies.boost.chain_tape and PUBLIC_RPC_HOST not in cfg.api.rpc_url:
            # Nov 6: the tape and the crowd at the buy from the chain while pump.fun's list refuses (Helius only:
            # getTransactionsForAddress), on a client of its own
            from .data.chain_tape import ChainTape
            from .data.solana_rpc import SolanaRpc

            tape_rpc = SolanaRpc(cfg.api.rpc_url, 1.0, timeout_s=max(cfg.api.timeout_s, 30.0), max_retries=1)
            tape_rpc.meter_tag = ChainTape.meter_tag
            tape_rpc.background = True   # Nov 22: history by block time: yields to trading (utils/pressure.py)
            clients.append(tape_rpc)
            engine.shadow.tape_chain = ChainTape(tape_rpc)
        from .utils.usage import host_of

        if cfg.strategies.boost.chain_paths and "helius" in host_of(cfg.api.rpc_url):
            # Nov 21: the decision paths from the chain too (pump.fun's list refuses them), paced by the RPC budget;
            # Helius only (getTransactionsForAddress is its method)
            from .data.chain_paths import ChainPaths
            from .data.solana_rpc import SolanaRpc

            dpath_rpc = SolanaRpc(cfg.api.rpc_url, 1.0, timeout_s=max(cfg.api.timeout_s, 30.0), max_retries=1)
            dpath_rpc.meter_tag = ChainPaths.meter_tag
            dpath_rpc.background = True   # Nov 22: yields to the scanner and the exits (utils/pressure.py)
            clients.append(dpath_rpc)
            engine.shadow.path_chain = ChainPaths(dpath_rpc, store)
        engine.boost_scanner = BoostScanner(cfg.strategies.boost, already_seen=engine.shadow.seen())
        bc = cfg.strategies.boost
        if bc.buyback_watch:
            from .data.solana_rpc import SolanaRpc
            from .strategy.buyback_watch import BuybackWatch

            # its own client: its reads must never queue behind the ones that price open positions
            bb_rpc = SolanaRpc(cfg.api.rpc_url, 0.5 if PUBLIC_RPC_HOST in cfg.api.rpc_url else 1.0,
                               timeout_s=cfg.api.timeout_s, max_retries=0)
            bb_rpc.meter_tag = "rpc:buyback"
            bb_rpc.background = True   # Nov 22: nothing in the trading reads it: yields (utils/pressure.py)
            clients.append(bb_rpc)
            engine.buyback_watch = BuybackWatch(store, bb_rpc, bc.buyback_watch_per_hour)
            if bc.crowd_watch and PUBLIC_RPC_HOST not in cfg.api.rpc_url:
                from .data.chain_tape import ChainTape
                from .strategy.crowd_watch import CrowdWatch

                # its own slow client: a coin's ~30 reads wait for nothing the bot trades on
                cw_rpc = SolanaRpc(cfg.api.rpc_url, 0.5, timeout_s=max(cfg.api.timeout_s, 30.0), max_retries=0)
                cw_rpc.meter_tag = "rpc:crowd"
                cw_rpc.background = True   # Nov 22: likewise
                clients.append(cw_rpc)
                engine.crowd_watch = CrowdWatch(store, cw_rpc, ChainTape(cw_rpc))
        if bc.pump_channel_watch:
            from .strategy.pump_channel_watch import PumpChannelWatch

            engine.pump_channel = PumpChannelWatch(store)   # pump.fun's developer channel, every 6 h (Nov 8)
            clients.append(engine.pump_channel.api)
        if bc.scan_source != "board":
            from .data.curve_feed import ScanSources, feed_for

            feed = feed_for(cfg)
            feed.rpc.meter_tag = "rpc:curve_feed"
            clients.append(feed.rpc)
            if stream is not None:
                stream.taps.append(feed.note_event)   # each launch names its curve: no lookup for it
            engine.extra_runners.append(feed.run)
            engine.boost_api = ScanSources(scan_api, feed, bc.scan_source, bc.chain_fallback_after_s)
            if bc.feed_reads and engine.pool_prices is not None:   # Nov 8: the feed's writes price what it follows
                from .data.feed_prices import FeedCurvePrices

                engine.pool_prices = FeedCurvePrices(engine.pool_prices, feed)
            console.print("BOOST: finding coins on-chain " + ("only (strategies.boost.scan_source=chain)"
                          if bc.scan_source == "chain" else f"whenever pump.fun's board has failed for "
                          f"{bc.chain_fallback_after_s:.0f} s (strategies.boost.scan_source=fallback)"))
            if cfg.mode == "paper" and cfg.paper_tests.l99:
                # Nov 15: the registered paper tests (research/PAPER_TESTS_NOV15.md) on a client of their own: their
                # reads never queue with the ones that price BOOST's positions. Paper books only: no executor
                from .data.solana_rpc import SolanaRpc
                from .strategy.late_curve import LateCurve, quick_pools
                from .strategy.paper_tests import Book

                pt_rpc = SolanaRpc(cfg.api.rpc_url, 1.0 if PUBLIC_RPC_HOST in cfg.api.rpc_url else 4.0,
                                   timeout_s=cfg.api.timeout_s, max_retries=0)
                pt_rpc.meter_tag = "rpc:paper_tests"
                clients.append(pt_rpc)
                engine.paper_tests.append(LateCurve(Book(store, "l99"), feed, quick_pools(pt_rpc),
                                                    clock=engine.clock.now, spawn=engine._spawn))
                console.print("Paper test L99 (the late-curve rule) is running: its own paper book, `memebot l99`")
        elif cfg.mode == "paper" and cfg.paper_tests.l99:
            console.print("[yellow]Paper test L99 is idle: it needs the on-chain curve feed "
                          "(strategies.boost.scan_source fallback or chain; changing that starts a new certification "
                          "test: tell Claude first).[/]")
        if cfg.mode == "paper" and cfg.paper_tests.sd300 and "helius" in host_of(cfg.api.rpc_url):
            # Nov 21: paper test SD300 (research/PAPER_TEST_SD300_NOV21.md), a flag on BOOST's buys, on a client of
            # its own (getTransactionsForAddress is Helius's): its reads never queue with BOOST's. No executor
            from .data.chain_tape import ChainTape
            from .data.solana_rpc import SolanaRpc
            from .strategy.paper_tests import Book
            from .strategy.sd300 import METER_TAG, SD300, grad_source

            sd_rpc = SolanaRpc(cfg.api.rpc_url, 2.0, timeout_s=max(cfg.api.timeout_s, 30.0), max_retries=0)
            sd_rpc.meter_tag = METER_TAG
            clients.append(sd_rpc)
            sd_tape = ChainTape(sd_rpc)
            sd_tape.meter_tag = METER_TAG
            try:   # the frozen model is checked by its SHA-256: a changed file leaves the test off, never the bot
                engine.sd300 = SD300(Book(store, "sd300"), sd_tape, clock=engine.clock.now, spawn=engine._spawn,
                                     grad_of=grad_source(store, engine.shadow,
                                                         feed if bc.scan_source != "board" else None))
                console.print("Paper test SD300 (the sudden-death filter, a flag on BOOST's buys) is running: it "
                              "never changes a buy, `memebot sd300`")
            except (OSError, ValueError) as exc:
                console.print(f"[yellow]Paper test SD300 is off: {exc}[/]")
        elif cfg.mode == "paper" and cfg.paper_tests.sd300:
            console.print("[yellow]Paper test SD300 is idle: it needs a Helius RPC (HELIUS_API_KEY in .env).[/]")
        if (bc.insider_alarm or bc.insider_alarm_watch) and PUBLIC_RPC_HOST not in cfg.api.rpc_url:
            from .data.solana_rpc import SolanaRpc
            from .strategy.insider_alarm import InsiderAlarm

            alarm_rpc = SolanaRpc(cfg.api.rpc_url, 5.0, timeout_s=cfg.api.timeout_s, max_retries=0)
            alarm_rpc.meter_tag = "rpc:insider"
            clients.append(alarm_rpc)
            engine.insider_alarm = InsiderAlarm(alarm_rpc, bc.insider_alarm_share, bc.insider_alarm_top_k)
            console.print(f"BOOST: selling on the curve if the largest holders sell {bc.insider_alarm_share:.0%} "
                          f"of their bag (insider alarm)" if bc.insider_alarm else
                          "BOOST: watching the largest holders of every coin at the buy point (insider alarm, "
                          "record only)")
        elif bc.insider_alarm:
            console.print("[yellow]BOOST: the insider alarm needs a private RPC (HELIUS_API_KEY in .env); "
                          "it is off.[/]")
    engine.heartbeat_file = os.getenv(HEARTBEAT_ENV) or None
    engine.check_updates = True
    engine.restart_note = os.getenv(RESTART_ENV) or None
    NET.offline_after_s = cfg.resilience.offline_after_s
    if emailer is not None:
        engine.extra_runners.append(emailer.run)
    engine.extra_runners.append(lambda: METER.run(store, notifier))   # hourly into the journal, an alert past budget
    engine.extra_runners.append(METER.watch_loop)   # Nov 22: the event loop's stalls into the same rows (a measurement)
    engine.heartbeat_alarm = bool(secrets.heartbeat_url)   # the start message says so when it isn't set
    if secrets.heartbeat_url:
        from .notify.heartbeat import Heartbeat

        heartbeat = Heartbeat(secrets.heartbeat_url, cfg.resilience.heartbeat_interval_s)
        engine.extra_runners.append(heartbeat.run)
    if cfg.review.enabled:
        from .review import run_review

        async def review_hook() -> None:
            try:
                res = await run_review(store, cfg)
            except Exception as exc:   # a failed review must never take anything else down
                log.warning("daily review failed: %s", exc)
                return
            log.info("daily review: %s", res.path if res.ok else res.error)
            if res.ok or not res.error or "credentials" not in res.error:
                await notifier.send("review", res.telegram_text())

        engine.review_hook = review_hook
    commander = None
    if cfg.notify.telegram_enabled and cfg.notify.telegram_commands and secrets.telegram_bot_token \
            and secrets.telegram_chat_id:
        from .notify.telegram_bot import TelegramCommander

        commander = TelegramCommander(secrets.telegram_bot_token, secrets.telegram_chat_id, engine)
        engine.telegram = commander
        engine.extra_runners.append(commander.run)

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, engine.stop)
        except NotImplementedError:  # Windows
            pass
    try:
        await engine.run()
    finally:
        console.print(engine.summary_line())
        for c in clients:
            await c.close()
        if commander is not None:
            await commander.close()
        if metadata is not None:
            await metadata.close()
        await notifier.close()
        if market.reputation is not None:
            market.reputation.flush()
        store.close()
    return engine.exit_code


def cmd_set(args: argparse.Namespace) -> int:
    """`memebot set key=value ...`: change settings in config.yaml without hand-editing YAML. The edited file must
    load (every setting is checked) or nothing is written."""
    import tempfile

    import yaml

    from .utils.yaml_edit import set_value

    path = Path(args.config)
    if not path.exists():
        console.print(f"[red]no {path}[/]: run `memebot init` first")
        return 1
    from .config import setting_problem

    text = path.read_text(encoding="utf-8-sig")
    changes = []
    for item in args.pairs:
        key, sep, raw = item.partition("=")
        if not sep or not key.strip():
            console.print(f"[red]{item!r}[/]: write it as section.key=value, e.g. execution.router=build")
            return 1
        problem = setting_problem(key.strip())
        if problem:   # the config would load and silently ignore it
            console.print(f"[red]Not changed:[/] {problem}")
            return 1
        # the config mixes fractions (buy_frac 0.85) and percents (max_drawdown_pct 25): catch the easy mix-up
        name = key.strip().rsplit(".", 1)[-1]
        number = yaml.safe_load(raw) if raw.strip() else None
        if isinstance(number, (int, float)) and not isinstance(number, bool):
            if name.endswith("_frac") and not 0 < number <= 1:
                console.print(f"[red]Not changed:[/] {key.strip()} is a fraction (0.85 = 85%), so {raw.strip()} "
                              f"can't be right")
                return 1
            if name.endswith("_pct") and 0 < number < 1:
                console.print(f"[yellow]Note:[/] {key.strip()} is in percent: {raw.strip()} means {number}%, not "
                              f"{number * 100:g}%. If you meant {number * 100:g}%, set it to {number * 100:g}.")
        value = yaml.safe_load(raw) if raw.strip() else ""
        text, old = set_value(text, key.strip(), value)
        changes.append((key.strip(), old, raw.strip()))
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as tmp:
        tmp.write(text)
    try:
        load_config(tmp.name)
    except Exception as exc:
        console.print(f"[red]Not changed:[/] that would make {path} invalid: {exc}")
        return 1
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    # a setting in the certification's fingerprint starts a new test at the next UTC midnight, with a higher bar: say
    # so, so it's a choice (the thirteenth review, Oct 26: net-check's advice to set scan_source didn't)
    from .strategy.boost import FILL_MODEL
    from .strategy.certify import policy_fingerprint

    try:
        before = policy_fingerprint(load_config(str(path)), FILL_MODEL)
    except Exception:
        before = None
    path.write_text(text, encoding="utf-8")
    for key, old, new in changes:
        console.print(f"  {key}: {old if old is not None else '(not set)'} -> {new}", highlight=False)
    if before is not None and policy_fingerprint(load_config(str(path)), FILL_MODEL) != before:
        console.print("[yellow]This changes the certification's settings:[/] its running test stops scoring, and the "
                      "bot starts a new test (with a higher bar) at its next start, from the next 00:00 UTC.")
    console.print("Saved. Restart the bot to use it: [bold]memebot restart[/]")
    return 0


def cmd_cold_address(args: argparse.Namespace) -> int:
    """`memebot cold-address [show | set ADDRESS | clear]` (Oct 26, round 4; research/COLD_SWEEP_OCT26.md): the cold
    sweep's address, pinned in a file outside the bot's folder, at the PC's keyboard only (Telegram can't)."""
    import time as _time

    from .execution.cold_sweep import pin_command

    hot = None
    try:   # the trading wallet itself is refused as a cold address
        from .execution.wallet import Wallet

        hot = Wallet.from_secrets(Secrets.from_env()).pubkey
    except Exception:
        pass
    return pin_command(args.action, args.address, now=_time.time(), hot=hot)


def paper_journal_reason(store) -> str | None:
    """Why this journal must not start a live run, or None: it was last run in paper mode or holds paper trades
    (engine audit, Oct 6)."""
    if store.kv_get("mode") == "paper":
        return "it was last run in paper mode"
    try:
        n = store.query("SELECT COUNT(*) AS n FROM trades WHERE simulated = 1")[0]["n"]
    except Exception:
        n = 0
    return f"it holds {n} paper trades" if n else None


def warn_stale_settings(path: str) -> list[str]:
    """Settings in config.yaml that override a default research has since changed (Ideas #142)."""
    import yaml

    from .config import stale_settings

    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8-sig")) or {} if Path(path).exists() else {}
    except Exception:
        return []
    msgs = stale_settings(raw)
    for m in msgs:
        console.print(f"[yellow]Heads up:[/] {m} Delete that line to use the new default, or keep it on purpose.")
        logging.getLogger("memebot").warning("stale setting: %s", m)
    return msgs


def boost_book(cfg, store, **kw):
    """The BOOST shadow book with the bot's own exits (the report's exit-timing line measures from its sale time)."""
    from .risk.costs import CostModel
    from .strategy.boost import ShadowBook

    ex = cfg.exits_for("boost")
    kw.setdefault("costs", CostModel(cfg.execution))
    book = ShadowBook(cfg.strategies.boost, store, stop_pct=ex.stop_loss_pct, exit_after_s=ex.boost_sell_after_s,
                      curve_time_stop_s=ex.time_stop_minutes * 60 if ex.time_stop_minutes < 1e6 else None,
                      hybrid_at_s=ex.boost_hybrid_at_s, hybrid_hold_x=ex.boost_hybrid_hold_x, **kw)
    if "api" not in kw and store is not None:   # a reader of the journal (report, live-check, dashboard): score
        import time as _time  # what the running bot hasn't yet, in memory only

        book.policy_once(_time.time(), max_n=10**6, persist=False)
        book.history_cache = True   # the report reads the whole book three times (Oct 26, round 4)
    return book


def cmd_run(args: argparse.Namespace) -> int:
    from .supervisor import EXIT_ALREADY_RUNNING, EXIT_REFUSED
    from .utils.logging import setup_logging
    from .utils.singleton import AlreadyRunning, InstanceLock

    try:
        cfg = load_config(args.config)
    except Exception as exc:
        console.print(f"[red]Could not load {args.config}:[/] {exc}")
        return EXIT_REFUSED
    if args.paper:
        cfg.mode = "paper"
    setup_logging(cfg.storage.log_dir, args.log_level, Secrets.from_env().secret_values())
    warn_stale_settings(args.config)
    if cfg.mode == "live" and not live_trading_confirmed():
        console.print(
            f"[red]Refusing to trade live.[/] config says mode: live, but {LIVE_CONFIRM_ENV}=yes is not set.\n"
            "Paper trade first. When you are ready, set it in .env and restart."
        )
        return EXIT_REFUSED
    lock = InstanceLock(Path(cfg.storage.db_path).with_suffix(".lock"))
    try:
        lock.acquire()
    except AlreadyRunning as exc:
        console.print(f"[red]{exc}[/]. Stop the other one first (two bots would trade the same wallet).")
        return EXIT_ALREADY_RUNNING
    if cfg.resilience.keep_awake:
        from .utils.keep_awake import keep_awake

        if note := keep_awake():
            logging.getLogger("memebot").info(note)
    try:
        return asyncio.run(_run(cfg, Secrets.from_env(), args.config))
    except KeyboardInterrupt:   # Ctrl-C on Windows: the bot already saved and stopped; no traceback on top of that
        return 0
    finally:
        lock.release()


def cmd_telegram_setup(args: argparse.Namespace) -> int:
    """Ideas #224: check the BotFather token, find your chat id, write .env and config.yaml, send a test."""
    import getpass

    import httpx

    from .notify.telegram_setup import call, pairing_code, set_env_keys, valid_token, wait_for_chat
    from .profiles import apply_overrides

    if not Path(args.config).exists():
        console.print(f"[red]No {args.config} here.[/] Run this inside the ClaudeBot folder (memebot init makes one).")
        return 1
    console.print("1. In Telegram, open @BotFather, send /newbot and follow it (any name; the username must end in "
                  "'bot'). It answers with a token like 123456789:AA... (keep it secret).")
    token = (args.token or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
    if token:
        console.print("   Using the token already in .env." if not args.token else "   Using the token you gave.")
    else:
        token = getpass.getpass("   Paste the token here (it won't show) and press Enter: ").strip()
    if not valid_token(token):
        console.print("[red]That doesn't look like a BotFather token[/] (digits, a colon, then ~35 letters).")
        return 1

    async def run() -> int:
        async with httpx.AsyncClient(timeout=15) as client:
            try:
                me = await call(client, token, "getMe")
            except RuntimeError as exc:
                console.print(f"[red]Telegram refused the token:[/] {exc}")
                return 1
            name = me.get("username", "your bot")
            if args.chat_id:
                chat, who = str(args.chat_id), "the chat you gave"
            else:
                # a one-time code: the newest message alone could be a stranger's (the Oct 26 security review)
                code = pairing_code()
                console.print(f"2. Now open https://t.me/{name}?start={code} on your phone and press Start (or "
                              f"send the bot: /start {code}). Waiting up to 3 minutes...")
                console.print("   (If memebot is running with Telegram already on, stop it first: it would read "
                              "the message before this does.)", style="dim")
                try:
                    found = await wait_for_chat(client, token, timeout_s=args.wait, code=code)
                except RuntimeError as exc:
                    console.print(f"[red]Couldn't read the bot's messages:[/] {exc}")
                    return 1
                if found is None:
                    console.print("[red]No pairing message arrived.[/] Run this again and press Start on the link "
                                  "it shows (each run has a new code).")
                    return 1
                chat, who = found
            set_env_keys(args.env, {"TELEGRAM_BOT_TOKEN": token, "TELEGRAM_CHAT_ID": chat})
            overrides = {("notify", "telegram_enabled"): True}
            if args.allow_update:
                overrides[("notify", "telegram_allow_update")] = True
            cfg_path = Path(args.config)
            cfg_path.write_text(apply_overrides(cfg_path.read_text(encoding="utf-8-sig"), overrides), encoding="utf-8")
            try:
                await call(client, token, "sendMessage", chat_id=chat,
                           text="memebot is connected to this chat. Only this chat can control it. "
                                "Send /help for the commands once the bot has restarted.")
            except RuntimeError as exc:
                console.print(f"[yellow]Saved, but the test message failed:[/] {exc}")
                return 1
            console.print(f"[green]Connected to {who}.[/] Saved TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in {args.env} "
                          f"and turned Telegram on in {args.config}"
                          + (" (with /update allowed)" if args.allow_update else "") + ".")
            console.print("3. Restart the bot so it picks this up:  memebot restart   (or Ctrl+C and start it again). "
                          "Then send /status to the bot.")
            return 0

    return asyncio.run(run())


def cmd_totp_setup(args: argparse.Namespace) -> int:
    """A second factor Telegram doesn't hold (the Oct 26 security review, finding 5): someone inside your Telegram
    account sees every confirmation word the bot asks for, never your authenticator app. Saves a new secret in .env
    once the app shows a code that matches."""
    import socket
    import time as _time

    from .notify import totp
    from .notify.telegram_setup import set_env_keys

    if args.disable:
        set_env_keys(args.env, {totp.ENV: ""})   # an empty value counts as not set
        console.print(f"Removed {totp.ENV} from {args.env}. After a restart (memebot restart) Telegram commands no "
                      "longer ask for a code; delete memebot's entry in your authenticator app.")
        return 0
    if os.getenv(totp.ENV) and _ask("A code is already set up: a new one replaces it, and the app's current entry "
                                    "stops working. Type yes to go on: ") != "yes":
        console.print("Nothing changed.")
        return 1
    secret = totp.new_secret()
    link = totp.uri(secret, socket.gethostname() or "memebot")
    console.print("1. In your authenticator app (Google Authenticator, Microsoft Authenticator, 1Password, ...) add an "
                  "account: scan this QR code, or type in the key below.")
    if not totp.print_qr(link):
        console.print("   (No QR code here: `pip install qrcode` shows one. Or type the key below into the app.)")
    console.print(f"   {link}", markup=False, highlight=False, soft_wrap=True)
    console.print("   Key: " + " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), markup=False,
                  highlight=False)
    for _ in range(3):   # saved only once the app agrees, so a mistyped key can't lock you out
        if totp.step_of(secret, _ask("2. Type the 6-digit code the app shows now: "), _time.time()) is not None:
            break
        console.print("[yellow]That's not the code for this key.[/] Check the key, and the phone's and PC's clocks.")
    else:
        console.print("[red]Nothing saved.[/] Run memebot totp-setup again.")
        return 1
    set_env_keys(args.env, {totp.ENV: secret})
    console.print(f"[green]Saved[/] {totp.ENV} in {args.env}. Restart the bot (memebot restart): from then on "
                  "/update, /sellall, /switch and /restart on Telegram end with the app's code, e.g. "
                  "/sellall yes 123456. Five wrong codes in 10 minutes lock them for 10 minutes. Keep the key off "
                  "this PC's other files and out of chats; `memebot totp-setup --disable` removes it.")
    return 0


class _Captured:
    """Run a command with its screen output going into a string instead (for `memebot share`)."""

    def __enter__(self):
        import io

        global console
        self._saved, self.buf = console, io.StringIO()
        console = Console(file=self.buf, width=130, force_terminal=False, color_system=None, highlight=False)
        return self

    def __exit__(self, *exc):
        global console
        console = self._saved
        return False

    def text(self) -> str:
        return self.buf.getvalue()


def cmd_share(args: argparse.Namespace) -> int:
    """Ideas #225: report, doctor and the BOOST lines in one text file to send Claude, without personal details."""
    import datetime as _dt

    from .utils.scrub import scrub
    from .utils.version import code_version

    now = _dt.datetime.now(_dt.timezone.utc)
    out = Path(args.out or f"memebot_share_{now:%Y-%m-%d}.txt")
    parts = [f"memebot share, {now:%Y-%m-%d %H:%M} UTC, code {code_version()}"]
    for title, fn, ns in (
            ("memebot report" + (f" --since {args.since}" if args.since else ""), cmd_report,
             argparse.Namespace(config=args.config, db=args.db, since=args.since)),
            ("memebot doctor" + (" --net" if args.net else ""), cmd_doctor,
             argparse.Namespace(config=args.config, db=args.db, net=args.net)),
            # what the recorded features (holders #172, climb types #198, ...) say, and the go-live numbers:
            # journal only, so the week's file answers the questions waiting on our own data
            ("memebot feature-report", cmd_feature_report, argparse.Namespace(config=args.config, db=args.db, min=60)),
            ("memebot graduation-model", cmd_graduation_model,
             argparse.Namespace(config=args.config, db=args.db, min=100)),
            ("memebot size-check", cmd_size_check,
             argparse.Namespace(config=args.config, db=args.db, days=30.0, per_month=None)),
            ("memebot live-check", cmd_live_check,
             argparse.Namespace(config=args.config, db=args.db, days=14.0, swap=False))):
        with _Captured() as cap:
            try:
                fn(ns)
            except Exception as exc:   # one broken section must not lose the rest
                console.print(f"(this section failed: {type(exc).__name__}: {exc})")
        parts += ["", "=" * 20 + f" {title} " + "=" * 20, cap.text().rstrip()]
    text = scrub("\n".join(parts) + "\n", Secrets.from_env().secret_values())
    out.write_text(text, encoding="utf-8")
    console.print(f"Wrote {out} ({len(text.splitlines())} lines). Emails, keys and addresses are taken out; open it "
                  f"to check, then send it or paste it to Claude.")
    return 0


def boost_rule_returns(book, now: float, days: float) -> tuple[list[float], float]:
    """(net % of every closed shadow trade the rule would buy in the last `days`, the days they span)."""
    rows = [t for t in book.trades if t.closed and t.exit_ts is not None and now - t.exit_ts <= days * 86400
            and not book.rule_skips(t)]
    if not rows:
        return [], 0.0
    span = max(1.0, (max(t.exit_ts for t in rows) - min(t.exit_ts for t in rows)) / 86400)
    return [book.result(t) for t in rows], span   # under the bot's exits (finding 1, Oct 15)


def size_check_lines(cfg, book, now: float, days: float = 30.0, per_month: int | None = None) -> list[str]:
    """Ideas #228: position sizes against the kill switch, resampled from our own shadow trades."""
    from .risk.sizing_sim import largest_safe, size_table

    rets, span = boost_rule_returns(book, now, days)
    if len(rets) < 30:
        return [f"size-check: {len(rets)} closed shadow trades in the last {days:.0f} days; needs 30+."]
    trades = per_month or max(10, round(len(rets) / span * 30))
    dd = cfg.risk.max_drawdown_pct
    stop = getattr(cfg.strategies.boost, "sizing_stop_pct", None) or 30.0
    rows = size_table(rets, trades, dd)
    out = [f"Trade size vs the {dd:.0f}% kill switch (risk.max_drawdown_pct), from {len(rets)} of our own shadow "
           f"trades ({span:.0f} days), resampled into months of {trades} trades:",
           f"  {'a trade is':>12}  {'risk_per_trade_pct':>18}  {'kill switch trips':>17}  {'typical month':>13}  "
           f"{'bad month (1 in 10)':>19}  {'losing months':>13}"]
    for r in rows:
        out.append(f"  {r.position_pct:>10.0f}%  {r.position_pct * stop / 100:>18.2f}  {r.trip_share:>17.0%}  "
                   f"{r.median_pct:>+12.0f}%  {r.bad_pct:>+18.0f}%  {r.losing_share:>13.0%}")
    best = largest_safe(rows)
    now_pct = cfg.risk.risk_per_trade_pct / stop * 100
    out.append(f"  Today: risk_per_trade_pct {cfg.risk.risk_per_trade_pct:g} = trades of about {now_pct:.1f}% of the "
               f"balance. " + (f"Largest size with the kill switch tripping in at most 1 month in 10: "
                               f"{best.position_pct:.0f}% (risk_per_trade_pct {best.position_pct * stop / 100:.2f})."
                               if best else "Every size trips the kill switch too often: lower the size or raise "
                                            "max_drawdown_pct."))
    out.append("  The shadow book's costs are conservative and its trades are paper: real fills and sandwich bots "
               "make real months somewhat worse.")
    return out


def live_check(cfg, store, book, now: float, days: float = 14.0,
               swap_ok: bool | None = None) -> tuple[bool, list[str]]:
    """Ideas #227: research/LIVE_READINESS.md's boxes that the journal can answer, each PASS / FAIL / NOTE, and
    GO only when every required one passes. Reads settings and results only; never touches keys or money."""
    import statistics as _st

    from .portfolio.store import unwatched
    from .risk.sizing_sim import largest_safe, size_table
    from .strategy.boost import BREAK_EVEN_GRAD

    rows: list[tuple[str, bool | None, str]] = []   # (status, required, text)

    def check(ok: bool | None, text: str, required: bool = True) -> None:
        rows.append(("PASS" if ok else "NOTE" if ok is None or not required else "FAIL", required, text))

    ready, why = book.readiness(now)
    check(ready, f"shadow book: {why}")
    rets, span = boost_rule_returns(book, now, days)
    grads = [t.graduated_at is not None for t in book.trades if t.closed and t.exit_ts is not None
             and now - t.exit_ts <= days * 86400 and not book.rule_skips(t)]
    if grads:
        g, n, z = sum(grads) / len(grads), len(grads), 1.64
        # Wilson's lower bound: the plain interval collapses to 100% when every trade graduated (2 of 2 read "low end
        # 100%"; smoke test, Oct 8)
        low = (g + z * z / (2 * n) - z * ((g * (1 - g) + z * z / (4 * n)) / n) ** 0.5) / (1 + z * z / n)
        check(low >= BREAK_EVEN_GRAD, f"graduated after the buy: {g:.0%} of {len(grads)} (low end {low:.0%}), "
                                       f"{BREAK_EVEN_GRAD:.0%} needed to break even")
    else:
        check(False, "graduated after the buy: no closed shadow trades yet")
    on, gwhy = book.gate(now)
    check(on, f"the BOOST switch is {'ON' if on else 'OFF'}: {gwhy}")
    paper = [r for r in store.closed_positions() if r["strategy"] == "boost" and not unwatched(r)
             and (r["closed_at"] or 0) >= now - days * 86400 and r["entry_sol"]]
    pr = sorted((r["pnl_sol"] or 0.0) / r["entry_sol"] * 100 for r in paper)
    if len(pr) >= 50:
        avg, rest = _st.mean(pr), _st.mean(pr[:-1])
        check(avg > 2 and rest > 0, f"paper: {len(pr)} trades averaging {avg:+.1f}%, {rest:+.1f}% without the best one "
                                    f"(needs above +2% and above 0)")
    else:
        check(False, f"paper: {len(pr)} watched BOOST trades in the last {days:.0f} days (needs 50+)")
    shadow = {t.mint: book.result(t) for t in book.trades if t.closed}   # under the bot's exits (Oct 19)
    pairs = [((r["pnl_sol"] or 0.0) / r["entry_sol"] * 100, shadow[r["mint"]]) for r in paper if r["mint"] in shadow]
    if len(pairs) >= 10:
        gap = _st.mean(p - s for p, s in pairs)
        check(gap > -3, f"paper vs shadow: paper trails its shadow twins by {-gap:.1f} points (needs under 3)")
    else:
        check(False, f"paper vs shadow: {len(pairs)} paper trades with a shadow twin (needs 10+)")
    stop = getattr(cfg.strategies.boost, "sizing_stop_pct", None) or 30.0
    size_now = cfg.risk.risk_per_trade_pct / stop * 100
    if len(rets) >= 30:
        best = largest_safe(size_table(rets, max(10, round(len(rets) / span * 30)), cfg.risk.max_drawdown_pct,
                                       sims=800))
        dd = cfg.risk.max_drawdown_pct
        check(best is not None and size_now <= best.position_pct,
              f"size: {size_now:.1f}% of the balance a trade; " + (
                  f"the {dd:.0f}% kill switch trips in at most 1 month in 10 up to {best.position_pct:.0f}%" if best
                  else f"even 1% a trade trips the {dd:.0f}% kill switch in more than 1 month in 10")
              + " (memebot size-check)")
    else:
        check(False, "size: too few shadow trades to size against the kill switch (memebot size-check)")
    check(cfg.execution.simulate_before_send, "every transaction is simulated before it is sent "
                                              "(execution.simulate_before_send)")
    if swap_ok is not None:   # Ideas #236: the fee-free route, dry-run on live coins today
        check(swap_ok, "swap-check today: " + ("a buy and a sell built and simulated on live coins" if swap_ok
                                               else "the dry run failed (run memebot swap-check to see why)"))
    check(cfg.execution.router == "build" or None, f"route: execution.router is {cfg.execution.router!r}"
          + ("" if cfg.execution.router == "build" else " (build is ~1 point a trade cheaper; run memebot swap-check "
                                                         "first, research/COSTS.md)"), required=False)
    fee = cfg.strategies.boost.priority_fee_sol or cfg.execution.priority_fee_sol
    check(fee <= 0.0002 or None, f"BOOST priority fee {fee:g} SOL (0.0001 is plenty, research/COSTS.md)",
          required=False)
    go = all(status == "PASS" for status, required, _ in rows if required)
    lines = [f"Real money: {'GO' if go else 'NOT YET'} (research/LIVE_READINESS.md has the rest: a fresh wallet with "
             f"only the stake, the first week at the smallest size)"]
    lines += [f"  {status:4}  {text}" for status, _, text in rows]
    return go, lines


def cmd_live_check(args: argparse.Namespace) -> int:
    import time as _time

    from .portfolio.store import Store

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    store = Store(path)
    swap_ok = None
    if args.swap:
        console.print("Dry-running the swap route on live coins (nothing is signed or sent)...")
        with _Captured():
            try:
                swap_ok = asyncio.run(_swap_check(cfg, Secrets.from_env(), [], 0.01)) == 0
            except Exception:
                swap_ok = False
    go, lines = live_check(cfg, store, boost_book(cfg, store), _time.time(), args.days, swap_ok)
    for line in lines:
        console.print(line, markup=False, highlight=False)
    return 0 if go else 2


def cmd_size_check(args: argparse.Namespace) -> int:
    import time as _time

    from .portfolio.store import Store

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    for line in size_check_lines(cfg, boost_book(cfg, Store(path)), _time.time(), args.days, args.per_month):
        console.print(line, markup=False, highlight=False)
    return 0


async def sandwich_check_lines(store, now: float, days: float = 14.0, api=None) -> list[str]:
    """Were our real (not paper) buys and sales sandwiched? (Ideas #235) Each fill's signature is looked up in
    pump.fun's trades of that coin around the fill; a bot that traded just before and just after us in the same
    slot took the difference."""
    from .data.pumpfun import PumpSwapApi
    from .execution.sandwich import sandwich_of

    rows = store.conn.execute(
        "SELECT ts, mint, symbol, side, sol_amount, signature FROM trades WHERE simulated = 0 AND success = 1 "
        "AND signature IS NOT NULL AND signature != '' AND ts >= ? ORDER BY ts", (now - days * 86400,)).fetchall()
    head = (f"sandwich-check, real fills of the last {days:.0f} days (how often each trade size gets sandwiched on "
            f"BOOST coins: research/sandwich_study.py, Ideas #235)")
    if not rows:
        return [head, "  no real fills yet: paper can't be sandwiched. Run this after the first live week."]
    own = api is None
    api = api or PumpSwapApi(rate_per_s=1.0)
    lines, hit, cost, total, unknown = [head], 0, 0.0, 0.0, 0
    try:
        for r in rows:
            try:
                trades, _ = await api.trades_detail(r["mint"], r["ts"] - 30, r["ts"] + 30, 4)
            except Exception as exc:
                unknown += 1
                lines.append(f"  {r['symbol'] or r['mint'][:6]} {r['side']}: couldn't read its trades ({exc})")
                continue
            if not any(t.tx == r["signature"] for t in trades):
                unknown += 1
                continue
            total += r["sol_amount"] or 0.0
            found = sandwich_of(trades, r["signature"])
            if found:
                s, v = found
                hit += 1
                cost += s.loss_pct(v) / 100.0 * v.sol
                lines.append(f"  {r['symbol'] or r['mint'][:6]} {r['side']} {v.sol:.3f} SOL: SANDWICHED by "
                             f"{s.bot[:4]}..{s.bot[-4:]}, it took ~{s.loss_pct(v):.1f}% of the trade")
    finally:
        if own:
            await api.close()
    seen = len(rows) - unknown
    if seen:
        lines.append(f"  {seen} fills found in pump.fun's trades, {hit} sandwiched, cost ~{cost:.4f} SOL "
                     f"({100 * cost / total if total else 0:.2f}% of what they traded)")
    if unknown:
        lines.append(f"  {unknown} fills not found in pump.fun's trades (too old, or a route it doesn't list)")
    return lines


def cmd_sandwich_check(args: argparse.Namespace) -> int:
    import time as _time

    from .portfolio.store import Store

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    for line in asyncio.run(sandwich_check_lines(Store(path), _time.time(), args.days)):
        console.print(line, markup=False, highlight=False)
    return 0


def cmd_tax_export(args: argparse.Namespace) -> int:
    """Ideas #260: the year's real trades as a Canadian tax ledger in CAD, for an accountant (general information, not
    tax advice; research/TAX_CANADA_OCT26.md)."""
    import datetime as _dt

    from .portfolio import tax
    from .portfolio.store import Store

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    try:
        tz = tax.tz_of(getattr(args, "tz", None))
    except Exception as exc:   # an unknown zone, or Windows without the tzdata package
        console.print(f"[red]time zone {args.tz!r} not found ({exc}); on Windows `pip install tzdata`, or use "
                      f"--tz local[/]")
        return 2
    year = args.year or (_dt.datetime.now(tz) if tz else _dt.datetime.now()).year
    method = getattr(args, "method", None) or "business"
    store = Store(path)
    rates = tax.default_rates(store, getattr(args, "rates", None) or "coinbase", tax.local_day(tz),
                              online=not args.offline)
    sol_cost = getattr(args, "sol_cost", None)
    inventory = getattr(args, "inventory", None) or "lcm"
    ex = tax.build(store, year, method, args.include_paper, inventory=inventory, rates=rates, tz=tz,
                   sol_cost=sol_cost)
    tax.save_rates(store, rates)   # a later run, or one offline, gets the same numbers
    lines = tax.summary_lines(ex, args.include_paper, sol_cost, inventory)
    files = tax.write(ex, *tax.paths_for(args.out, year, method, args.include_paper), lines)
    for line in lines:
        console.print(line, markup=False, highlight=False)
    console.print(f"\nWrote {', '.join(str(f) for f in files)}")
    if not ex.txs and not args.include_paper:
        console.print("No real trades that year (paper trades are left out; --include-paper adds them, marked).")
    return 0


def cmd_test_email(args: argparse.Namespace) -> int:
    from .notify.email import EmailError, send_email

    cfg = load_config(args.config)
    secrets = Secrets.from_env()
    if not (secrets.email_address and secrets.email_app_password):
        console.print("[red]Set EMAIL_ADDRESS and EMAIL_APP_PASSWORD in .env first[/] "
                      "(Gmail app password: https://myaccount.google.com/apppasswords).")
        return 1
    to = secrets.email_to or secrets.email_address
    n = cfg.notify
    body = ("This is a test email from memebot.\n\n"
            "If you can read this, email reports work. You will get:\n"
            f"  - alerts right away: {', '.join(n.email_instant)}\n"
            f"  - a digest of buys and sells every {n.email_digest_minutes:.0f} minutes\n"
            "  - a daily summary just after midnight UTC (8 pm Eastern / 5 pm Pacific in summer)\n")
    try:
        send_email(n.email_smtp_host, n.email_smtp_port, secrets.email_address, secrets.email_app_password,
                   to, "[memebot] Test email", body)
    except EmailError as exc:
        console.print(f"[red]Email failed:[/] {exc}")
        return 1
    console.print(f"[green]Sent![/] Check the inbox of {to} (and the spam folder, the first time).")
    return 0


def cmd_supervise(args: argparse.Namespace) -> int:
    from .supervisor import Supervisor

    try:
        cfg = load_config(args.config)
    except Exception as exc:
        console.print(f"[red]Could not load {args.config}:[/] {exc}")
        return 2
    run_args = ["--config", args.config, "run", "--log-level", args.log_level]
    if args.paper:
        run_args.append("--paper")
    console.print("Supervisor on: the bot is restarted automatically if it crashes or freezes. "
                  "Press Ctrl+C to stop everything.")
    if cfg.resilience.keep_awake:
        from .utils.keep_awake import keep_awake

        if note := keep_awake():
            console.print(note + ".")
    return Supervisor(run_args, log_dir=cfg.storage.log_dir).run()


def cmd_restart(args: argparse.Namespace) -> int:
    """Ask the running bot to stop cleanly and start again (after an update, say). Only a bot started
    with `memebot supervise` comes back by itself."""
    import time as _time

    from .supervisor import RESTART_REQUEST

    cfg = load_config(args.config)
    logs = Path(cfg.storage.log_dir)
    beat = logs / "heartbeat"
    try:
        age = _time.time() - beat.stat().st_mtime
    except OSError:
        age = None
    if age is None or age > 180:
        console.print("[yellow]No supervised bot seems to be running[/] (its heartbeat file is missing or old). "
                      "If it runs with `memebot run`, stop it and start it again yourself.")
        return 1
    logs.mkdir(parents=True, exist_ok=True)
    (logs / RESTART_REQUEST).write_text(args.reason or "asked for with `memebot restart`")
    console.print("Restart requested: the bot stops cleanly within a minute and the supervisor starts it again.")
    return 0


def _ask(prompt: str) -> str:
    try:
        return input(prompt).strip().lower()
    except EOFError:   # no one at the keyboard: the answer is no
        return ""


def cmd_update(args: argparse.Namespace) -> int:
    """`memebot update` (update-memebot.bat runs it): Telegram's /update at the PC. It lists what the new version
    would install, installs exactly that commit once you type yes, and runs pip only after a second answer when
    the libraries changed. The Oct 26 security review: the .bat pulled whatever the branch held at that moment and
    pip-installed new libraries unseen, and that code can read the wallet key."""
    from .utils import version

    try:
        plan = version.update_plan()
    except Exception as exc:
        console.print(f"[red]Couldn't check for updates:[/] {exc}")
        return 1
    if plan is None:
        console.print("The bot is up to date.")
        return 0
    console.print(plan.text(), markup=False, highlight=False)   # commit subjects are the pusher's words
    if plan.overwrites:   # git would replace them silently (ignored files)
        console.print(f"[red]Not installing:[/] it would overwrite this PC's own {', '.join(plan.overwrites)} "
                      "(your settings, keys or journal). Nothing changed; tell Claude.")
        return 1
    if load_config(args.config).mode == "live" or version.wallet_key_on_this_pc():
        console.print("[yellow]A wallet key is set up on this PC: the new code can read it.[/] Install only a version "
                      "you expect (the hash Claude gave you).")
    if _ask(f"Type yes to install {plan.target[:16]} and restart the bot: ") != "yes":
        console.print("Nothing changed.")
        return 1
    libs = {f.lower() for f in plan.risky} & {"pyproject.toml", version.LOCK}
    deps = bool(libs)
    if deps:   # both answers before anything changes: no new code on disk without its libraries
        if "pyproject.toml" in libs:
            console.print(version.file_diff("HEAD", plan.target, "pyproject.toml"), markup=False, highlight=False)
        if version.LOCK in libs:   # the exact versions pip installs, each file checked by hash (Oct 26 review)
            changes = version.lock_changes(version.file_at("HEAD", version.LOCK),
                                           version.file_at(plan.target, version.LOCK))
            console.print(f"{version.LOCK}:\n" + ("\n".join(changes) or "  (no library changed)"), markup=False,
                          highlight=False)
        if _ask("The libraries changed (above): pip downloads them and the bot runs their code on this PC. "
                "Type install to go ahead: ") != "install":
            console.print("Nothing changed.")
            return 1
    res = version.install_exact(plan.target)
    if not res.ok:
        console.print(f"[red]Not updated:[/] {res.message}.")
        return 1
    console.print(f"Installed: {res.message}.")
    if deps and (err := version.install_deps()):
        console.print(f"[red]pip failed:[/] {err}. Not restarting: the running bot keeps the old version until pip "
                      "works (the new code is on disk).")
        return 1
    return cmd_restart(argparse.Namespace(config=args.config, reason=f"updated with memebot update ({res.message})"))


def cmd_simulate(args: argparse.Namespace) -> int:
    from .backtest.runner import run_simulation

    logging.basicConfig(level="WARNING")
    cfg = load_config(args.config)
    seeds = list(range(args.seed, args.seed + args.runs))
    ml = None
    if args.models:
        from .ml.model import MLScorer

        ml = MLScorer(args.models)
        console.print(f"using ML models: {', '.join(sorted(ml.models)) or 'none passed their gate'}")
    total_ret = []
    for seed in seeds:
        res = asyncio.run(run_simulation(cfg, hours=args.hours, seed=seed, db_path=args.db or ":memory:", ml=ml))
        ret = (res.end_equity / res.start_equity - 1) * 100
        total_ret.append(ret)
        console.rule(f"seed {seed}: {res.start_equity:.2f} -> {res.end_equity:.2f} SOL ({ret:+.1f}%)")
        for line in res.report.lines():
            console.print(line)
        st = res.stats
        console.print(f"candidates {st.candidates}  evaluations {st.evaluations}  safety rejects "
                      f"{st.safety_rejects}  signals {st.signals}  entries {st.entries}  "
                      f"failed orders {st.failed_orders}")
        if st.skipped:
            console.print("skipped: " + ", ".join(f"{k}={v}" for k, v in sorted(st.skipped.items(),
                                                                                key=lambda kv: -kv[1])))
    if len(seeds) > 1:
        avg = sum(total_ret) / len(total_ret)
        console.rule(f"average return over {len(seeds)} runs: {avg:+.1f}% "
                     f"(min {min(total_ret):+.1f}%, max {max(total_ret):+.1f}%)")
    console.print("[dim]Synthetic market: useful for testing mechanics and comparing configs, "
                  "NOT a prediction of real returns.[/]")
    return 0


async def _fetch_history(cfg: Config, source: str, pages: int, out: Path, refresh: bool, min_age_h: float) -> int:
    import time

    from .backtest.candles import PoolHistory
    from .data.geckoterminal import GeckoTerminal

    out.mkdir(parents=True, exist_ok=True)
    gt = GeckoTerminal(cfg.api.geckoterminal_base_url, rate_per_s=0.3, timeout_s=cfg.api.timeout_s)
    saved = 0
    try:
        targets: list[tuple[str, str, str | None, float | None, float | None, str | None]] = []
        if refresh:
            for f in sorted(out.glob("*.json")):
                ph = PoolHistory.load(f)
                targets.append((ph.pool, ph.name, ph.base_mint, ph.created_at, ph.liquidity_usd, ph.dex))
        else:
            fetch = gt.new_pools if source == "new_pools" else gt.trending_pools
            for page in range(1, pages + 1):
                try:
                    pools = await fetch(page)
                except Exception as exc:  # a rate limit or a bad page must not lose the rest
                    console.print(f"[yellow]page {page} skipped: {exc}[/]")
                    continue
                for pool in pools:
                    if not (out / f"{pool.address}.json").exists() or refresh:
                        targets.append((pool.address, pool.name, pool.base_mint, pool.created_at, pool.reserve_usd,
                                        pool.dex))
        now = time.time()
        for addr, name, mint, created, liq, dex in targets:
            if created and now - created < min_age_h * 3600:
                continue
            before = int(min(now, (created or now) + 1000 * 60)) if created else int(now)
            try:
                candles = await gt.ohlcv(addr, "minute", 1, before=before, limit=1000)
            except Exception as exc:
                console.print(f"[yellow]skip {name}: {exc}[/]")
                continue
            if len(candles) < 30:
                continue
            PoolHistory(addr, name, mint, created, liq, candles, dex).save(out / f"{addr}.json")
            saved += 1
            console.print(f"saved {name[:30]:30s} {len(candles):5d} candles")
    finally:
        await gt.close()
    console.print(f"[green]{saved} pools saved to {out}[/]" + (
        "" if refresh else "  (run again later with --refresh to extend young pools' history)"))
    return 0


def cmd_fetch_history(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    return asyncio.run(_fetch_history(cfg, args.source, args.pages, Path(args.out), args.refresh, args.min_age_hours))


def cmd_backtest(args: argparse.Namespace) -> int:
    from .backtest.candles import (
        BaseBreakoutRule,
        CandleRule,
        FlushReversalRule,
        MacdRule,
        MigrationRule,
        SurvivorRule,
        backtest_pools,
        compare_rules,
        load_dir,
    )

    cfg = load_config(args.config)
    if args.front_run_walls:
        cfg.exits.front_run_walls = True
    pools = load_dir(args.dir)
    if not pools:
        console.print(f"[yellow]no pool histories in {args.dir}; run memebot fetch-history first[/]")
        return 1
    if args.compare:
        rows = compare_rules(pools, cfg, size_sol=args.size, sol_price=args.sol_price, strategy=args.strategy)
        t = Table(title=f"Entry rules vs random entries on {len(pools)} real pools ({args.strategy} exits"
                        f"{', take-profits below crowd walls' if args.front_run_walls else ''})")
        for col in ("rule", "trades", "win rate", "avg return", "random avg", "edge / trade", "profit factor"):
            t.add_column(col, justify="right" if col != "rule" else "left")
        for r in rows:
            edge = f"[green]{r.edge_pct:+.1f}%[/]" if r.edge_pct > 0 else f"[red]{r.edge_pct:+.1f}%[/]"
            t.add_row(r.name, str(r.trades), f"{r.win_rate:.0f}%", f"{r.avg_ret_pct:+.1f}%",
                      f"{r.random_avg_ret_pct:+.1f}%", edge if r.trades else "-", f"{r.profit_factor:.2f}")
        console.print(t)
        console.print("[dim]A rule is only worth using if it beats random entries on a lot of trades (100+). "
                      "The migration rule only runs on pools whose candles start when the pool opened "
                      "(fetch-history --source new_pools, soon after they open).[/]")
        return 0
    if args.rule == "base":
        rule = BaseBreakoutRule()
    elif args.rule == "migration":
        rule = MigrationRule(min_minutes=args.min_minutes)
    elif args.rule == "flush":
        rule = FlushReversalRule()
    elif args.rule == "survivor":
        rule = SurvivorRule()
    elif args.rule == "macd":
        rule = MacdRule()
    else:
        rule = CandleRule(min_change_short_pct=args.min_change_5m, min_volume_accel=args.min_volume_accel,
                          confirmations=args.confirmations)
    res = backtest_pools(pools, cfg, rule, size_sol=args.size, sol_price=args.sol_price, strategy=args.strategy)
    console.rule(f"Entry rule on {len(pools)} real pools ({args.strategy} exits)")
    for line in res.rule.lines():
        console.print(line)
    console.rule("Random-entry baseline (same exits and costs)")
    for line in res.baseline.lines():
        console.print(line)
    edge = res.rule.total_pnl_sol / max(1, res.rule.trades) - res.baseline.total_pnl_sol / max(1, res.baseline.trades)
    verdict = "[green]beats[/]" if edge > 0 else "[red]does NOT beat[/]"
    console.print(f"Entry rule {verdict} random entries by {edge:+.4f} SOL per trade.")
    console.print("[dim]Safety filters can't be replayed on candles; see the limitations in backtest/candles.py.[/]")
    return 0


def cmd_migration_curve(args: argparse.Namespace) -> int:
    from .analysis.migration_curve import cheapest_minute, curve_summary
    from .portfolio.store import Store

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path}; run the bot for a while first[/]")
        return 1
    store = Store(path)
    points = curve_summary(store)
    store.close()
    if not points:
        console.print("No graduations recorded yet. The bot records every graduation it sees while running.")
        return 0
    t = Table(title="Price after graduation, vs the first price seen (pump.fun BOOST buys during minutes 0-5)")
    for col in ("minute", "tokens", "median", "25th pct", "75th pct", "above start"):
        t.add_column(col, justify="right")
    for p in points:
        t.add_row(str(p.minute), str(p.tokens), f"{p.median_pct:+.1f}%", f"{p.p25_pct:+.1f}%",
                  f"{p.p75_pct:+.1f}%", f"{p.share_up:.0%}")
    console.print(t)
    best = cheapest_minute(points)
    wait = cfg.strategies.migration.min_minutes_after_migration
    if best is None:
        console.print("[dim]Not enough graduations yet (20+ per minute) to say when buying is cheapest.[/]")
    else:
        console.print(f"Cheapest typical minute to buy (minutes 3-15): [bold]{best.minute}[/] "
                      f"(median {best.median_pct:+.1f}%, {best.tokens} tokens). The migration strategy waits "
                      f"{wait:.0f} min (strategies.migration.min_minutes_after_migration).")
    return 0


def cmd_train(args: argparse.Namespace) -> int:
    from .ml.model import lift_note, load_observation_dataset, save_model, sklearn_available, train_classifier
    from .portfolio.store import Store

    if not sklearn_available():
        console.print('[red]scikit-learn is not installed.[/] Run: pip install -e ".[ml]"')
        return 1
    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path}; paper trade first to collect labeled data[/]")
        return 1
    store = Store(path)
    labels = ["rug", "pump"] if args.label == "all" else [args.label]
    for label in labels:
        X, y, ts, names = load_observation_dataset(store, label)
        model, res = train_classifier(X, y, ts, names, label, min_samples=args.min_samples or cfg.ml.min_samples,
                                      min_auc=cfg.ml.min_auc)
        console.rule(f"{label} model")
        for line in res.lines():
            console.print(line)
        console.print(lift_note(res))
        if model is not None:
            p = save_model(model, res, cfg.ml.model_dir)
            console.print(f"saved {p}" + ("" if res.passed_gate else " (inactive: failed the quality gate)"))
    console.print("[dim]Restart the bot to load new models.[/]")
    return 0


def cmd_import_redpump(args: argparse.Namespace) -> int:
    from .ml.graduation import build_dataset, detect_fields, iter_jsonl, load_redpump
    from .ml.model import lift_note, save_model, sklearn_available, train_classifier

    if not sklearn_available():
        console.print('[red]scikit-learn is not installed.[/] Run: pip install -e ".[ml]"')
        return 1
    cfg = load_config(args.config)
    field_map = dict(kv.split("=", 1) for kv in (args.map or []))
    recs, outcomes = load_redpump(args.launches, args.outcomes, field_map, limit=args.limit)
    have_mint = sum(1 for r in recs if r.get("mint"))
    have_ts = sum(1 for r in recs if r.get("ts"))
    labeled = sum(1 for r in recs if (outcomes or {}).get(r.get("mint")) is not None or r.get("graduated") is not None)
    console.print(f"read {len(recs)} launches: {have_mint} with mint, {have_ts} with time, {labeled} with an outcome")
    if not labeled or not have_ts:
        fields = detect_fields(iter_jsonl(args.launches))
        console.print("[red]Could not find the fields I need.[/] Fields in the file: " + ", ".join(fields))
        console.print("Map them with e.g. --map ts=launch_time --map graduated=terminal_label --map creator=deployer")
        return 1
    X, y, ts, names = build_dataset(recs, outcomes)
    model, res = train_classifier(X, y, ts, names, "graduation", min_samples=1000, min_test_positives=20,
                                  min_auc=cfg.ml.min_auc)
    for line in res.lines():
        console.print(line)
    console.print(lift_note(res))
    if model is not None:
        console.print(f"saved {save_model(model, res, cfg.ml.model_dir)}")
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    from .portfolio.store import Store
    from .review import run_review

    cfg = load_config(args.config)
    cfg.review.lookback_hours = args.hours
    if not Path(cfg.storage.db_path).exists():
        console.print("[yellow]no journal yet[/]")
        return 1
    store = Store(cfg.storage.db_path)
    res = asyncio.run(run_review(store, cfg, dry_run=args.dry_run))
    if not res.ok:
        console.print(f"[red]{res.error}[/]")
        return 1
    if args.dry_run:
        console.print(f"Context that would be sent to Claude: {res.path}")
    else:
        console.print(res.telegram_text())
    return 0


def _account_moves(store) -> tuple[list[tuple[float, float]], float]:
    """SOL that left or entered the trading account without a trade, by time: + a profit moved to the vault, - a
    paper top-up; and the total topped up."""
    from .portfolio.topups import topups

    moves: list[tuple[float, float]] = []
    try:
        moves += [(r["ts"], float(r["sol_amount"] or 0.0))
                  for r in store.query("SELECT ts, sol_amount FROM vault_sweeps")]
    except Exception as exc:   # an older journal: no sweeps
        log.debug("vault sweeps unreadable: %s", exc)
    tops = topups(store)
    moves += [(at, -added) for at, _, added in tops]
    return sorted(moves), sum(added for _, _, added in tops)


def equity_curve(store, eq_rows) -> list[float]:
    """The bot's money over time: the trading account with the profit moved to the vault added back and paper
    top-ups counted from the start, so banking a profit isn't a loss and a top-up isn't a gain (report audit, Oct 11:
    0.5 SOL banked read as a 25% drawdown). It starts at the money put in and ends at what's there now (Oct 14:
    with the top-ups taken out of the later days instead, a bankroll topped up from 0.8 to 10 SOL drew at ~1 SOL)."""
    moves, added = _account_moves(store)
    out, k, adj = [], 0, added
    for r in eq_rows:   # by time
        while k < len(moves) and moves[k][0] <= r["ts"]:
            adj += moves[k][1]
            k += 1
        out.append((r["equity_sol"] or 0.0) + adj)
    return out


def growth_index(store, eq_rows) -> list[float]:
    """The trading account's growth from 1.0, every top-up and sweep taken out of the step it falls in (a
    time-weighted return): the report's max drawdown, in % of the money at stake at the time. Oct 14: on a curve in SOL
    a 0.5 SOL dip at 10 SOL read as a 40%+ drawdown when the top-up was taken out of the later days, and an early
    60% loss on 0.8 SOL as 6% when it is counted from the start."""
    moves, _ = _account_moves(store)
    out, k, prev, idx = [], 0, None, 1.0
    for r in eq_rows:   # by time
        flow = 0.0
        while k < len(moves) and moves[k][0] <= r["ts"]:
            flow += moves[k][1]
            k += 1
        eq = r["equity_sol"] or 0.0
        if prev and prev > 0:
            idx *= max(0.0, (eq + flow) / prev)
        prev = eq
        out.append(idx)
    return out


def cmd_report(args: argparse.Namespace) -> int:
    from .backtest.report import build_report, trades_from_rows
    from .portfolio.store import Store, unwatched

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    store = Store(path)
    rows = store.closed_positions()
    eq_rows = store.query("SELECT ts, equity_sol FROM equity ORDER BY ts")
    since = None
    if args.since:
        from datetime import datetime, timezone

        try:
            since = datetime.strptime(args.since, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            console.print("[red]--since takes a date like 2026-10-03 (UTC)[/]")
            return 2
        rows = [r for r in rows if (r["opened_at"] or 0) >= since]
        eq_rows = [r for r in eq_rows if r["ts"] >= since]
    slept = [r for r in rows if unwatched(r)]
    rows = [r for r in rows if not unwatched(r)]
    rep = build_report(trades_from_rows(rows), growth_index(store, eq_rows))
    console.rule(f"Journal {path}")
    if since:
        console.print(f"Paper trades opened since {args.since} (UTC); the shadow lines below cover their own windows")
    for line in rep.lines():
        console.print(line)
    if slept:
        net = sum(r["pnl_sol"] or 0.0 for r in slept)
        console.print(f"Kept apart (not in the numbers above): {len(slept)} unwatched trade(s), the bot wasn't "
                      f"watching when they should have sold; net {net:+.4f} SOL together:", markup=False,
                      highlight=False)
        for r in sorted(slept, key=lambda r: r["closed_at"] or 0)[-10:]:
            pct = (r["pnl_sol"] or 0.0) / r["entry_sol"] * 100 if r["entry_sol"] else 0.0
            console.print(f"  {r['symbol']:<12} {pct:+6.0f}%  {unwatched(r)}", markup=False, highlight=False)
        if len(slept) > 10:
            console.print(f"  ... and {len(slept) - 10} more", markup=False, highlight=False)
    import time as _time

    first = eq_rows[0]["ts"] if eq_rows else _time.time()     # a new journal: from its first minute
    start = max(_time.time() - 7 * 86400, since or 0.0, first)
    watched = store.watched_hours(start, _time.time())
    span_h = (_time.time() - start) / 3600
    if span_h > 1:
        console.print(f"The bot watched the market {watched:.0f} of the last {span_h:.0f} h ({watched / span_h:.0%}); "
                      f"trades come in about that much slower than on a computer that runs 24/7")
    speed = store.sell_speed()
    if speed:
        n, med, p90 = speed
        console.print(f"Sell speed (the order to the executor -> its answer): median {med:.1f}s, 90% within {p90:.1f}s "
                      f"over the last {n} sells")
    from .execution.attempts import attempt_lines

    # every order attempt step by step (the first live stage's timing and refusal lines): mechanics only
    for line in attempt_lines(store, _time.time(), getattr(args, "attempt_days", None) or 7.0):
        console.print(line, markup=False, highlight=False)
    from .risk.costs import CostModel
    from .risk.stage import stage_lines

    # the first live stage's state: its length, its pause rules' readings, buys by priority fee (#272), any pause
    for line in stage_lines(store, _time.time(), store.kv_get("risk_state") or {},
                            (store.kv_get("mode") or cfg.mode) != "live", CostModel(cfg.execution).account_cost_sol()):
        console.print(line, markup=False, highlight=False)
    opens = store.open_positions()
    if opens:
        def age(r) -> str:
            mins = (_time.time() - (r["opened_at"] or _time.time())) / 60
            return f"{mins:.0f} min" if mins < 120 else f"{mins / 60:.1f} h"
        console.print(f"Open positions (not in the numbers until they close): {len(opens)}: "
                      + ", ".join(f"{r['symbol']} ({age(r)}{', unwatched' if unwatched(r) else ''})" for r in opens),
                      markup=False, highlight=False)

    def plain(text: str) -> None:   # the shadow lines hold [brackets] that rich would read as markup
        console.print(text, markup=False, highlight=False)

    book, now = boost_book(cfg, store), _time.time()
    from .strategy.buyback_watch import report_lines as buyback_watch_lines

    if book.trades:
        for line in book.scorecard(now):
            plain(line)
        from .strategy.below_plan import lines as below_plan_lines  # report only (Nov 7, Ideas #369)
        from .strategy.boost import FILL_MODEL
        from .strategy.certify import lines as certify_lines
        from .strategy.certify import operator_lines, policy_fingerprint

        for line in (certify_lines(book, store, now, policy_fingerprint(cfg, FILL_MODEL))
                     + below_plan_lines(book, store, now) + operator_lines(book, store, now)):
            plain(line)
        rcl = book.realistic_cost_line(now)
        if rcl:
            plain(rcl)
        health = book.boost_health_line(now)
        if health:
            plain(health)
        awake = [r for r in store.closed_positions() if not unwatched(r)]
        bbl = book.buyback_line(awake, now)
        if bbl:
            plain(bbl)
        from .strategy.crowd_watch import report_lines as crowd_watch_lines

        for line in buyback_watch_lines(store, now) + crowd_watch_lines(store, now):   # read from the chain (mechanism)
            plain(line)
        cap = book.capture_line(now)
        for line in book.daily_lines(now) + book.jackpot_lines(now) + ([cap] if cap else []) \
                + book.version_lines(now, rows):
            plain(line)
        plain(book.summary_line(now))
        for hours in (72.0, 168.0):
            s = book.stats(now, hours)
            if s.closed:
                plain(f"  last {hours / 24:.0f} days: {s.closed} closed, avg {s.avg_pct:+.1f}% (typical "
                      f"{s.median_pct:+.1f}%), win rate {s.win_rate:.0%}")
        for line in book.breakdown(now):
            plain(line)
        pvs = book.paper_vs_shadow(awake)
        if pvs:
            plain(pvs)
            hcl = book.hybrid_call_line(awake)
            if hcl:
                plain(hcl)
            ex = cfg.exits_for("boost")
            if ex.boost_hybrid_at_s > 0 or ex.boost_sell_on_agent_buy:
                # Oct 15 (outside review, finding 1): the twins are scored under the same hybrid exit, so the gap is the
                # fills; the agent-timed sale isn't in the twins (it needs the agent's buys, ~+1 point)
                plain("    (the twins are scored under the bot's own exits: the gap is the fills"
                      + ("; the sale on the buyback agent's buy isn't in the twins, ~+1 point to paper"
                         if ex.boost_sell_on_agent_buy else "") + ")")
        pol = book.pool_open_line(awake, now)
        if pol:
            plain(pol)
        al = book.alarm_line(awake)
        if al:
            plain(al)
        tvc = book.ticks_vs_candles(now)
        if tvc:
            plain(tvc)
        for line in book.entry_rule_lines(now):
            plain(line)
        etl = book.exit_timing_line(now)
        if etl:
            plain(etl)
        spk = book.spike_exit_line(now)
        if spk:
            plain(spk)
        sty = book.steady_line(now)
        if sty:
            plain(sty)
        dcl = book.dead_coin_line(now)
        if dcl:
            plain(dcl)
        lel = book.late_exit_line(now)
        if lel:
            plain(lel)
        run = book.runner_line(now)
        if run:
            plain(run)
        rec = book.recording_line(now)
        if rec:
            plain(rec)
        slip = book.slippage_line(now)
        if slip:
            plain(slip)
    elif cfg.strategies.boost.enabled:   # the buyback monitor reads graduations, not the rule's triggers
        for line in buyback_watch_lines(store, now):
            plain(line)
    from .analysis.grad_baseline import baseline_line

    try:
        base = baseline_line(store, _time.time())
    except Exception:  # an older journal without the migration_curves table
        base = None
    if base:
        plain(base)
    if book.trades:   # not under the baseline: that needs recorded graduations, these don't
        for line in book.decision_lines(now):
            plain(line)
        for line in book.variant_lines(now):
            plain(line)
        ok, why = book.gate(now)
        paper_note = (" (paper buys anyway: strategies.boost.paper_ignores_switch)"
                      if not ok and cfg.mode == "paper" and cfg.strategies.boost.paper_ignores_switch else "")
        plain(f"BOOST trading is {'ON' if ok else 'OFF'}: {why}{paper_note}")
        ready, rwhy = book.readiness(now)
        plain(f"Ready for real money: {'YES' if ready else 'NO'} ({rwhy}; needs "
              f"{cfg.strategies.boost.live_min_shadow_trades}+ shadow trades over "
              f"{cfg.strategies.boost.live_min_shadow_days:.0f}+ days averaging above "
              f"{cfg.strategies.boost.live_min_shadow_avg_pct:+.0f}% by more than luck; "
              f"see research/LIVE_READINESS.md)")
        from .portfolio.growth import report_lines  # Ideas #294 / #298: the size the gate's trades support

        for line in report_lines(book, cfg, now):
            plain(line)
    rejects = store.query(
        "SELECT hard_fails, COUNT(*) n FROM evaluations WHERE safety_passed=0 GROUP BY hard_fails "
        "ORDER BY n DESC LIMIT 8")
    if rejects:
        console.print("Top safety rejections:")
        for r in rejects:
            console.print(f"  {r['n']:5d}  {r['hard_fails']}")
    return 0


def cmd_wallet(args: argparse.Namespace) -> int:
    from .execution.wallet import Wallet, WalletError

    if args.action == "new":
        try:
            w = Wallet.generate(args.path)
        except WalletError as exc:
            console.print(f"[red]{exc}[/]")
            return 1
        console.print(f"[green]New wallet created[/]: {w.pubkey}\nKeypair file: {args.path} "
                      "(readable by your user only)\n"
                      f"Add to .env: MEMEBOT_WALLET_KEYPAIR_PATH={args.path}\n"
                      "[bold]Back this file up somewhere safe and offline. Anyone with it controls the funds.[/]")
        return 0
    secrets = Secrets.from_env()
    try:
        w = Wallet.from_secrets(secrets)
    except WalletError as exc:
        console.print(f"[red]{exc}[/]")
        return 1
    cfg = load_config(args.config)
    if args.action == "reclaim":
        return asyncio.run(_reclaim(cfg, w, args.burn or [], args.yes))

    async def bal() -> float:
        from .data.solana_rpc import SolanaRpc

        rpc = SolanaRpc(cfg.api.rpc_url, 2.0)
        try:
            return await rpc.get_balance_sol(w.pubkey)
        finally:
            await rpc.close()

    console.print(f"Wallet {w.pubkey}: {asyncio.run(bal()):.4f} SOL")
    return 0


async def _reclaim(cfg: Config, wallet, burn: list[str], yes: bool) -> int:
    """Close empty token accounts (and burn+close the mints named with --burn) to get deposits back."""
    from .data.solana_rpc import SolanaRpc
    from .execution.accounts import plan_reclaim, reclaim_accounts
    from .portfolio.store import Store

    protect: list[str] = []
    if Path(cfg.storage.db_path).exists():
        store = Store(cfg.storage.db_path)
        protect = [row["mint"] for row in store.open_positions()]
        store.close()
    rpc = SolanaRpc(cfg.api.rpc_url, 2.0)
    try:
        accounts = await rpc.get_token_accounts(wallet.pubkey)
        chosen, skipped = plan_reclaim(accounts, burn_mints=burn, protect_mints=protect)
        for why in skipped:
            console.print(f"[dim]skip {why}[/]")
        if not chosen:
            console.print("Nothing to reclaim.")
            return 0
        total = sum(a.rent_sol for a in chosen)
        n_burn = sum(1 for a in chosen if a.amount > 0)
        console.print(f"{len(chosen)} token account(s) can be closed for {total:.5f} SOL"
                      + (f" ({n_burn} after burning their leftover tokens)" if n_burn else ""))
        if not yes:
            console.print("Dry run. Add [bold]--yes[/] to do it.")
            return 0
        res = await reclaim_accounts(rpc, wallet, chosen)
        console.print(f"[green]Closed {res.closed}[/] account(s), reclaimed {res.sol_reclaimed:.5f} SOL")
        for err in res.errors:
            console.print(f"[red]{err}[/]")
        return 0 if not res.errors else 1
    finally:
        await rpc.close()


def cmd_swap_check(args: argparse.Namespace) -> int:
    """Dry-run the fee-free swap route (execution.router: build) on today's pump.fun: nothing is signed or sent."""
    cfg = load_config(args.config)
    return asyncio.run(_swap_check(cfg, Secrets.from_env(), args.mint or [], args.sol))


async def _swap_check(cfg: Config, secrets: Secrets, mints: list[str], sol: float) -> int:
    """For a coin on the curve and one on PumpSwap (or the given mints): build a buy and a sell with Jupiter's
    fee-free /build for a wallet that holds the coin, and simulate both on the RPC (signatures not checked).
    Shows the route, whether it would land, what it delivers against what it promised, the compute used and
    how many more tokens it gets than Jupiter's /order (its fee)."""
    from .constants import LAMPORTS_PER_SOL
    from .data.jupiter import Jupiter
    from .data.pumpfun import PumpFunApi, PumpSwapApi
    from .data.solana_rpc import SolanaRpc
    from .utils.http import ApiError

    a, exe = cfg.api, cfg.execution
    jup = Jupiter(a.jupiter_base_url, a.jupiter_rps, api_key=secrets.jupiter_api_key, timeout_s=a.timeout_s)
    rpc = SolanaRpc(a.rpc_url, 1.0, timeout_s=a.timeout_s)
    pump = PumpFunApi(timeout_s=a.timeout_s)
    swap_api = PumpSwapApi(timeout_s=a.timeout_s)
    ok_all, lamports = True, int(sol * LAMPORTS_PER_SOL)
    try:
        if not mints:
            for graduated in (False, True):
                try:
                    coins, _ = await pump.scan_coins(graduated=graduated)
                except ApiError as exc:
                    console.print(f"[yellow]pump.fun didn't list coins ({exc}); try again in a minute or pass "
                                  "--mint[/]")
                    coins = []
                # BOOST sells on PumpSwap
                coins = [c for c in coins if (c.get("usd_market_cap") or 0) > 8000
                         and c.get("program") in (None, "pump")
                         and (c.get("pump_swap_pool") or c.get("pool_address") or not graduated)]
                if coins:
                    mints.append(coins[0]["mint"])
        if not mints:
            # pump.fun's web APIs refuse the home PC since ~Oct 30: the same coins from the chain (Nov 8 dry run)
            from .data.chain_takers import boost_coins, curve_coins

            try:
                mints = [c["mint"] for c in await curve_coins(rpc, 1)] + [c["mint"] for c in await boost_coins(rpc, 1)]
            except ApiError as exc:
                console.print(f"[yellow]the chain fallback failed ({exc})[/]")
        if not mints:
            console.print("[red]neither pump.fun nor the chain gave a coin to test with; pass --mint[/]")
            return 1
        for mint in mints:
            console.rule(mint)
            try:
                ok_all &= await _swap_check_coin(console, rpc, jup, swap_api, exe, mint, sol, lamports)
            except ApiError as exc:
                console.print(f"[yellow]{exc}: the RPC or an API is rate-limiting; wait a minute "
                              "(a HELIUS_API_KEY in .env helps)[/]")
                ok_all = False
    finally:
        for c in (jup, rpc, pump, swap_api):
            await c.close()
    if ok_all:
        console.print("[green]The fee-free route works today.[/] To use it with real money set "
                      "execution.router: build (and run this again the week you go live).")
    else:
        console.print("[red]Something above would fail: don't trade real money until this passes; send Claude the "
                      "output (`router: auto` is no safe fallback: PumpPortal's route can skim its fee slack).[/]")
    return 0 if ok_all else 1


async def _swap_check_coin(console, rpc, jup, swap_api, exe, mint: str, sol: float, lamports: int) -> bool:
    """swap-check for one coin: a buy (as a wallet with SOL) and a sell (as one holding the coin), simulated.
    True if both would land and deliver what the route promised."""
    import time

    from .constants import LAMPORTS_PER_SOL, SOL_MINT
    from .data.solana_rpc import is_program_owned
    from .execution.route_build import BuildError, assemble, token_accounts, token_amount
    from .utils.http import ApiError

    ok = True

    async def patient(fn, *args):
        """The public RPC asks for 10 s pauses; this is a one-off check, so wait instead of failing."""
        for attempt in range(3):
            try:
                return await fn(*args)
            except ApiError as exc:
                if exc.status != 429 or attempt == 2:
                    raise
                await asyncio.sleep(11)

    # the buy: any wallet with SOL (the coin's latest buyers); the sell: a wallet holding the coin
    try:
        recent = await swap_api.trades(mint, time.time(), pages=1)
    except ApiError as exc:
        console.print(f"[dim]pump.fun trades unavailable ({exc})[/]")
        recent = []
    if not recent:   # the venue's latest landed trades from the chain instead (Nov 8 dry run)
        from .data.chain_takers import recent_trades
        from .data.pool_price import PoolPriceWatcher, bonding_curve_address, canonical_pool

        cp = (await patient(PoolPriceWatcher(rpc).curve_prices, [mint])).get(mint)
        venue = canonical_pool(mint) if cp is None or cp.complete else bonding_curve_address(mint)
        recent = await patient(recent_trades, rpc, venue, mint)
    async def quiet(owner: str) -> bool:
        """A trading bot's balances change between our reads and the simulation, which garbles the check."""
        first = (await patient(rpc.get_balance_sol, owner), await patient(rpc.get_token_balance, owner, mint))
        await asyncio.sleep(3)
        return first == (await patient(rpc.get_balance_sol, owner), await patient(rpc.get_token_balance, owner, mint))

    buyer, holder, held = None, None, 0
    for owner in list(dict.fromkeys(t[1] for t in reversed(recent) if t[2]))[:30]:
        if is_program_owned(owner) or not await quiet(owner):
            continue
        bal = await patient(rpc.get_balance_sol, owner)
        if buyer is None and bal >= sol + 0.02:
            buyer = owner
        if holder is None and bal >= 0.01:
            amount = (await patient(rpc.get_token_balance, owner, mint))[0]
            if amount > 0:
                holder, held = owner, amount
        if buyer and holder:
            break
    if holder is None:   # nobody recent still holds it: the largest holders (the public RPC often refuses)
        try:
            accs = (await patient(rpc.get_largest_accounts, mint))[:12]
            parsed = await patient(rpc.get_multiple_accounts_parsed, [x["address"] for x in accs])
            for acc, x in zip(accs, parsed):
                owner = ((((x or {}).get("data") or {}).get("parsed") or {}).get("info") or {}).get("owner")
                if owner and not is_program_owned(owner) and await patient(rpc.get_balance_sol, owner) >= 0.01 \
                        and await quiet(owner):
                    holder, held = owner, int(acc.get("amount") or 0)
                    break
        except ApiError as exc:
            console.print(f"[dim]largest holders unavailable ({exc})[/]")
    if buyer is None and holder is None:
        console.print("[yellow]found no wallet to simulate with; try another --mint[/]")
        return False
    bought = 0
    for side, in_mint, out_mint in (("buy", SOL_MINT, mint), ("sell", mint, SOL_MINT)):
        taker = buyer if side == "buy" else holder
        if taker is None:
            console.print(f"  {side}: [yellow]no wallet to simulate it with[/]")
            ok = False
            continue
        # the sell: what the test buy would have got (as the bot sells what it bought), from their bag
        amount = lamports if side == "buy" else min(held, bought or held // 10)
        try:
            build = await jup.build(in_mint, out_mint, amount, taker=taker, slippage_bps=exe.curve_slippage_bps)
            swap = assemble(build, taker, exe.build_compute_units, exe.priority_fee_sol, mints=(in_mint, out_mint))
        except (BuildError, ApiError) as exc:
            console.print(f"  {side}: [red]no transaction[/] ({exc} {getattr(exc, 'body', '') or ''})")
            ok = False
            continue
        watch = [taker, *token_accounts(taker, mint)]
        pre = (await patient(rpc.get_token_balance, taker, mint))[0] if side == "buy" else 0
        before = await patient(rpc.get_balance_sol, taker)
        res = await patient(rpc.simulate_transaction, swap.unsigned_b64(), watch)
        value = (res or {}).get("value") or {}
        accounts = value.get("accounts") or []
        units = value.get("unitsConsumed")
        line = f"  {side} via {' > '.join(swap.route)} (as {taker[:6]}..): "
        if value.get("err"):
            ok = False
            logs = [x for x in value.get("logs") or [] if "rror" in x or "failed" in x][-2:]
            console.print(line + f"[red]would fail[/] {value['err']} {' | '.join(logs)}")
            continue
        if side == "buy":
            got = max((token_amount(x) or 0) for x in accounts[1:]) - pre if len(accounts) > 1 else 0
            spent = (before - accounts[0]["lamports"] / LAMPORTS_PER_SOL) if accounts else 0.0
            allowed = sol + exe.priority_fee_sol + 0.006   # the executor's own limit (LiveExecutor._check_built)
            good, bought = got >= swap.min_out and spent <= allowed, swap.out_amount
            what = (f"{got} tokens for {spent:.5f} SOL (route promised {swap.out_amount}, at least {swap.min_out}; "
                    f"the bot allows up to {allowed:.4f} SOL)")
        else:
            got_sol = (accounts[0]["lamports"] / LAMPORTS_PER_SOL - before) if accounts else 0.0
            good = got_sol >= swap.min_out / LAMPORTS_PER_SOL - exe.priority_fee_sol - 0.0001
            what = f"{got_sol:+.5f} SOL for {amount} tokens (route promised {swap.out_amount / LAMPORTS_PER_SOL:.5f})"
        ok &= good
        cu = f"{units:,} of {exe.build_compute_units:,} compute units" if units else "compute units unknown"
        console.print(line + ("[green]would land[/], " if good else "[red]delivers too little[/], ")
                      + what + f"; {cu}")
        if units and units > 0.85 * exe.build_compute_units:
            console.print(f"  [yellow]raise execution.build_compute_units above {int(units * 1.3):,}[/]")
            ok = False
        try:
            order = await jup.order(in_mint, out_mint, amount, taker=taker, slippage_bps=exe.curve_slippage_bps)
            if order.out_amount and swap.out_amount:
                console.print(f"  /order would give {swap.out_amount / order.out_amount * 100 - 100:+.2f}% less "
                              f"(its fee: {order.fee_bps} bps; prices move between the two quotes)")
        except Exception as exc:  # the comparison is informational
            log.debug("order quote failed: %s", exc)
    return ok


def cmd_status(args: argparse.Namespace) -> int:
    import json
    import time

    from .portfolio.store import Store
    from .risk.manager import utc_day

    cfg = load_config(args.config)
    if not Path(cfg.storage.db_path).exists():
        console.print("[yellow]no journal yet; start the bot with memebot run[/]")
        return 1
    store = Store(cfg.storage.db_path)
    eq = store.query("SELECT * FROM equity ORDER BY ts DESC LIMIT 1")
    rs = store.kv_get("risk_state") or {}
    paused = store.kv_get("paused_strategies") or {}
    if eq:
        e = eq[0]
        age = time.time() - e["ts"]
        console.print(f"Equity {e['equity_sol']:.4f} SOL | cash {e['cash_sol']:.4f} | open {e['open_positions']} "
                      f"| regime {e['regime']} | last update {age / 60:.0f} min ago")
    today = utc_day(time.time())
    rows = [r for r in store.closed_positions() if r["closed_at"] and utc_day(r["closed_at"]) == today]
    pnl = sum(r["pnl_sol"] or 0 for r in rows)
    console.print(f"Today: {len(rows)} closed trades, PnL {pnl:+.4f} SOL")
    paper_note = (" (real money would be stopped; paper keeps trading: risk.paper_ignores_pauses)"
                  if cfg.mode == "paper" and cfg.risk.paper_ignores_pauses else "")
    if rs.get("kill_switch"):
        console.print(f"[red]KILL SWITCH ON[/]: {rs.get('kill_reason')}{paper_note}")
    if rs.get("halted_until_day"):
        console.print(f"[yellow]New entries paused until {rs['halted_until_day']} "
                      f"({rs.get('halt_reason') or 'daily loss limit'})[/]{paper_note}")
    if rs.get("stage_pause"):   # the first live stage's rules (risk/stage.py); paper only reports them
        from .risk.stage import status_text

        console.print(status_text(rs["stage_pause"], (store.kv_get("mode") or cfg.mode) == "live"), markup=False,
                      highlight=False)
    for name, why in paused.items():
        console.print(f"[yellow]paused strategy {name}[/]: {why}")
    vault = store.kv_get("vault_state")
    if vault and (vault.get("sweeps") or vault.get("pending_sol")):
        console.print(f"Profit vault: ${vault['stable_usd']:,.2f} USDC banked, {vault['pending_sol']:.3f} SOL pending")
    if eq:
        from .portfolio.capacity import summary_line as money_line

        mm = money_line(cfg, eq[0]["equity_sol"], store.kv_get("start_equity") or cfg.risk.starting_balance_sol)
        if mm:
            console.print(mm, markup=False, highlight=False)
    obs = store.query("SELECT COUNT(*) n, SUM(done) d FROM observations")[0]
    if obs["n"]:
        console.print(f"ML training data: {obs['d'] or 0} labeled of {obs['n']} observed tokens "
                      "(`memebot train` once you have 300+)")
    if store.kv_get("manual_pause"):
        console.print("[yellow]Manually paused (Telegram /resume to continue)[/]")
    t = Table(title="Open positions")
    for col in ("symbol", "strategy", "entry $", "last $", "gain", "SOL in", "age"):
        t.add_column(col)
    for r in store.open_positions():
        last = json.loads(r["data"]).get("last_price_usd") or r["entry_price_usd"]
        gain = (last / r["entry_price_usd"] - 1) * 100 if r["entry_price_usd"] else 0
        t.add_row(r["symbol"], r["strategy"], f"{r['entry_price_usd']:.8g}", f"{last:.8g}", f"{gain:+.1f}%",
                  f"{r['entry_sol']:.3f}", f"{(time.time() - r['opened_at']) / 60:.0f}m")
    console.print(t)
    return 0


def cmd_net_check(args: argparse.Namespace) -> int:
    from .utils.netcheck import advice, host, run_checks

    cfg = load_config(args.config)
    results = asyncio.run(run_checks(cfg))
    table = Table(title="Can this computer reach the services the bot uses?")
    for col in ("service", "host", "used for", "result"):
        table.add_column(col)
    for r in results:
        colour = "green" if r.ok and "429" not in r.verdict else ("yellow" if r.ok else "red")
        table.add_row(r.service.name, host(r.service.url), r.service.used_for, f"[{colour}]{r.verdict}[/]")
    console.print(table)
    for line in advice(results):
        console.print(line)
    return 0 if all(r.ok for r in results if r.service.needed_by_boost) else 1


def cmd_chain_scan(args: argparse.Namespace) -> int:
    """Run the on-chain curve feed for a few minutes beside pump.fun's board (research/ONCHAIN_DISCOVERY_OCT26.md)."""
    from .utils.chainscan import chain_scan

    cfg = load_config(args.config)
    console.print(f"Finding BOOST's coins on-chain for {args.minutes:g} min (Ctrl+C stops early)...")
    try:
        res = asyncio.run(chain_scan(cfg, args.minutes, say=console.print))
    except KeyboardInterrupt:
        return 1
    for line in res.summary():
        console.print(line)
    if not res.writes:
        console.print("[red]No curve writes arrived: the RPC node's websocket refused the subscription or can't be "
                      "reached. Leave strategies.boost.scan_source on board.[/]")
        return 1
    console.print("The feed works here. To use it when the board fails: memebot set strategies.boost.scan_source="
                  "fallback")
    return 0


def cmd_find_insiders(args: argparse.Namespace) -> int:
    """Score the wallets that trade coins' opening minutes: who buys first, and who pays for it."""
    import time as _time

    from .analysis.insiders import CoinTrades, base_rate, ranked, score_wallets
    from .data.pumpfun import PumpFunApi, PumpSwapApi
    from .portfolio.store import Store
    from .strategy.boost import ShadowBook

    cfg = load_config(args.config)
    store = Store(cfg.storage.db_path) if Path(cfg.storage.db_path).exists() else None

    async def run() -> list[CoinTrades]:
        coins: list[tuple[str, float, bool | None]] = []
        if store is not None:  # the bot's own BOOST triggers: graduated or not, an unbiased mix
            book = ShadowBook(cfg.strategies.boost, store)
            for t in sorted(book.trades, key=lambda t: -t.ts):
                if t.created_at:
                    coins.append((t.mint, t.created_at, (t.graduated_at is not None) if t.closed else None))
        swap = PumpSwapApi(rate_per_s=args.rate, timeout_s=cfg.api.timeout_s)
        pf = PumpFunApi(rate_per_s=0.5, timeout_s=cfg.api.timeout_s)
        try:
            if len(coins) < args.coins:  # top up with recent graduations; winners only, so outcome unknown
                for c in (await pf.scan_coins(graduated=True))[0]:
                    created = (c.get("created_timestamp") or 0) / 1000
                    if created and _time.time() - created < 7 * 86400:
                        coins.append((c["mint"], created, None))
            out = []
            for i, (mint, created, grad) in enumerate(coins[: args.coins]):
                try:
                    tr = await swap.trades(mint, created + args.window, pages=3)
                except Exception as exc:
                    console.print(f"[dim]{mint[:8]}: {exc}[/]")
                    continue
                out.append(CoinTrades(mint, created, grad, [t for t in tr if t[0] >= created - 5]))
                if (i + 1) % 10 == 0:
                    console.print(f"[dim]{i + 1}/{min(len(coins), args.coins)} coins[/]")
            return out
        finally:
            await swap.close()
            await pf.close()

    coins = asyncio.run(run())
    if not coins:
        console.print("[yellow]no coins to scan yet: let the bot record some BOOST triggers first[/]")
        return 1
    base = base_rate(coins)
    groups = ranked(score_wallets(coins, early_s=args.early), min_coins=args.min_coins, base=base)
    known = sum(c.graduated is not None for c in coins)
    console.print(f"Scanned the first {args.window:.0f} s of {len(coins)} coins ({known} with a known outcome"
                  + (f", {base:.0%} of them graduated" if base is not None else "") + ").")
    saved = {}
    for label in ("dumps on followers", "creator", "fast flipper", "copy candidate"):
        rows = groups.get(label, [])[: args.top]
        saved[label] = [{"wallet": s.wallet, "early_coins": s.early_coins, "graduated": s.graduated_share,
                         "median_hold_s": s.median_hold, "followers_avg_pct": s.followers_avg} for s in rows]
        if not rows:
            continue
        t = Table(title=f"{label} ({len(groups[label])})")
        for col in ("wallet", "early coins", "graduated", "median hold", "followers' result", "launched"):
            t.add_column(col)
        for s in rows:
            t.add_row(s.wallet, str(s.early_coins),
                      "-" if s.graduated_share is None else f"{s.graduated_share:.0%}",
                      "-" if s.median_hold is None else f"{s.median_hold:.0f}s",
                      "-" if s.followers_avg is None else f"{s.followers_avg:+.1f}%", str(s.launched))
        console.print(t)
    if store is not None:
        store.kv_set("insider_scan", {"ts": _time.time(), "coins": len(coins), "wallets": saved})
    cands = [r["wallet"] for r in saved.get("copy candidate", [])]
    console.print("\n[bold]Never copy[/] the 'dumps on followers' and 'fast flipper' wallets: the people who buy "
                  "right behind them lose. They're good fade candidates (copytrade.mode: fade).")
    if cands:
        console.print("Copy candidates to paper-test (config.yaml):\n  strategies:\n    copytrade:\n"
                      "      enabled: true\n      wallets:\n" + "\n".join(f"        - {w}" for w in cands))
    else:
        console.print("No copy candidates yet: a wallet needs early buys on 3+ coins with a known outcome, "
                      "graduating clearly more often than the rest. Outcomes come from the bot's BOOST shadow "
                      "trades, so run it again after the bot has recorded a few days of them.")
    return 0


def cmd_backtest_boost(args: argparse.Namespace) -> int:
    """Replay the recorded BOOST triggers under other rules (Ideas #138)."""
    import time as _time

    from .config import ShadowVariant
    from .portfolio.store import Store
    from .risk.costs import CostModel
    from .strategy.boost import CANDLE_KEEP_S, ShadowBook, SideCosts, backtest_lines

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    bc = cfg.strategies.boost
    if args.old_rules:  # the rules before Sept 28
        rules, label = ShadowVariant(entry_frac=0.60, stop_pct=30.0, exit_after_s=180.0, curve_time_stop_min=30.0), \
            "old rules (60%, -30%)"
    elif args.variant:
        if args.variant not in bc.shadow_variants:
            console.print(f"[red]no variant named {args.variant!r}; the variants are: "
                          f"{', '.join(bc.shadow_variants) or 'none'}[/]")
            return 2
        rules, label = bc.shadow_variants[args.variant], args.variant
    else:
        def floats(s):
            return [float(x) for x in s.split(",")] if s else None
        def bounds(items):
            out = {}
            for item in items or []:
                key, _, val = item.partition("=")
                out[key.strip()] = float(val)
            return out

        split = floats(args.split_stop)
        rules = ShadowVariant(feature_min=bounds(args.min), feature_max=bounds(args.max),
                              entry_frac=args.entry_frac, max_climb_min=args.max_climb, stop_pct=args.stop,
                              split_stop=tuple(split) if split else None,
                              exit_after_s=args.exit_after, curve_time_stop_min=args.curve_stop_min,
                              take_pct=args.take, take_after_s=args.take_after, confirm_pct=args.confirm,
                              max_below_peak_pct=args.max_below_peak, min_frac=args.min_frac,
                              skip_hours_utc=[int(x) for x in floats(args.skip_hours) or []])
        label = "your rules"
    store = Store(path)
    book = ShadowBook(bc, store)
    since = _time.time() - args.days * 86400 if args.days else 0.0
    trades = [t for t in book.all_trades() if t.closed and t.ts >= since]
    saved = store.candles_all()
    missing = [t for t in trades if t.mint not in saved]
    if missing and args.fetch:
        from .data.pumpfun import PumpSwapApi

        console.print(f"downloading candles for {len(missing)} shadow trades (about one a second)...")

        async def fetch() -> None:
            api = PumpSwapApi(rate_per_s=1.0, timeout_s=cfg.api.timeout_s)
            try:
                for t in missing:
                    try:
                        g = await api.graduated_at(t.mint)
                        cs = await api.candles(t.mint, int((t.ts - 3600) * 1000), t.ts + CANDLE_KEEP_S)
                    except Exception as exc:
                        console.print(f"[dim]{t.symbol}: {exc}[/]")
                        continue
                    book.save_candles(t, cs, g)
            finally:
                await api.close()

        asyncio.run(fetch())
        saved = store.candles_all()
        missing = [t for t in trades if t.mint not in saved]
    ex = cfg.exits_for("boost")
    costs = SideCosts.from_model(CostModel(cfg.execution), bc.shadow_size_sol, 150.0, bc.priority_fee_sol)
    for line in backtest_lines(trades, saved, rules, label, costs, ex.stop_loss_pct, ex.boost_sell_after_s,
                               ex.time_stop_minutes * 60 if ex.time_stop_minutes < 1e6 else None,
                               window_h=bc.shadow_window_hours if args.window is None else args.window,
                               min_trades=bc.shadow_min_trades if args.min_trades is None else args.min_trades,
                               bar_pct=bc.shadow_min_avg_pct if args.bar is None else args.bar,
                               base_entry_frac=bc.buy_frac, skip_mayhem=bc.skip_mayhem,
                               entry_on_close=bc.buy_check_s > 0):
        console.print(line, highlight=False)
    if missing:
        console.print(f"[dim]{len(missing)} shadow trades have no saved candles and were left out "
                      f"(add --fetch to download them).[/]")
    return 0


def cmd_new_journal(args: argparse.Namespace) -> int:
    """Start a fresh paper journal and keep the old one (Ideas #148)."""
    import time as _time

    from .utils.singleton import AlreadyRunning, InstanceLock

    cfg = load_config(args.config)
    path = Path(cfg.storage.db_path)
    if not path.exists():
        console.print(f"No journal at {path} yet: the next start creates a fresh one.")
        return 0
    lock = InstanceLock(path.with_suffix(".lock"))
    try:
        lock.acquire()
    except AlreadyRunning:
        console.print("[red]The bot is running.[/] Stop it first (Ctrl+C), then run this again.")
        return 1
    try:
        stamp = _time.strftime("%Y%m%d-%H%M")
        kept = path.with_name(f"{path.stem}-{args.name or 'old'}-{stamp}{path.suffix}")
        for suffix in ("", "-wal", "-shm"):
            src = Path(str(path) + suffix)
            if src.exists():
                src.rename(Path(str(kept) + suffix))
    finally:
        lock.release()
    console.print(f"Kept the old journal as {kept}. The next start creates a fresh {path}.\n"
                  f"To look at the old one: memebot report --db {kept}")
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    """A read-only page that shows the bot trading (Ideas #305; docs/DASHBOARD_DESIGN.md). Its own process: it
    reads the journal and never writes it, so it can run, stop and crash without touching trading."""
    import socket
    import webbrowser

    from .dashboard import demo as demo_mod
    from .dashboard.server import Dashboard, needs_key, new_key, serve

    cfg = load_config(args.config)
    live_demo = None
    if args.demo:
        # the demo sells with the hybrid (#265, on in paper): show its 30 s check whatever this config says
        cfg.exit_overrides.boost = {**(cfg.exit_overrides.boost or {}), "boost_hybrid_at_s": 30.0}
        path = demo_mod.make()
        live_demo = demo_mod.LiveDemo(path)
        live_demo.start()
    else:
        path = Path(args.db or cfg.storage.db_path)
        if not path.exists():
            console.print(f"[red]No journal at {path}.[/] Start the bot first (`memebot run`), or try `memebot "
                          f"dashboard --demo` to see the page with made-up data.")
            return 1
    host = args.host or ("0.0.0.0" if args.lan else "127.0.0.1")
    # beyond this computer, a new random key each start: in the link once, then a cookie (Oct 26 security review)
    key = new_key() if needs_key(host) else None
    dash = Dashboard(cfg, path, demo=args.demo, token=key)
    try:
        server = serve(dash, host, args.port)
    except OSError as exc:
        console.print(f"[red]Can't listen on {host}:{args.port}:[/] {exc}. Another dashboard running? Try --port 8788.")
        return 1
    url = f"http://127.0.0.1:{args.port}/" + (f"?key={key}" if key else "")
    console.print(f"[green]Dashboard:[/] {url}  (read-only; Ctrl+C stops it, the bot keeps running)"
                  + ("  [yellow]DEMO DATA[/]" if args.demo else ""))
    if key:
        try:
            lan_ip = socket.gethostbyname(socket.gethostname())
        except OSError:
            lan_ip = "this-computer's-address"
        console.print(f"From a phone on the same Wi-Fi or over Tailscale: http://{lan_ip}:{args.port}/?key={key}  "
                      "Only a browser that opened this link gets in (the key is new each start: open the new link "
                      "then). It travels unencrypted on the Wi-Fi: use it at home or over Tailscale, never on shared "
                      "Wi-Fi, and never forward the port on your router.", markup=False, highlight=False)
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        dash.close()
        if live_demo is not None:
            live_demo.stop.set()
    return 0


def cmd_paper_topup(args: argparse.Namespace) -> int:
    """Refill the paper bankroll and keep the journal (Oct 9): below ~0.63 SOL a 0.8 SOL profile can't size a
    0.05 SOL buy (8% of equity), so paper stops buying while the shadow book goes on. `new-journal` would also
    throw away the shadow book and its 14-day clock; this only changes the paper cash."""
    from .portfolio.store import Store
    from .utils.singleton import AlreadyRunning, InstanceLock

    cfg = load_config(args.config)
    path = Path(cfg.storage.db_path)
    if cfg.mode != "paper":
        console.print("[red]Paper only:[/] a live bot's cash is the wallet's real balance.")
        return 1
    if not path.exists():
        console.print(f"No journal at {path} yet: the next start uses risk.starting_balance_sol.")
        return 0
    to = args.to if args.to is not None else cfg.risk.starting_balance_sol
    lock = InstanceLock(path.with_suffix(".lock"))
    try:
        lock.acquire()
    except AlreadyRunning:      # the running bot applies it within a minute, once no position is open
        import time as _time

        from .engine import PAPER_TOPUP_KEY

        store = Store(path)
        if store.kv_get("mode") == "live":
            console.print("[red]This journal belongs to a live run:[/] its cash is the wallet's.")
            return 1
        store.kv_set(PAPER_TOPUP_KEY, {"to": to, "at": _time.time()})
        store.close()
        console.print(f"The bot is running: it sets its paper cash to {to:.4f} SOL within a minute (once no position "
                      f"is open). `memebot status` shows it. A bot older than Oct 9 ignores this: `git pull` and "
                      f"`memebot restart` first.")
        return 0
    try:
        store = Store(path)
        if store.kv_get("mode") == "live":
            console.print("[red]This journal belongs to a live run:[/] its cash is the wallet's.")
            return 1
        if store.open_positions():
            console.print("[yellow]Positions are still open:[/] top up once they have closed (`memebot status`).")
            return 1
        old = float(store.kv_get("cash_sol") or 0.0)
        if to <= old:
            console.print(f"Paper cash is {old:.4f} SOL, already at or above {to:.4f}: nothing to do.")
            return 0
        from .portfolio.topups import note_paper_topup

        rs = store.kv_get("risk_state") or {}
        rs.update({"kill_switch": False, "kill_reason": None, "peak_equity": to, "halted_until_day": None,
                   "day_start_equity": to, "halt_reason": None, "limit_days": []})
        note_paper_topup(store, store.kv_get("start_equity"), to - old)
        store.kv_set("cash_sol", to)
        store.kv_set("risk_state", rs)
        store.kv_set("start_equity", to)         # the vault rebuilds from here before banking again
        store.event("paper_topup", f"paper cash {old:.4f} -> {to:.4f} SOL (+{to - old:.4f}); trades, the shadow "
                                   f"book and the vault are unchanged")
        store.close()
    finally:
        lock.release()
    console.print(f"[green]Paper cash {old:.4f} -> {to:.4f} SOL.[/] Trades, the shadow book and the profit vault are "
                  f"unchanged; the kill switch and drawdown are measured from now. Start the bot again.")
    return 0


def cmd_capacity(args: argparse.Namespace) -> int:
    """Ideas #292: how much money BOOST can put to work, for this config (research/capacity_study.py)."""
    from .portfolio import capacity as cap

    cfg = load_config(args.config)
    frac, k = cap.position_fraction(cfg), cap.impact_per_sol()
    mm = cfg.money_manager
    console.print(f"A trade costs ~{k * 100:.1f}% of itself per SOL of size in price impact (buy on the curve at "
                  f"~{cap.BUY_FRAC:.0%} + sale into the pool); the bot puts {frac:.0%} of the bankroll in a trade.",
                  highlight=False)
    console.print("  edge | best trade | bankroll for it | SOL a trade | SOL a day (70) | stops paying at",
                  highlight=False)
    for e in sorted({2.0, 4.0, 6.0, 10.0, mm.assumed_edge_pct}):
        best = cap.optimal_size_sol(e)
        console.print(f"{e:>5g}% | {best:>6.2f} SOL | {best / frac if frac else 0:>11.1f} SOL | "
                      f"{cap.profit_per_trade_sol(best, e):>11.4f} | {70 * cap.profit_per_trade_sol(best, e):>14.2f} | "
                      f"{2 * best:>11.2f} SOL", highlight=False)
    console.print("Past the bankroll for the best size, more money adds nothing: the extra just sits there. "
                  "The edge is a guess until paper measures it.", highlight=False)
    if mm.enabled:
        start = cfg.risk.starting_balance_sol
        console.print(f"Money manager ON: grows the bankroll to {cap.compound_target_sol(cfg, start):.2f} SOL, then "
                      f"banks everything above it" + (f"; trades capped at {cap.size_cap_sol(cfg):.2f} SOL"
                                                      if cap.size_cap_sol(cfg) else ""), highlight=False)
    else:
        console.print("Money manager OFF (profit_sweep banks part of every profit). To grow the bankroll to the "
                      "best amount first: memebot set money_manager.enabled=true", highlight=False)
    return 0


def telegram_checks(cfg, get=None) -> list[tuple[bool | None, str]]:
    """Why Telegram commands might go unanswered (Oct 20): the settings, the .env keys, and Telegram's own view of the
    bot (is the token valid, is a webhook blocking the reader). Never prints the token."""
    import httpx

    n = cfg.notify
    out: list[tuple[bool | None, str]] = [
        (bool(n.telegram_enabled), f"notify.telegram_enabled: {n.telegram_enabled}"
         + ("" if n.telegram_enabled else " (nothing is sent or read: memebot telegram-setup turns it on)")),
        (bool(n.telegram_commands), f"notify.telegram_commands: {n.telegram_commands}"),
        (None, f"notify.telegram_allow_update: {n.telegram_allow_update} (/update and /switch need it)")]
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN", ""), os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        out.append((False, "TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID: " + ("both missing" if not (token or chat) else
                                                                         "one is missing") + " in .env"))
        return out
    if chat.lstrip().startswith("-"):
        out.append((False, "TELEGRAM_CHAT_ID is a group's id: the bot only obeys your private chat with it "
                           "(memebot telegram-setup finds the right one)"))
    get = get or (lambda url: httpx.get(url, timeout=10))
    base = f"https://api.telegram.org/bot{token}"
    try:
        me = get(f"{base}/getMe")
        if me.status_code != 200:
            out.append((False, f"Telegram rejects the bot token (HTTP {me.status_code}): memebot telegram-setup"))
            return out
        out.append((True, f"bot token works: @{(me.json().get('result') or {}).get('username', '?')}"))
        info = get(f"{base}/getWebhookInfo")
        try:
            body = info.json() if info.status_code == 200 else {}
        except ValueError:
            body = {}
        if not isinstance(body, dict) or body.get("ok") is not True or not isinstance(body.get("result"), dict):
            # fifth review, Part A (finding 10): an answer that isn't Telegram's doesn't mean "no webhook"
            out.append((False, f"couldn't check for a webhook (HTTP {info.status_code}): run memebot doctor again"))
            return out
        hook = body["result"].get("url")
        out.append((not hook, "no webhook set" if not hook else
                    "a webhook is set on this bot (another tool?): it blocks reading commands; the bot removes it "
                    "when it starts"))
    except Exception as exc:
        out.append((False, f"can't reach api.telegram.org ({type(exc).__name__}): the internet, a VPN or a firewall"))
    return out


def error_summary(rows, top: int = 3, max_len: int = 400) -> str:
    """The doctor's "errors in the last 24 h" (Nov 22): the error events grouped by their words (numbers aside: the
    hourly "N shadow trades ... unresolved" alarm differs only in its counts), the commonest first, each the latest
    one's whole text (the Nov 22 doctor's cut it at 80 characters) and how many times. Keys and addresses are taken
    out (utils/scrub.py). Rows: (message, ts), oldest first."""
    import re

    from rich.markup import escape

    from .utils.scrub import scrub

    groups: dict[str, list] = {}
    for r in rows:
        msg = str(r["message"] or "")
        g = groups.setdefault(re.sub(r"\d[\d.,:]*", "N", msg), [0, msg])
        g[0] += 1
        g[1] = msg   # rows come oldest first: the latest one's text stands for the group
    if not groups:
        return "none"
    cells = []
    for n, msg in sorted(groups.values(), key=lambda g: -g[0])[:top]:
        text = scrub(msg)
        text = text if len(text) <= max_len else text[:max_len - 3] + "..."
        cells.append(f"{escape(text)} ({n})")
    more = len(groups) - top
    return "; ".join(cells) + (f"; and {more} other kind(s)" if more > 0 else "")


def doctor_checks(args: argparse.Namespace) -> list[tuple[str, bool | None, str]]:
    """Doctor's checks as (section, ok, text), ok None for a note: cmd_doctor prints them, `memebot today`
    (memebot/today.py) keeps the FIX lines and a few health numbers. Mechanics only (see the comments inside)."""
    import time as _time

    from .config import stale_settings
    from .utils.version import commits_behind, update_line

    out: list[tuple[str, bool | None, str]] = []
    section = "Settings"

    def line(ok: bool | None, text: str) -> None:
        out.append((section, ok, text))

    cfg_path = Path(args.config)
    line(cfg_path.exists() or None, f"config file: {cfg_path}" + ("" if cfg_path.exists() else " not found (defaults)"))
    cfg = load_config(args.config)
    line(True if cfg.mode == "paper" else None, f"mode: {cfg.mode}")
    raw = {}
    if cfg_path.exists():
        import yaml as _yaml

        raw = _yaml.safe_load(cfg_path.read_text(encoding="utf-8-sig")) or {}
    for warning in stale_settings(raw):
        line(None, warning)
    enabled = [n for n in ("boost", "migration", "momentum", "curve", "copytrade", "swing")
               if getattr(cfg.strategies, n).enabled]
    line(bool(enabled), "strategies on: " + (", ".join(enabled) or "none"))
    section = "Keys in .env (names only, never the values)"
    for key, needed, what in (("HELIUS_API_KEY", None, "holder data at BOOST triggers, faster RPC"),
                              ("PUMPPORTAL_API_KEY", None, "copy trading only"),
                              ("EMAIL_ADDRESS", None, "email reports"), ("EMAIL_APP_PASSWORD", None, "email reports"),
                              ("TELEGRAM_BOT_TOKEN", None, "phone control: memebot telegram-setup"),
                              ("MEMEBOT_TOTP_SECRET", None, "a code for /update, /sellall, /switch, /restart: "
                                                            "memebot totp-setup"),
                              ("JUPITER_API_KEY", None, "Jupiter prices and swaps after graduation"),
                              # FIX, not a note (Oct 22: a 36 h outage was only reported once it was over)
                              ("HEARTBEAT_URL", False, "healthchecks.io tells you if the PC or the bot goes silent: "
                                                       "the one alarm that works when the bot can't send anything")):
        present = bool(os.getenv(key))
        line(True if present else needed, f"{key}: {'set' if present else 'not set'} ({what})")
    if cfg.mode == "paper" and (os.getenv("MEMEBOT_WALLET_PRIVATE_KEY") or os.getenv("MEMEBOT_WALLET_KEYPAIR_PATH")):
        line(None, "a wallet key is set in .env, but paper mode never needs one: safer to remove it until live")
    section = "Telegram"
    for ok, text in telegram_checks(cfg):
        line(ok, text)
    public = PUBLIC_RPC_HOST in cfg.api.rpc_url
    line(None if public else True, "RPC: " + ("the free public one (no holder data at triggers)" if public
                                             else "private (holder data at triggers is recorded)"))
    section = "Journal"
    db = Path(args.db or cfg.storage.db_path)
    if not db.exists():
        line(None, f"no journal at {db} yet")
    else:
        from .portfolio.store import latest_backup

        bk = latest_backup(db)
        if cfg.storage.backup_keep <= 0:
            line(None, "nightly backups are off (storage.backup_keep: 0)")
        elif bk is None:
            line(None, "no backup of the journal yet (the bot makes one every night in data\\backups)")
        else:
            line(bk[1] < 50, f"newest backup: {bk[0].name}, {bk[1]:.0f} h old")
        if sys.platform == "win32":
            import subprocess

            try:
                task = subprocess.run(["schtasks", "/query", "/tn", "memebot"], capture_output=True, timeout=15)
                line(True if task.returncode == 0 else None,
                     "autostart: " + ("installed" if task.returncode == 0 else
                                      "not installed (Commands.txt section A: install-autostart.ps1)"))
            except (OSError, subprocess.SubprocessError):
                pass
        from .portfolio.store import Store
        from .strategy.boost import ShadowBook

        store = Store(db)
        size = store.size_mb()
        line(size < cfg.storage.warn_size_mb, f"{db}: {size:,.0f} MB")
        book, now = ShadowBook(cfg.strategies.boost, store), _time.time()
        if book.trades:
            last = max(t.ts for t in book.trades)
            line((now - last) < 2 * 3600, f"last BOOST trigger {(now - last) / 60:,.0f} min ago")
            overdue = [t for t in book.trades if not t.done and now - t.ts > 7 * 3600]   # never-bought ones are done
            from .strategy.boost import bot_would_buy

            # Nov 7: the ones the bot's look bought count in the certification as lost until they are scored
            looked = sum(1 for t in overdue if bot_would_buy(t, strict=True))
            # Nov 12: under a day old the chain rescue is still trying (3 tries, 6 h apart). Nov 22: the counts are kept
            # in the journal and the chain reads in the background (the rescue's own line below), so a growing
            # "older" count means the rescue is waiting (its allowance) or its reads fail
            young = sum(1 for t in overdue if now - t.ts < 86400)
            # Nov 29: how many of those look buys the chain rescue holds (queued, read and due again, or given up):
            # every one should be (the Nov 29 doctor: 74 look buys, none in its queue). Counts only
            from .data.shadow_rescue import KV_KEY as RESCUE_KEY

            try:
                held = set(((store.kv_get(RESCUE_KEY) or {}).get("coins") or {}))
            except Exception:
                held = set()
            with_rescue = sum(1 for t in overdue if t.mint in held and bot_would_buy(t, strict=True))
            line(not overdue, f"shadow trades waiting to be scored for 7+ hours: {len(overdue)}"
                 + (f" ({young} under a day old: still being tried; {len(overdue) - young} older)" if overdue else "")
                 + (f" ({looked} the bot's look bought: the certification counts those as lost until scored; "
                    f"{with_rescue} of them with the chain rescue)" if looked else ""))
            cover = book.tape_coverage_line(now)
            if cover:
                line(None, cover)
            # mechanics only: the owner sends this output to Claude while the registered tests are blind, and the
            # shadow summary (average, win rate) and the gate's reason are results (the Oct 26 runbook review)
            rec = book.recording_line(now)
            if rec:
                line(None, rec.strip())
            from .data.shadow_rescue import doctor_line as rescue_line

            if (rescue := rescue_line(store, now)) is not None:   # Nov 22: the chain rescue's counts and credits
                line(*rescue)
            if cfg.mode == "live":   # real money needs to know; paper buys whatever the gate says
                on, why = book.gate(now)
                line(None, f"BOOST trading is {'ON' if on else 'OFF'}: {why}")
        from .strategy.boost import FILL_MODEL
        from .strategy.certify import policy_fingerprint
        from .strategy.ledger_check import journal_checks

        for ok, text in journal_checks(store, cfg, now, policy_fingerprint(cfg, FILL_MODEL)):   # mechanics only
            line(ok, text)
        if cfg.strategies.boost.enabled:
            from .strategy.buyback_watch import doctor_lines

            for ok, text in doctor_lines(store, now):   # pump.fun's buyback on-chain and its switch
                line(ok, text)
            from .strategy.crowd_watch import doctor_lines as crowd_lines

            for ok, text in crowd_lines(store, now):   # who else sells into the buyback (mechanism only, Nov 7)
                line(ok, text)
            from .strategy.pump_channel_watch import doctor_lines as channel_lines

            for ok, text in channel_lines(store, now):   # pump.fun's developer channel: the newest post (Nov 8)
                line(ok, text)
        from .strategy.paper_tests import doctor_lines as paper_test_lines

        for ok, text in paper_test_lines(store, cfg, now):   # the registered paper tests (Nov 15): counts only
            line(ok, text)
        from .strategy.sd300 import doctor_lines as sd300_lines

        for ok, text in sd300_lines(store, cfg, now):   # paper test SD300 (Nov 21): counts and its credits only
            line(ok, text)
        from .strategy.recorders import doctor_line as recorders_line

        if (rec_line := recorders_line(store, cfg, now)) is not None:   # the report-only recorders: counts only
            line(*rec_line)
        from .utils.usage import doctor_lines as usage_lines

        for ok, text in usage_lines(store, cfg.api, now):   # the month's RPC credits against the budget (Oct 26)
            line(ok, text)
        from .utils.usage import answer_lines

        for ok, text in answer_lines(store, now):   # Nov 22: the last 24 h's answers by client and status, the loop
            line(ok, text)
        errors = store.query("SELECT message, ts FROM events WHERE kind='error' AND ts >= ? ORDER BY ts",
                             (now - 86400,))
        line(not errors, "errors in the last 24 h: " + error_summary(errors))
        rec = store.kv_get("reconcile")   # live only: the engine's last wallet-vs-positions check
        if rec:
            orphans = sorted((rec.get("orphans") or {}).items(), key=lambda kv: -kv[1])
            age = (now - float(rec.get("ts") or now)) / 60
            line(None if orphans else True, f"wallet tokens without a position ({age:,.0f} min ago): " + (
                ", ".join(f"{m} ~{v:.4f} SOL" for m, v in orphans[:5]) if orphans else "none"))
        from rich.markup import escape

        from .risk.stage import doctor_line

        # the first live stage's pause rules (a live pause holds new buys until `memebot reset-kill-switch`)
        if (st := doctor_line(store, now, store.kv_get("risk_state") or {},
                              (store.kv_get("mode") or cfg.mode) != "live")) is not None:
            line(st[0], escape(st[1]))
        from .portfolio.books_check import doctor_line as books_line

        if (books := books_line(store, now, cfg)) is not None:   # live: the books against the wallet (Oct 26, r4)
            line(*books)
    section = "Updates"
    behind = commits_behind()
    # Nov 29: the commit this checkout runs (short hash, its date), so "up to date" says which code answered
    try:
        from .utils.version import installed_commit

        inst = installed_commit()
    except Exception:
        inst = None
    text = update_line(behind) or ("up to date" if behind == 0 else "couldn't check (no git or no network)")
    if inst:
        text += f" ({inst})" if behind == 0 else f" (installed: {inst})"
    line(None if behind is None else not behind, text)
    return out


def cmd_doctor(args: argparse.Namespace) -> int:
    """One screen of health checks: settings, keys, RPC, journal, BOOST, errors, updates (Ideas #146)."""
    ok_all, shown = True, None
    for section, ok, text in doctor_checks(args):
        if section != shown:
            console.print(f"[bold]{section}[/]")
            shown = section
        mark = "[green]OK  [/]" if ok else ("[yellow]NOTE[/]" if ok is None else "[red]FIX [/]")
        ok_all = ok_all and ok is not False
        console.print(f"{mark} {text}", highlight=False)
    if args.net:
        console.print("[bold]Network[/]")
        cmd_net_check(args)
    else:
        console.print("[dim](add --net to also test every service the bot uses)[/]")
    return 0 if ok_all else 1


def cmd_today(args: argparse.Namespace) -> int:
    """One screen for the owner (Nov 8, memebot/today.py): actions with their commands, FIX lines, the tests'
    calendar, health. Mechanism only."""
    from .today import today_text

    console.print(today_text(args.config, getattr(args, "db", None)), highlight=False, markup=False, soft_wrap=True)
    return 0


def cmd_verdicts(args: argparse.Namespace) -> int:
    """Nov 16: the certification's and the warning's verdicts alone, as one JSON line (memebot/today.py
    verdict_words). The bot runs it in a separate process every few hours for /today and its one message."""
    import json
    import time as _time

    from .config import load_config
    from .today import verdict_words

    cfg = load_config(args.config)
    db = getattr(args, "db", None) or cfg.storage.db_path
    print(json.dumps(verdict_words(cfg, db, _time.time())))
    return 0


def cmd_paper_test(args: argparse.Namespace) -> int:
    """`memebot l99` (Nov 15; research/PAPER_TESTS_NOV15.md): a registered paper test's mechanism
    (counts and timings, no result) until its read is due, then its one verdict (research/paper_test_read.py, the
    read-once registry)."""
    import sys

    research = str(Path(__file__).resolve().parents[1] / "research")
    if research not in sys.path:
        sys.path.insert(0, research)
    import paper_test_read

    argv = [args.test, "--config", args.config] + (["--db", args.db] if getattr(args, "db", None) else [])
    return paper_test_read.main(argv)


def cmd_sd300(args: argparse.Namespace) -> int:
    """`memebot sd300` (Nov 21; research/PAPER_TEST_SD300_NOV21.md): the paper test's mechanism (counts and timings,
    no result) until its read is due, then its one verdict (research/sd300_read.py, the read-once registry)."""
    import sys

    research = str(Path(__file__).resolve().parents[1] / "research")
    if research not in sys.path:
        sys.path.insert(0, research)
    import sd300_read

    return sd300_read.main(["--config", args.config] + (["--db", args.db] if getattr(args, "db", None) else []))


def cmd_feature_report(args: argparse.Namespace) -> int:
    """Which recorded trigger features separate good BOOST shadow trades from bad (Ideas #172)?"""
    from .portfolio.store import Store
    from .strategy.boost import ShadowBook, feature_report

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    for line in feature_report(ShadowBook(cfg.strategies.boost, Store(path)).all_trades(), args.min):
        console.print(line, highlight=False)
    return 0


def cmd_graduation_model(args: argparse.Namespace) -> int:
    """Can the recorded trigger features predict which BOOST triggers graduate? (Ideas #80/#153)"""
    from .analysis.grad_model import graduation_model_report
    from .portfolio.store import Store
    from .strategy.boost import ShadowBook

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    for line in graduation_model_report(ShadowBook(cfg.strategies.boost, Store(path)).all_trades(), args.min):
        console.print(line, highlight=False)
    return 0


def cmd_export_shadow(args: argparse.Namespace) -> int:
    from .portfolio.store import Store
    from .strategy.boost import ShadowBook

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    out = getattr(args, "out_flag", None) or args.out
    n = ShadowBook(cfg.strategies.boost, Store(path)).export_csv(out)
    console.print(f"wrote {n} shadow trades to {out}")
    return 0


def cmd_export_graduates(args: argparse.Namespace) -> int:
    """Every graduation the bot kept, with its 24 h follow-up (memebot/strategy/followup.py) and whether the BOOST
    rule watched the coin (it's in the shadow book), to a CSV (Oct 22). The rule's own coins from Oct 17 (the
    registered tests' windows) have their prices left blank unless --unmasked (the twelfth review, Oct 26: x5m is the
    300 s sale's level, which the report hides until each test reads)."""
    import csv
    import json
    from datetime import datetime, timezone

    from .portfolio.store import Store
    from .strategy.followup import CHECKPOINTS

    cfg = load_config(args.config)
    path = args.db or cfg.storage.db_path
    if not Path(path).exists():
        console.print(f"[yellow]no journal at {path} yet[/]")
        return 1
    store = Store(path)
    ours = {r["mint"] for r in store.conn.execute("SELECT mint FROM shadow_trades")}
    keys = ["v"] + [k for k, _ in CHECKPOINTS] + ["max_x", "max_at_min", "min_x", "last_min", "minutes"]
    blind_from = datetime(2026, 10, 17, tzinfo=timezone.utc).timestamp()
    n = masked = 0
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["mint", "graduated_utc", "pool", "rule_watched", "followed"] + keys + ["c15"])
        for r in store.conn.execute("SELECT mint, ts, data FROM graduates ORDER BY ts"):
            d = json.loads(r["data"])
            a = d.get("after24") or {}
            hide = bool(a) and r["mint"] in ours and r["ts"] >= blind_from and not args.unmasked
            masked += hide
            vals = [a.get(k, "") for k in keys] + [" ".join("" if x is None else str(x) for x in a.get("c15", []))]
            if hide:
                vals = [a.get("v", "")] + [""] * (len(vals) - 1)
            w.writerow([r["mint"], datetime.fromtimestamp(r["ts"], tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                        d.get("pool", ""), r["mint"] in ours, bool(a)] + vals)
            n += 1
    console.print(f"wrote {n} graduations to {args.out}"
                  + (f"; the prices of {masked} the rule watched from Oct 17 are left blank (the registered tests' "
                     f"windows; --unmasked shows them: log the look in research/EXPOSURE_LOG.md)" if masked else ""))
    return 0


def cmd_reconcile(args: argparse.Namespace) -> int:
    """The books against the wallet (live): the last checks, or the owner accepting a difference as their own."""
    from .portfolio.books_check import reconcile_command

    return reconcile_command(load_config(args.config), args, console)


def cmd_resume_strategy(args: argparse.Namespace) -> int:
    from .portfolio.store import Store

    cfg = load_config(args.config)
    store = Store(cfg.storage.db_path)
    paused = store.kv_get("paused_strategies") or {}
    if paused.pop(args.strategy, None) is None:
        console.print(f"strategy {args.strategy} is not paused")
        return 1
    store.kv_set("paused_strategies", paused)
    store.event("strategy_resumed", args.strategy)
    console.print(f"[green]{args.strategy} resumed[/] (restart the bot if it is running)")
    return 0


def cmd_reset_kill_switch(args: argparse.Namespace) -> int:
    import time as _time

    from .portfolio.store import Store

    cfg = load_config(args.config)
    store = Store(cfg.storage.db_path)
    rs = store.kv_get("risk_state") or {}
    cleared = []
    if rs.get("kill_switch"):
        cleared.append(f"kill switch ({rs.get('kill_reason')})")
    if rs.get("halted_until_day"):
        cleared.append(f"{rs.get('halt_reason') or 'daily loss limit'} (was paused until {rs['halted_until_day']} UTC)")
    now = _time.time()
    if rs.get("stage_pause"):   # the live stage's rules (risk/stage.py): their evidence starts again from now
        cleared.append(f"live stage rule ({rs['stage_pause'].get('rule')}: {rs['stage_pause'].get('why')})")
        rs["stage_since"] = now
    rs.update({"kill_switch": False, "kill_reason": None, "peak_equity": 0.0, "halted_until_day": None,
               "halt_reason": None, "limit_days": [], "day": "",   # today's loss counts from the restart
               "stage_pause": None})
    store.kv_set("risk_state", rs)
    store.kv_set("kill_switch_reset_at", now)  # a running bot picks this up within a minute
    store.event("kill_switch_reset", "manually reset: " + (", ".join(cleared) or "nothing was on"))
    if cleared:
        from rich.markup import escape

        # escaped: a stage rule's reason can quote an error's [brackets]
        console.print("[green]Cleared:[/] " + escape("; ".join(cleared)) + ". Drawdown and today's loss are measured "
                      "from now. A running bot picks this up within a minute.")
    else:
        console.print("Nothing was paused (no kill switch, no daily loss limit). `memebot status` shows the "
                      "current state.")
    if rs.get("stage_since") == now:
        console.print("The live stage's rules now read only the orders from here on. Its protocol: keep the written "
                      "diagnosis of the pause with the journal (research/STATUS.md section 3).")
    if store.kv_get("manual_pause"):
        console.print("[yellow]New trades are also paused by hand (Telegram /pause): send /resume to undo.[/]")
    return 0


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser(prog="memebot", description="Risk-first Solana memecoin trading bot")
    p.add_argument("--config", default="config.yaml")
    sub = p.add_subparsers(dest="cmd", required=True)

    ini = sub.add_parser("init", help="create config.yaml and .env")
    ini.add_argument("--bankroll", type=float, default=None,
                     help="your trading bankroll in SOL; tunes position sizes and fees for it (e.g. 0.8)")
    ini.set_defaults(fn=cmd_init)

    c = sub.add_parser("check", help="safety + score report for one token")
    c.add_argument("mint")
    c.add_argument("--size", type=float, default=0.25, help="position size (SOL) for the cost estimate")
    c.set_defaults(fn=cmd_check)

    r = sub.add_parser("run", help="start the bot")
    r.add_argument("--paper", action="store_true", help="force paper mode regardless of config")
    r.add_argument("--log-level", default="INFO")
    r.set_defaults(fn=cmd_run)

    sub.add_parser("test-email", help="send a test email using EMAIL_ADDRESS / EMAIL_APP_PASSWORD from .env") \
        .set_defaults(fn=cmd_test_email)
    lc = sub.add_parser("live-check", help="the go-live checklist computed from the journal: GO or NOT YET, "
                                           "with each reason")
    lc.add_argument("--db", default=None)
    lc.add_argument("--days", type=float, default=14.0, help="judge the last N days (default 14)")
    lc.add_argument("--swap", action="store_true", help="also dry-run the swap route on live coins (swap-check; "
                                                         "needs the internet and JUPITER_API_KEY)")
    lc.set_defaults(fn=cmd_live_check)
    sz = sub.add_parser("size-check", help="real-money trade size vs the kill switch, from our own shadow trades")
    sz.add_argument("--db", default=None)
    sz.add_argument("--days", type=float, default=30.0, help="shadow trades from the last N days (default 30)")
    sz.add_argument("--per-month", type=int, default=None, help="trades a month (default: the recorded pace)")
    sz.set_defaults(fn=cmd_size_check)
    st = sub.add_parser("set", help="change settings in config.yaml, e.g. memebot set execution.router=build")
    st.add_argument("pairs", nargs="+", metavar="key=value", help="dotted setting name = new value")
    st.set_defaults(fn=cmd_set)
    ca = sub.add_parser("cold-address", help="show, set or clear the cold sweep's address (at the PC only; "
                                             "research/COLD_SWEEP_OCT26.md)")
    ca.add_argument("action", nargs="?", choices=["show", "set", "clear"], default="show")
    ca.add_argument("address", nargs="?", default=None, help="the cold wallet's public address (set)")
    ca.set_defaults(fn=cmd_cold_address)
    sw = sub.add_parser("sandwich-check", help="were our real buys and sales sandwiched by MEV bots? (live only)")
    sw.add_argument("--db", default=None)
    sw.add_argument("--days", type=float, default=14.0, help="real fills from the last N days (default 14)")
    sw.set_defaults(fn=cmd_sandwich_check)
    sh = sub.add_parser("share", help="report + doctor in one text file to send Claude (no emails, keys or "
                                      "addresses)")
    sh.add_argument("--db", default=None)
    sh.add_argument("--since", default=None, help="only paper trades opened on or after this UTC date")
    sh.add_argument("--net", action="store_true", help="also test every service (slower)")
    sh.add_argument("--out", default=None, help="file to write (default: memebot_share_<date>.txt)")
    sh.set_defaults(fn=cmd_share)
    tx = sub.add_parser("tax-export", help="the year's real trades as a Canadian tax ledger in CAD, plus a Koinly "
                                            "CSV, for an accountant (general information, not tax advice)")
    tx.add_argument("--db", default=None)
    tx.add_argument("--year", type=int, default=None, help="calendar year in --tz (default: this year)")
    tx.add_argument("--out", default=None, help="the ledger's .csv file (Koinly and summary files beside it), or a "
                                                "folder (default: tax_<year>)")
    tx.add_argument("--method", choices=["business", "capital"], default="business",
                    help="business: inventory, all of the profit is income (likely for a bot); capital: gains, half "
                         "taxable, superficial losses denied (default business)")
    tx.add_argument("--inventory", choices=["lcm", "fmv"], default="lcm",
                    help="business: value year-end holdings at the lower of cost and market (lcm) or at market")
    tx.add_argument("--rates", choices=["coinbase", "fill"], default="coinbase",
                    help="SOL/USD from Coinbase's hourly candles, or the bot's own price at each fill; either x the "
                         "Bank of Canada's USD/CAD")
    tx.add_argument("--sol-cost", type=float, default=None,
                    help="CAD a SOL for SOL the journal didn't see arrive (your deposits; default: market value)")
    tx.add_argument("--tz", default="local", help="the time zone of your tax year: local (default), UTC or a name "
                                                  "like America/Toronto")
    tx.add_argument("--include-paper", action="store_true", help="add paper trades, marked as paper (a dry run)")
    tx.add_argument("--offline", action="store_true", help="don't fetch rates; use the cached ones")
    tx.set_defaults(fn=cmd_tax_export)
    tg = sub.add_parser("telegram-setup", help="connect the bot to your Telegram: checks the token, finds your chat "
                                               "id, writes .env and config.yaml, sends a test message")
    tg.add_argument("--token", help="the BotFather token (default: TELEGRAM_BOT_TOKEN in .env, else asks)")
    tg.add_argument("--chat-id", help="skip the wait and use this chat id")
    tg.add_argument("--allow-update", action="store_true",
                    help="also allow /update <hash> (install a listed version + restart)")
    tg.add_argument("--env", default=".env", help="the .env file to write (default: .env)")
    tg.add_argument("--wait", type=float, default=180.0, help="seconds to wait for your message (default 180)")
    tg.set_defaults(fn=cmd_telegram_setup)
    tt = sub.add_parser("totp-setup", help="a second factor for Telegram: /update, /sellall, /switch and /restart "
                                           "then need your authenticator app's 6-digit code")
    tt.add_argument("--disable", action="store_true", help="remove the code (the commands no longer ask for it)")
    tt.add_argument("--env", default=".env", help="the .env file to write (default: .env)")
    tt.set_defaults(fn=cmd_totp_setup)

    sv = sub.add_parser("supervise", help="run the bot and restart it automatically if it crashes or freezes")
    sv.add_argument("--paper", action="store_true", help="force paper mode regardless of config")
    sv.add_argument("--log-level", default="INFO")
    sv.set_defaults(fn=cmd_supervise)
    rt = sub.add_parser("restart", help="restart a bot running under `memebot supervise` (e.g. after an update)")
    rt.add_argument("--reason", help="noted in the log and the 'started' message")
    rt.set_defaults(fn=cmd_restart)
    up = sub.add_parser("update", help="list a new version of the bot, install exactly it once you type yes, restart "
                                       "(scripts\\windows\\update-memebot.bat runs this)")
    up.set_defaults(fn=cmd_update)

    s = sub.add_parser("simulate", help="run on a synthetic market (offline)")
    s.add_argument("--hours", type=float, default=24)
    s.add_argument("--seed", type=int, default=7)
    s.add_argument("--runs", type=int, default=1)
    s.add_argument("--db", default=None, help="write the simulated journal to this sqlite file")
    s.add_argument("--models", default=None, help="directory of trained models to use (see memebot train)")
    s.set_defaults(fn=cmd_simulate)

    fh = sub.add_parser("fetch-history", help="download real candles for backtesting (GeckoTerminal)")
    fh.add_argument("--source", choices=["new_pools", "trending_pools"], default="new_pools")
    fh.add_argument("--pages", type=int, default=3)
    fh.add_argument("--out", default="data/history")
    fh.add_argument("--refresh", action="store_true", help="re-download candles for pools already saved")
    fh.add_argument("--min-age-hours", type=float, default=0.0)
    fh.set_defaults(fn=cmd_fetch_history)

    bt = sub.add_parser("backtest", help="replay real candles through entry rules + exits")
    bt.add_argument("--dir", default="data/history")
    bt.add_argument("--size", type=float, default=0.25)
    bt.add_argument("--strategy", default="migration", help="whose exit settings to use")
    bt.add_argument("--min-change-5m", type=float, default=3.0)
    bt.add_argument("--min-volume-accel", type=float, default=1.5)
    bt.add_argument("--confirmations", type=int, default=2)
    bt.add_argument("--rule", choices=["momentum", "base", "migration", "flush", "survivor", "macd"],
                    default="momentum",
                    help="momentum breakout (default), base-then-breakout, post-graduation entry, flush reversal, "
                         "survivor, or the viral MACD strategy")
    bt.add_argument("--compare", action="store_true", help="run every rule against random entries in one table")
    bt.add_argument("--min-minutes", type=float, default=7.0, help="migration rule: earliest entry after graduation")
    bt.add_argument("--front-run-walls", action="store_true", help="take profits just below crowd walls")
    bt.add_argument("--sol-price", type=float, default=117.0, help="SOL price in USD for costs and walls")
    bt.set_defaults(fn=cmd_backtest)

    mc = sub.add_parser("migration-curve", help="what price does in the first 20 min after graduations")
    mc.add_argument("--db", default=None)
    mc.set_defaults(fn=cmd_migration_curve)

    tr = sub.add_parser("train", help="train the rug/pump models on the bot's own labeled journal")
    tr.add_argument("--label", choices=["rug", "pump", "all"], default="all")
    tr.add_argument("--db", default=None)
    tr.add_argument("--min-samples", type=int, default=None)
    tr.set_defaults(fn=cmd_train)

    ir = sub.add_parser("import-redpump", help="train the launch graduation model on the RED-PUMP-2026 dataset")
    ir.add_argument("--launches", required=True, help="launches.jsonl(.gz) from the Zenodo deposit")
    ir.add_argument("--outcomes", default=None, help="outcomes.csv(.gz) if outcomes are in a separate file")
    ir.add_argument("--map", action="append", help="field mapping, e.g. --map ts=launch_time")
    ir.add_argument("--limit", type=int, default=None)
    ir.set_defaults(fn=cmd_import_redpump)

    rv = sub.add_parser("review", help="ask Claude to review recent trading (writes reports/review-DATE.md)")
    rv.add_argument("--hours", type=float, default=24.0)
    rv.add_argument("--dry-run", action="store_true", help="save the context that would be sent, don't call the API")
    rv.set_defaults(fn=cmd_review)

    rp = sub.add_parser("report", help="performance stats from the journal")
    rp.add_argument("--db", default=None)
    rp.add_argument("--since", default=None, help="only paper trades opened on or after this UTC date (2026-10-03)")
    rp.add_argument("--attempt-days", type=float, default=7.0,
                    help="the order attempts summary (decision -> landing, refusals by reason) covers this many days")
    rp.set_defaults(fn=cmd_report)

    w = sub.add_parser("wallet", help="create or inspect the trading wallet")
    w.add_argument("action", choices=["new", "show", "reclaim"],
                   help="reclaim = close empty token accounts to get their ~0.002 SOL deposits back")
    w.add_argument("--path", default="wallet.keypair.json")
    w.add_argument("--yes", action="store_true", help="reclaim: actually send the transactions")
    w.add_argument("--burn", action="append", metavar="MINT",
                   help="reclaim: also burn this (worthless) token's leftovers and close its account")
    w.set_defaults(fn=cmd_wallet)

    sub.add_parser("status", help="equity, today's PnL, halts and open positions").set_defaults(fn=cmd_status)
    sc = sub.add_parser("swap-check", help="dry-run the fee-free swap route (router: build) on live coins; "
                        "nothing is signed or sent")
    sc.add_argument("--mint", action="append",
                    help="coin to test (repeatable); default: one on the curve, one graduated")
    sc.add_argument("--sol", type=float, default=0.02, help="size of the test buy in SOL")
    sc.set_defaults(fn=cmd_swap_check)
    fi = sub.add_parser("find-insiders", help="score the wallets in coins' opening minutes (who buys first, "
                                              "who dumps on followers)")
    fi.add_argument("--coins", type=int, default=40, help="how many coins to scan")
    fi.add_argument("--window", type=float, default=120.0, help="seconds after launch to look at")
    fi.add_argument("--early", type=float, default=20.0, help="a buy this soon after launch counts as early")
    fi.add_argument("--min-coins", type=int, default=3, help="early buys needed before a wallet gets a label")
    fi.add_argument("--top", type=int, default=10)
    fi.add_argument("--rate", type=float, default=1.0, help="requests per second to pump.fun")
    fi.set_defaults(fn=cmd_find_insiders)
    sub.add_parser("net-check", help="test whether every service the bot uses is reachable (web filters, VPNs)"
                   ).set_defaults(fn=cmd_net_check)
    cs = sub.add_parser("chain-scan", help="find BOOST's coins on-chain for a few minutes, next to pump.fun's board "
                        "(the test of strategies.boost.scan_source)")
    cs.add_argument("--minutes", type=float, default=10.0)
    cs.set_defaults(fn=cmd_chain_scan)
    ex = sub.add_parser("export-shadow", help="write every BOOST shadow trade (with trigger features) to a CSV")
    ex.add_argument("out", nargs="?", default="boost_shadow.csv")
    ex.add_argument("--out", dest="out_flag", help="same as giving the file name directly")
    ex.add_argument("--db", help="journal path (default: storage.db_path)")
    ex.set_defaults(fn=cmd_export_shadow)
    eg = sub.add_parser("export-graduates", help="write every graduation the bot kept, with its next 24 h, to a CSV")
    eg.add_argument("out", nargs="?", default="graduates.csv")
    eg.add_argument("--db", help="journal path (default: storage.db_path)")
    eg.add_argument("--unmasked", action="store_true",
                    help="also the prices of the rule's coins from Oct 17 (inside the registered tests' windows)")
    eg.set_defaults(fn=cmd_export_graduates)
    bb = sub.add_parser("backtest-boost", help="replay the recorded BOOST triggers under other rules and compare")
    bb.add_argument("--variant", help="use one of strategies.boost.shadow_variants by name")
    bb.add_argument("--old-rules", action="store_true",
                    help="compare with the rules before Sept 28 (entry 60%%, -30%% stop, sell 180 s after graduation)")
    bb.add_argument("--entry-frac", type=float,
                    help="enter when the price first reaches this share of graduation, e.g. 0.8 (0.85 = current)")
    bb.add_argument("--max-climb", type=float, help="only coins that climbed from 60%% to the trigger within N minutes")
    bb.add_argument("--stop", type=float, help="stop-loss, %% below the entry (current: exit_overrides.boost)")
    bb.add_argument("--split-stop", help="half the position at the first %%, half at the second, e.g. 20,35")
    bb.add_argument("--exit-after", type=float, help="sell this many seconds after graduation")
    bb.add_argument("--curve-stop-min", type=float, help="give up on a coin still on the curve after N minutes")
    bb.add_argument("--take", type=float, help="sell early once up this %% after graduation")
    bb.add_argument("--take-after", type=float, default=120.0, help="...from this many seconds after graduation")
    bb.add_argument("--confirm", type=float, help="buy a minute later, only if still at this %% of the trigger")
    bb.add_argument("--max-below-peak", type=float, help="only triggers within this %% of the coin's high")
    bb.add_argument("--min-frac", type=float, help="only triggers at this share of graduation or higher (e.g. 0.65)")
    bb.add_argument("--skip-hours", help="no trades triggered in these UTC hours, e.g. 0,1,2")
    bb.add_argument("--min", action="append", metavar="FEATURE=VALUE",
                    help="only triggers with this recorded feature at least VALUE (see export-shadow), repeatable")
    bb.add_argument("--max", action="append", metavar="FEATURE=VALUE", help="...at most VALUE, repeatable")
    bb.add_argument("--bar", type=float, help="shadow switch bar, %% (default: strategies.boost.shadow_min_avg_pct)")
    bb.add_argument("--window", type=float, help="shadow switch window, hours")
    bb.add_argument("--min-trades", type=int, help="shadow switch minimum trades")
    bb.add_argument("--days", type=float, help="only the last N days")
    bb.add_argument("--fetch", action="store_true", help="download candles the journal doesn't have yet")
    bb.add_argument("--db", help="journal path (default: storage.db_path)")
    bb.set_defaults(fn=cmd_backtest_boost)
    fr = sub.add_parser("feature-report", help="which trigger features (holders, curve trades, creator, ...) "
                                               "separate good BOOST shadow trades from bad")
    fr.add_argument("--db", help="journal path (default: storage.db_path)")
    fr.add_argument("--min", type=int, default=60, help="closed shadow trades needed")
    fr.set_defaults(fn=cmd_feature_report)
    gm = sub.add_parser("graduation-model", help="can the recorded trigger features predict which BOOST "
                                                 "triggers graduate? (trained on one half, tested on the other)")
    gm.add_argument("--db", help="journal path (default: storage.db_path)")
    gm.add_argument("--min", type=int, default=100, help="closed shadow trades needed")
    gm.set_defaults(fn=cmd_graduation_model)
    nj = sub.add_parser("new-journal", help="start a fresh paper journal and keep the old one")
    nj.add_argument("--name", help="a word to put in the old journal's file name, e.g. before-fix")
    nj.set_defaults(fn=cmd_new_journal)
    cp = sub.add_parser("capacity", help="how much money BOOST can put to work, and the money manager's target")
    cp.set_defaults(fn=cmd_capacity)
    pt = sub.add_parser("paper-topup", help="refill the paper bankroll, keeping the journal and the shadow book "
                                            "(a running bot applies it within a minute)")
    pt.add_argument("--to", type=float, help="paper cash afterwards in SOL (default: risk.starting_balance_sol)")
    pt.set_defaults(fn=cmd_paper_topup)
    db_ = sub.add_parser("dashboard", help="a read-only web page that shows the bot trading (open coins, trades, "
                                           "the numbers that decide)")
    db_.add_argument("--port", type=int, default=8787)
    db_.add_argument("--lan", action="store_true", help="also reachable from other devices on this network (a phone "
                                                        "on the same Wi-Fi, or over Tailscale)")
    db_.add_argument("--host", default=None, help="the address to listen on (default 127.0.0.1; --lan: 0.0.0.0); "
                                                  "beyond 127.0.0.1 the page needs the key in the link it prints")
    db_.add_argument("--db", default=None, help="journal path (default: storage.db_path)")
    db_.add_argument("--demo", action="store_true", help="made-up data in a throwaway journal, to see the page")
    db_.add_argument("--no-browser", action="store_true", help="don't open the page in the browser")
    db_.set_defaults(fn=cmd_dashboard)
    dr = sub.add_parser("doctor", help="one screen of health checks: settings, keys, RPC, journal, BOOST, updates")
    dr.add_argument("--db", help="journal path (default: storage.db_path)")
    dr.add_argument("--net", action="store_true", help="also test every service the bot uses")
    dr.set_defaults(fn=cmd_doctor)
    td = sub.add_parser("today", help="one screen (15 lines): what to do today with its command, doctor's FIX "
                                      "lines, which test reads next, the bot's health; no results")
    td.add_argument("--db", help="journal path (default: storage.db_path)")
    td.set_defaults(fn=cmd_today)
    vd = sub.add_parser("verdicts", help="the certification's and the warning's verdicts alone, as JSON (the bot "
                                         "runs it; no score or result)")
    vd.add_argument("--db", help="journal path (default: storage.db_path)")
    vd.set_defaults(fn=cmd_verdicts)
    for name, what in (("l99", "the late-curve rule on the 5-s look"),):
        tp = sub.add_parser(name, help=f"paper test {name.upper()} ({what}): mechanism only until its read is due, "
                                       f"then its one verdict")
        tp.add_argument("--db", help="journal path (default: storage.db_path)")
        tp.set_defaults(fn=cmd_paper_test, test=name)
    sdp = sub.add_parser("sd300", help="paper test SD300 (the sudden-death filter, a flag on BOOST's buys): mechanism "
                                       "only until its read is due, then its one verdict")
    sdp.add_argument("--db", help="journal path (default: storage.db_path)")
    sdp.set_defaults(fn=cmd_sd300)
    rc = sub.add_parser("reconcile", help="live: the books against the wallet (drift, tokens, vault); accept a "
                                          "deposit, withdrawal or airdrop as yours")
    rc.add_argument("action", nargs="?", choices=["show", "accept", "rebase"], default="show",
                    help="accept: the last check's unexplained difference (or --sol/--usdc/--mint) is your own; "
                         "rebase: measure from the wallet as it is at the next check")
    rc.add_argument("--sol", type=float, help="accept: SOL you deposited (+) or withdrew (-)")
    rc.add_argument("--usdc", type=float, help="accept: the vault's stablecoin you added (+) or moved out (-)")
    rc.add_argument("--mint", action="append", help="accept: a token in the wallet that isn't the bot's (repeatable)")
    rc.add_argument("--note", help="what it was, kept with it")
    rc.add_argument("--db", help="journal path (default: storage.db_path)")
    rc.set_defaults(fn=cmd_reconcile)
    rs = sub.add_parser("resume-strategy", help="un-pause a strategy that was auto-paused")
    rs.add_argument("strategy")
    rs.set_defaults(fn=cmd_resume_strategy)
    sub.add_parser("reset-kill-switch", help="clear the kill switch, the daily loss limit pause and a live stage "
                                             "rule's pause").set_defaults(fn=cmd_reset_kill_switch)
    sub.add_parser("resume-trading", help="same as reset-kill-switch").set_defaults(fn=cmd_reset_kill_switch)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
