Model: Astra

You are reviewing my private GitHub repository ClaudeBot (you have access; use branch `claude/eager-volta-xefnr7`).
I'm a beginner trader. I want your best judgement on where my research should go next, with realistic impacts.
Read the repo first so you don't repeat what has already been done.

## Context

- I run a paper-trading memecoin bot (Python, folder `memebot/`) on my PC. Its rule ("BOOST") buys pump.fun coins
  near graduation (about 85% of the bonding curve, after a 15-second look) and sells by fixed rules. On paper it
  loses about 5% a trade.
- My money: $700 - $2,000. I need things one beginner can run with little upkeep.
- Since October a research assistant has run 110+ pre-registered studies. Each followed the same method:
  - the plan committed before any data;
  - choices frozen before scoring;
  - the latest period scored once;
  - P < 0.05/k (k variants) by block bootstrap, and it must also beat a random-entry null;
  - after realistic costs.

  Almost nothing beat simply holding an index fund, T-bills or staked SOL.

## What has been tried (details are in the repo; don't propose these again unless you say what's different)

- **The bot's own rule:**
  - buy levels and the look;
  - ~3,500 filter/skip variants;
  - tape, crowd and machine-learning filters;
  - a jackpot predictor and the skip rules;
  - exits, stops and time stops;
  - market regime/mood;
  - never-graduate anatomy;
  - copy-trading, call channels and insiders;
  - LP on the pool, the late curve, speed;
  - a harsher buy score.

  Result: no stable edge. What predicts good coins flips week to week.
- **Crypto:**
  - momentum and trend; funding carry, cash-and-carry and cross-venue funding;
  - positioning (funding, open interest, long/short ratios);
  - new listings (buying, and shorting new Binance perps), delistings, token unlocks;
  - Hyperliquid vaults; kimchi and Coinbase premiums;
  - LST discounts and staking routes, lending rotation, leveraged staking loops, stablecoin depegs;
  - Fear & Greed, on-chain valuation (MVRV etc.), trading sessions/hours;
  - RSI/MACD/Bollinger/CME gaps/buy-the-dip, chart patterns, candlestick patterns, round numbers;
  - BTC-to-altcoin lead-lag, machine-learning forecasts, short-term reversal, volume spikes;
  - token holder-yield, Wikipedia attention, crypto trust discounts, BNB launchpool airdrops.
- **US stocks and ETFs:**
  - earnings drift (PEAD), the earnings-announcement premium, index additions;
  - splits and buybacks, net share issuance, spin-offs, activist 13D filings, IPOs, merger arb and SPACs;
  - classic anomalies (52-week high, reversal, momentum, low vol), factor ETFs, lazy portfolios, leveraged ETFs;
  - 13F cloning, politicians' trades, insiders, FINRA short volume;
  - dividend capture, calendar/month effects, theme ETFs, pairs trading, short volatility / the volatility premium.
- **Bonds, macro, currencies:** the Treasury auction cycle, month-end rebalancing flows, recession signals, G10
  currency carry and momentum.
- **Funds:** closed-end fund (CEF) discounts, BDCs, CEF discount events, the CEF year-end effect, dead-fund
  survivorship (not possible with free data).
- **Prediction markets and betting:**
  - the same event across Polymarket and Kalshi;
  - near-certain favourites, copying top wallets;
  - BTC price markets vs Deribit options, weather vs NOAA, CPI vs the Cleveland Fed nowcast;
  - Polymarket liquidity rewards;
  - sports value betting against Pinnacle.

## Leads so far, and where they stand

1. **CEF rule 3** (hold the 10 widest-discount CEFs, monthly) beats the CEF basket (about +5.5% a year without energy
   funds), but lags SPY. A monthly recorder is running as a 10-year paper test.
2. **Shorting new Binance perp listings** made ~+7% a trade in sample, then failed two independent replications
   (Upbit/Coinbase listings, OKX/Hyperliquid listings): probably luck. A forward test runs with a futility stop.
3. **Sports value betting vs Pinnacle** passed (+2.85% a bet), but it's gambling and wasn't pursued.
4. Paper tests registered: volatility-targeted QQQ ("safer for less"), crypto 30-day momentum long/short (post-hoc,
   low power), BTC outside US hours, SOL staking routes, and six order-flow skips for the bot (one read after Jan 30,
   2027).
