# memebot

A risk-first Solana memecoin trading bot. It watches new and trending tokens, rejects scams with
hard safety filters, scores what's left, enters only when the expected move beats trading costs,
and manages every position with automatic exits and account-level circuit breakers.

> ⚠️ **Read this before anything else.** Most memecoins go to zero, often within an hour. A bot
> doesn't change that. It applies rules faster and more consistently than a person can. **The bot
> starts in paper-trading mode (fake money, real market data).** Stay there until the journal shows a
> profit over hundreds of trades. Only use money you can afford to lose, from a fresh wallet that
> holds nothing else. Nothing here is financial advice.

See **[RESEARCH.md](RESEARCH.md)** for the market research behind the design,
**[STRATEGY_RESEARCH.md](STRATEGY_RESEARCH.md)** for what the 2026 evidence says about entries, exits,
filters and sizing, and **[Ideas.txt](Ideas.txt)** for rated ideas that aren't built yet.

---

## How it works

```
 discovery                safety (hard filters)          scoring (0-100)
 ─────────                ─────────────────────          ───────────────
 PumpPortal: new tokens,  mint/freeze authority revoked  momentum, volume acceleration,
   graduations            no Token-2022 traps            buy pressure, organic activity,
 DexScreener: profiles,   holder concentration           liquidity, holder distribution,
   boosts                 RugCheck + Jupiter audit        socials, trade-flow quality
 Jupiter: trending,       serial launchers, dev dumps     minus safety risk points
   top organic            honeypot test-sell
        │                        │ fail = never buy                │
        └──────────► watchlist ──┴──────────────────────► strategies ─► risk manager ─► executor
                    (re-checked                            migration     size, limits,   paper or live
                     every 20s)                            momentum      cost vs edge,   (Jupiter / PumpPortal,
                                                           curve (off)   circuit         signed locally)
                                                           copytrade     breakers
                                                           (off)                             │
                         exits: stop loss · take-profit ladder · trailing stop · time stop ◄─┘
                                emergency (liquidity pulled, crash, creator selling)
                         journal: every token, decision, trade → SQLite (data/memebot.db)
```

### The four strategies

| Strategy | What it trades | Default | Risk |
|---|---|---|---|
| `momentum` | Tokens 2h+ old, $300k–$60M market cap, trending up with accelerating volume | ON | Lowest |
| `migration` | pump.fun tokens that just graduated, after the post-graduation dump settles | ON | Medium |
| `curve` | Tokens still on the bonding curve with strong organic buying | OFF | High |
| `copytrade` | Tokens bought by several of *your* tracked wallets in a short window | OFF | Medium–High |

### Protections that are always on
- **Safety filters** cannot be overridden by a high score.
- **Signal confirmation**: a signal must repeat on consecutive checks before the bot buys, which filters out one-tick fake pumps.
- **Cost check**: the bot skips trades where fees, tips and price impact eat the expected profit. Small trades are expensive on Solana.
- **Position sizing** by risk: by default a stop-loss hit costs about 1.5% of the account.
- **Daily loss limit** (8%): new trades pause until the next UTC day.
- **Kill switch** (25% drawdown): everything stops until you run `memebot reset-kill-switch`.
- **Loss-streak cooldown**, token re-entry cooldown, and a permanent blacklist after an emergency exit.
- **Strategy auto-pause**: a strategy whose last 25 trades have a profit factor below 0.8 stops trading and alerts you.
- **Round-trip check**: right before every buy, the bot quotes buying at the real position size and then selling what it would receive. It skips the token if the round trip loses more than 12% (honeypot, thin pool or hidden tax).
- **Manipulation tells**: FDV more than 60× liquidity is rejected as fragile. Big moves on very few buys (thin-pool inflation), volume spikes with low organic activity (wash trading), and X links pointing at someone else's tweet ("tweet-riding") all cost score.
- **Live trading needs two switches**: `mode: live` in the config *and* `MEMEBOT_I_UNDERSTAND_THE_RISKS=yes` in `.env`.

### Learning features
- **Outcome tracker**: every token the bot evaluates is saved with its features, then followed for 4 hours
  and labeled (rugged? pumped +50% before -30%?). This is the bot's own training data.
- **Own ML models** (`memebot train`): gradient-boosted rug and pump models trained on that data with a
  time-ordered split. A model is only used live once it passes an out-of-sample quality gate. After that it
  adds a score component and can veto likely rugs.
