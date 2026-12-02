# Final verdict: a memecoin bot, and 120+ honest tests of ways to beat the market

A beginner's project, September - December 2026: a paper-trading bot for pump.fun memecoins, then a long search for
any strategy a small account could use. Everything here is paper trading and research. No real money was traded.

## The answer

1. **The memecoin bot did not work.** Its rule ("BOOST": buy pump.fun coins close to graduating, sell by fixed rules)
   lost about 5% a trade on paper. About 4,500 variants of its filters, exits, timing and scoring were tried. None
   held up on data they weren't fitted to: what looked predictive one week flipped the next.
2. **Nothing else beat simply holding either.** More than 100 pre-registered studies covered crypto, US stocks, bonds,
   currencies, funds and prediction markets. After realistic costs, none beat a cheap index fund, T-bills or staked
   SOL on data not used to choose it.
3. **The few leads are small or shaky.** Closed-end funds at the widest discounts beat other closed-end funds, but not
   the S&P 500. Shorting brand-new Binance listings looked good, then failed two independent replications. Both, and
   four others, are now locked forward (paper) tests that read themselves over the next years.
4. **The real result is the negative one.** Retail-sized edges in these markets are small, fragile, or already taken
   by insiders and infrastructure. In the memecoin call groups we measured, the price had already risen a median 17%
   before the post; followers were the exit. Fees and slippage decided most results.
5. **If you try this yourself:** commit your plan before you look at data, judge every rule on data it wasn't fitted
   to, compare with a random-entry copy of itself and with plain holding, and count every cost. That method is
   reusable even though the strategies weren't.

## What the project was

- `memebot/`: a Python bot that watched pump.fun's bonding curves, recorded every coin near graduation (traded or
  not, a "shadow book"), and paper-traded the BOOST rule with realistic fees, slippage and landing delays. It ran on
  a home PC with Telegram control, a dashboard, a certification process and a test suite.
- `research/`: everything learned, with one folder per study.
- `ideas.md`: the project's running notebook: the rules, the lessons (section 3) and the idea queue (section 5),
  each idea marked DONE, LAUNCHED or REGISTERED.

## How every test was run

1. The plan (question, data, definitions, costs, variants, nulls, time split, pass bar) was committed **before** any
   data was read.
2. Choices were fitted on older data and frozen; the latest period was scored **once**.
3. The bar: P < 0.05 divided by the number of variants, by block bootstrap. Each rule also had to beat a random
   copy of itself (same number of trades, random timing or picks), with the "uncentred" share of random paths
   reported.
4. Overlapping trades were tested as a portfolio, not trade by trade. Prediction markets were priced only at prices
   that actually traded.
5. Public, keyless data only. Results open with "## The answer" in plain English.

A blinding rule protected the bot's own later data: outcomes from Oct 17, 2026 onward were held back for locked
tests (`research/EXPOSURE_LOG.md` lists every exposure).

## What was tested