5. Queued but not run: emerging-market currency carry; a Solana CEX-DEX price-gap recorder; a betting-exchange
   version of the sports test.

## Where to look in the repo

1. `ideas.md`: sections 1 (rules), 3 (lessons learned) and 5 (the idea queue, each marked DONE, LAUNCHED or
   REGISTERED). Skip section 2 (see below).
2. `research/quant/round5/` to `research/quant/round9/`: one folder per study. Each `RESULTS.md` opens with
   "## The answer"; each `PLAN.md` shows the method.
3. The bot's own studies:
   - `research/quant/filter-tape/`, `filter-ml/`, `filter-crowd/`;
   - `research/quant/round2/`, `round3/`, `round4/`;
   - `research/quant/EXITS_ROUND2.md`, `FILTER_ROUND2.md`;
   - `research/JACKPOT_PREDICTOR_NOV08.md`, `research/SKIP_RULES_NOV08.md`.
4. Overviews:
   - `research/BEYOND_BOOST.md`, `BEYOND_MEMECOINS_OCT26.md`, `STRATEGY_FAMILIES_NOV12.md`;
   - `EXTERNAL_STRATEGIES.md`, `PROFITABLE_BOTS.md`, `BOT_LANDSCAPE_NOV06.md`;
   - `ANOMALY_LITERATURE_NOV06.md`, `MECHANICAL_FLOWS_NOV06.md`.
5. Paper tests: `research/forward/README.md` and `REGISTER.md`, and `research/quant/round9/flowtest/`.
6. The bot: `memebot/strategy/boost.py`, `memebot/engine.py`, `memebot/config.py`.

## Do not open or quote (blinded test data; reading it spoils tests that are still running)

- `ideas.md` section 2, `Ideas.txt`, `research/STATUS.md`, `research/EXPOSURE_LOG.md`.
- `research/farm_test/`, `research/a1_screen/`, any file with "verdict" in its name.
- Every `research/shadow*` file except `research/shadow_oct2.csv` and `research/shadow_oct16.csv`.
- Any journal or database file.
- Never use or repeat any result of the BOOST rule for coins triggered or graduated on or after 2026-10-17. If you
  see one by accident, tell me which file it was in.

## Hard limits

- Research data must be public and free, with no logins. If a paid source is truly worth it, give the cost and the
  reason.
- Never suggest:
  - rug pulls, or launching coins that take buyers' money;
  - insider or pump schemes;
  - secretly reading private groups;
  - getting around rate limits or rules.
- Everything must be doable by one beginner with $700 - $2,000 (don't assume a country) plus a bot on a home PC.

## Your task

1. Read the files above first. For every idea you propose, name the repo files you checked to make sure it isn't a
   repeat. If it's a variant of something tested, say exactly what's different and why that could matter.
2. Give me the 10-15 best places to look next, ranked by expected value per hour of work. For each:
   - **Mechanism:** who loses money to us, and why the edge hasn't been competed away.
   - **Why our tests missed it.**
   - **Data:** the source, and whether it's free.
   - **Realistic impact:** expected yearly return on $2,000, and the chance it survives an honest test. Give
     numbers, even rough ones.
   - **Effort:** hours or days to the first honest answer.
   - **The cheapest decisive experiment:** what's frozen, the bar, the null, and the sample size needed.
   - **The kill criterion and the main risks:** execution, legal, tax, ruin.
3. Include at least:
   - genuinely new ideas for the memecoin bot itself (not more filters, exits or regimes);
   - "structural" edges a small account really has: no capacity limits, patience, fee rebates, incentives and
     airdrops, tax;
   - any case where the honest answer is "just hold X". Say so plainly.
4. Design the top 3 in detail, in our PLAN.md format: question, data, definitions, costs, variants (k), nulls, time
   split, bar, and what gets reported.
5. End with a blunt verdict: should I keep spending time on the memecoin bot, and what would change your mind?

## Format

- Start with "## The answer": at most 5 numbered points in plain English for a beginner (short sentences, real
  numbers).
- Then the ranked list, then the 3 designs, then the verdict.
- No hype. If something is a long shot, give the odds.