- **Launch graduation model** (`memebot import-redpump`): trained on the public RED-PUMP-2026 dataset
  (860k pump.fun launches). The curve strategy only watches launches it rates well above the base rate.
- **Dev reputation database**: remembers every creator wallet, its graduations and collapses, and the
  wallet that funded it. It rejects repeat ruggers and wallets funded by the same source as known ruggers.
- **Profit vault**: 50% of every profit is banked in USDC, never traded, and only once the account is
  above its starting bankroll.
- **Telegram control**: `/status /positions /pause /resume /sell X /sellall yes /killswitch /vault /review`.
  Only your own chat id is obeyed.
- **Nightly Claude review**: Claude reads the day's journal (trades, rejections, and what happened to
  rejected tokens) and writes `reports/review-DATE.md` with proposed config changes. Nothing is applied
  automatically.

---

## Quick start (step by step for beginners)

You need **Python 3.11+** ([python.org](https://www.python.org/downloads/)) and **git**.

```bash
# 1. get the code
git clone https://github.com/HunterParass/ClaudeBot.git
cd ClaudeBot

# 2. create an isolated Python environment and install
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[all,dev]"        # "all" = ML models + Claude review; plain "." is enough to trade

# 3. create your config.yaml and .env
memebot init
```

**4. Get free API keys** and paste them into `.env`:
- **Jupiter** (required for good rate limits): <https://developers.jup.ag/portal> → `JUPITER_API_KEY`
- **Helius** (strongly recommended RPC): <https://www.helius.dev> → `HELIUS_API_KEY`
- Optional: Telegram alerts: create a bot with [@BotFather](https://t.me/BotFather), put the token and your chat id in `.env`, set `notify.telegram_enabled: true`

**5. Try it without the internet** (synthetic market, runs in seconds):
```bash
memebot simulate --hours 24 --runs 3
```

**6. Check a real token by hand** (no trading, prints the full safety and score report):
```bash
memebot check <TOKEN_MINT_ADDRESS>
```

**7. Paper trade on the live market** (fake money, real data). Leave it running for days:
```bash
memebot run --paper
```
Press `Ctrl+C` to stop. Open positions and risk state are saved and restored on the next start.

**8. Review how it's doing:**
```bash
memebot report
```

### Getting the ML models going
1. Paper trade for a week or two. Check `memebot status`, which shows how many tokens have been labeled.
2. `memebot train`: once 300+ tokens are labeled, this trains the models and prints how good they are.
   Only models that clear the quality gate are used.
3. Optional: download the RED-PUMP-2026 dataset from Zenodo (DOI 10.5281/zenodo.20633486) and run
   `memebot import-redpump --launches launches.jsonl.gz --outcomes outcomes.csv.gz`. If the file uses
   field names the importer doesn't recognise, it prints the fields it found. Map them with
   `--map ts=<field>`.
4. Restart the bot to load new models. Re-train every week or two, since markets change.

### Going live (only after paper trading is profitable)
1. `memebot wallet new`: creates a **fresh** wallet file. Back it up offline.
2. Send it a small amount of SOL (only what you're willing to lose).
3. In `.env`: `MEMEBOT_WALLET_KEYPAIR_PATH=wallet.keypair.json` and `MEMEBOT_I_UNDERSTAND_THE_RISKS=yes`.
4. In `config.yaml`: `mode: live`, and consider lowering `risk.max_position_sol` for the first week.
5. `memebot run` and watch it closely.

Your private key never leaves your machine. Transactions are built by Jupiter or PumpPortal,
**signed locally**, and the bot refuses to sign any transaction that doesn't need its signature.

---

## Commands

| Command | What it does |
|---|---|
| `memebot init` | Create `config.yaml` and `.env` from the examples |
| `memebot check <mint> [--size 0.25]` | Safety, score, strategy verdicts and round-trip cost for one token |
| `memebot run [--paper]` | Start the bot |
| `memebot simulate [--hours 24 --runs 3 --seed 7]` | Run the full bot on a synthetic market, offline |
| `memebot report` | Win rate, profit factor, PnL by strategy, exit reasons, top rejection reasons |
| `memebot status` | Equity, today's PnL, halts, paused strategies and open positions (works while the bot runs) |
| `memebot fetch-history [--source new_pools --pages 3]` | Download real 1-minute candles from GeckoTerminal |
| `memebot backtest [--dir data/history] [--rule base]` | Replay real candles through an entry rule (momentum or base-then-breakout) + the bot's exits, compared with random entries |
| `memebot resume-strategy <name>` | Un-pause a strategy that was auto-paused for losing money |
| `memebot train` | Train the rug/pump models on the bot's own labeled journal (needs ~300+ labeled tokens) |
| `memebot import-redpump --launches F [--outcomes F]` | Train the launch graduation model on the RED-PUMP-2026 dataset |
| `memebot review [--dry-run]` | Claude reviews recent trading and proposes config changes |
| `memebot simulate --models models` | Simulate with your trained models loaded |
| `memebot wallet new \| show` | Create a trading wallet / show its SOL balance |
| `memebot reset-kill-switch` | Re-enable trading after the drawdown kill switch fired |

## Key settings (`config.yaml`)

| Setting | Default | Meaning |
|---|---|---|
| `mode` | `paper` | `paper` = fake money; `live` = real money |
| `risk.starting_balance_sol` | 5 | Paper bankroll |
| `risk.risk_per_trade_pct` | 1.5 | % of account lost if a stop loss is hit |
| `risk.max_open_positions` | 5 | Concurrent positions |
| `risk.daily_loss_limit_pct` | 8 | Pause new trades for the day |
| `risk.max_drawdown_pct` | 25 | Kill switch |
| `exits.stop_loss_pct` | 25 (momentum 15, migration 22) | Hard stop |
| `exits.take_profits` | 50% at 2×, 25% at 4× | Take-profit ladder (the rest rides a trailing stop) |
| `strategies.*.enabled` | momentum, migration on | Turn strategies on or off |
| `safety.*` | strict | Tune thresholds only after the journal shows a filter blocking winners |

Everything is documented in [`config.example.yaml`](config.example.yaml).

## Backtesting on real data

```bash
memebot fetch-history --source new_pools --pages 5   # save recent pools + their candles
memebot fetch-history --refresh                      # a few hours later: extend their history
memebot backtest                                     # entry rule vs random entries, same exits and costs
```
Entries fill at the next candle's open, stops are checked before take-profits inside each candle,
and gaps fill at the open. If the entry rule doesn't beat random entries, it has no edge. Safety
filters can't be replayed on candles, so treat this as a test of entries and exits only.

## About the simulator

`memebot simulate` drives the **real engine** through a synthetic market where most tokens bleed
or rug, a few pump, and very few run. It is deliberately harsh, and the default config
**loses money in it**. That's intended: it shows the circuit breakers capping losses. Use it to
test mechanics and to compare config changes on the same seed. **It says nothing about real-world
profitability.** Only paper trading on live data can tell you that.

## Project layout

```
memebot/
  config.py            settings (YAML) + secrets (.env)
  models.py            core data types
  engine.py            orchestrator: discovery → safety → score → strategy → risk → execution → exits
  data/                API clients: dexscreener, jupiter, rugcheck, solana_rpc, pumpportal, provider
  discovery/sources.py turns feeds into candidates, works out lifecycle stage
  analysis/            safety filters, holders, trade flow, scoring, regime, outcome tracker, dev reputation
  strategy/            migration, momentum, curve, copytrade
  risk/                position sizing + circuit breakers, round-trip cost model
  execution/           paper executor, live executor (Jupiter / PumpPortal), wallet signing
  portfolio/           positions, exit rules, profit vault, SQLite journal
  backtest/            synthetic market, real-candle backtester, simulation runner, performance report
  ml/                  feature extraction, model training/serving, RED-PUMP graduation model
  review.py            nightly Claude review
  notify/              Telegram alerts + Telegram command bot
tests/                 101 tests with API-shaped fixtures and fake clients (run: pytest)
```

## Development

```bash
pytest -q            # run the tests
memebot simulate     # end-to-end smoke test
```

## Glossary for new traders
- **SOL**: Solana's currency. The bot's bankroll and PnL are in SOL.
- **Mint address**: a token's unique ID (the "contract address" / CA).
- **Bonding curve**: pump.fun's launch phase, where price is a formula. **Graduation / migration** is when it moves to a real DEX pool.
- **Liquidity**: how much money sits in the trading pool. Low liquidity means your own trade moves the price (**price impact**).
- **Slippage**: the difference between the price you expected and the price you got.
- **Rug pull**: the creator or insiders dump or drain the token and it collapses.
- **Honeypot**: a token you can buy but not sell.
- **Stop loss / take profit / trailing stop**: automatic sell rules. Sell if down X%, sell part if up Y%, sell if it falls Z% from its high.
- **Paper trading**: simulated trades on real market data. No money at risk.