| Area | Studies (folders under `research/quant/`) | Result |
|---|---|---|
| The bot's own rule | `filter-tape`, `filter-ml`, `filter-crowd`, `round2/` (exits, hazard), `round3/` (weakest link, regime, calls), `round4/`, `round9/score`, `round9/flowtest` | No stable edge; signs flip week to week. Six order-flow skips locked for one read after Jan 30, 2027 |
| Crypto trading signals | `round6/altmom`, `round6/trend`, `round8/positioning`, `round8/sessions`, `round8/folklore`, `round8/sentiment`, `round8/onchain`, `round9/chartcrypto`, `round9/candles`, `round9/roundnum`, `round9/leadlag`, `round9/mlquant`, `round9/cryptorev`, `round9/volspike` | None beat holding after costs. RSI/MACD/Bollinger, chart and candle patterns, round numbers: coin flips. "Losers keep losing" in crypto |
| Crypto yield and structure | `round8/carry`, `round8/fundtime`, `round8/fundarb`, `round8/lst`, `round8/stakeroute`, `round8/lendrotate`, `round8/multiply`, `round8/depegs`, `round8/bnbdrops`, `round8/tokenyield`, `round7/vaults` | Funding carry shrank below T-bills; staking/lending tweaks worth a few dollars |
| Crypto events | `round7/listings`, `round8/shortnew`, `round8/shortpop`, `round8/shortxv`, `round8/delist`, `round7/unlocks`, `round7/insiders`, `round8/kimchi`, `round8/cbpremium`, `round8/trustdisc`, `round8/wikiattn` | Shorting new listings failed replication. One holder rule: sell within the hour of a Binance delisting notice |
| US stocks and ETFs | `round8/pead`, `round8/earnprem`, `round8/indexadds`, `round8/splits`, `round8/anomalies`, `round8/ipos`, `round8/mergerarb`, `round8/factors`, `round8/lazy`, `round8/leverage`, `round8/clone13f`, `round5/politicians`, `round8/shvolume`, `round8/netissue`, `round8/spinoffs`, `round8/activist`, `round8/divcapture`, `round8/themeetf`, `round8/pairs`, `round9/chartstocks`, `round8/shortvol`, `round8/vrp` | None beat SPY reliably. Spin-offs came closest, carried by three giant winners |
| Bonds, macro, currencies | `round8/auctions`, `round8/rebalance`, `round8/macro`, `round8/months`, `round5/calendar`, `round8/fxcarry` | Real effects, too small after costs |
| Closed-end funds | `round8/cef`, `round8/bdc`, `round8/cefevents`, `round8/cefjan`, `round8/deadcef`, `round8/leads_sens`, `round8/review_leads` | The one lead: beats the CEF basket (~+5.5% a year without energy funds) but lags SPY |
| Prediction markets and betting | `round5/predmarkets`, `round8/xvenue`, `round8/nearcertain`, `round8/pmwhales`, `round8/pmbtc`, `round8/weather`, `round8/cpinow`, `round8/pmrewards`, `round8/sportsbet` | Markets beat the free forecasts. Sports value betting vs Pinnacle passed (+2.85% a bet) but is gambling and wasn't pursued |

## The locked forward (paper) tests

`research/forward/README.md` lists them with their read dates and the one command for each: short new Binance
listings (final read Dec 2030), SOL staking routes (Jun 2027), BTC outside US stock hours (Dec 2027), SPY's 200-day
line and volatility-targeted QQQ (2033), closed-end fund rule 3 with a monthly recorder that keeps dead funds (2037),
and crypto 30-day momentum long/short (2028). Most have low power; they were registered because they cost nothing.
The project no longer runs them (see "Status" below), but every one except the CEF test uses only public data and
its read script is in the repository, so anyone can run a read on its date.

## Status: closed (December 2026), with some work left unfinished

The project ended on Dec 2, 2026, and the bot was stopped soon after. Left open:

- **The bot's own locked tests won't be read.** Certification test 3 (window Oct 31, 2026 - Jan 29, 2027) and the six
  frozen order-flow skips (`research/quant/round9/flowtest/`, due from Jan 30, 2027) needed the bot to keep
  recording. Their frozen plans and read scripts stay here for anyone with similar data.
- **Recorders stopped:** the farm paper test (55 of its 80 coins, no verdict), the A1 weekly scan (no verdict) and the
  monthly closed-end fund recorder (one snapshot, Nov 2026). Without the monthly snapshots, the CEF forward test
  can't be read as registered.
- **Ideas never tested:** odd-lot priority in cash tender offers (the outside review's strongest untested idea; our
  CEF event study sold in the market and never tendered), emerging-market currency carry, a Solana CEX-DEX price-gap
  recorder, and a betting-exchange version of the sports test.

## Lessons

- A rule that buys less looks better whenever the rule loses: compare any skip with a random skip of the same size.
- A centred bootstrap misleads for path-dependent comparisons; report the share of random paths at least as good.
- Midpoints of empty order books fake profits; use traded prices.
- Free data vanishes: delisted funds and coins drop out of public sources within weeks (survivorship you can't fix
  later), so record what you'll need while it exists.
- Small accounts have one real advantage, size, and it rarely matters once fees are counted.

## The data

- The bot's journal (every BOOST trigger, its curve trades, price paths, graduations and paper trades) is published
  separately; see the link in `README.md` when it's up. `tools/publish/export_db.py` made the shareable copy.
- Study result files are in each study folder. Raw downloads were never committed; each `RESULTS.md` lists its public
  sources and rerun commands.
- Some studies used Slinky21's Pumpfun_v2_dataset on Hugging Face (CC BY 4.0): "Data provided by [Slink21].
  Pumpfun Solana Dataset (2026)."

## Licence

Code: MIT (`LICENSE`). Documents and data: CC BY 4.0 (credit this repository).

## How this was made

One person directed it; an AI coding and research assistant wrote most of the code and ran the studies (the
Co-Authored-By lines in the history). Every study's plan, frozen choices and results are in the commits, in order.
