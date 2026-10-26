# BOOST on the coins quoted in USDC or PUMP: mechanism, the pre-Oct 17 replay, what it would take (Oct 26)

research/quote_boost_study.py (its docstring has the method and the commands). Everything was read from the chain
(public RPC, read-only, at most 1.8 requests a second), the npm IDLs (@pump-fun/pump-sdk 4.3.1, Oct 22), Jupiter's
keyless quotes and GeckoTerminal's candles; pump.fun's web API answers 403 here, and no earlier study's data was on
disk. **V** = verified here (on-chain, IDL, or this study's own computation). **R** = reported (an earlier study or
a third party), not re-checked.

**Verdict: NO.** Don't extend BOOST to USDC- or PUMP-quoted coins. The buyback works on them exactly as on SOL coins
(same share of the pool, same agent, same rhythm and end), but they are few (~16 boosted graduations a day against
~250+ SOL ones); the rule's replay on the PUMP ones breaks about even on graduates alone, so it loses once any
never-graduates are counted, and runs 13-15 points a buy under SOL coins of the same days (90% intervals just reach
zero); the USDC ones are too few to read; and trading them would take changes in about ten places plus a new
certification test, for about three extra buys a day that a two-slot bot mostly can't take anyway.

## In plain English

- **Same buyback, paid in the coin's own quote.** A USDC coin's pool gets 2,516 USDC, a PUMP coin's ~394k PUMP,
  a SOL coin's 17.58 SOL: in each case 20.69% of what the curve raised, bought back by the same wallet in ~29 buys
  12 s apart that end ~340-348 s after graduation. The bot's ~300 s sale would land inside it (V).
- **Few coins.** PUMP: ~13-14 boosted graduations a day; USDC: ~2 (68% of USDC graduations are Mayhem coins with no
  buyback, and most of the rest in October were one-buy launches no bot can buy). Together about +5-6% coins (V).
- **The replay loses on PUMP coins.** Graduates of Oct 3-16 only, at audited costs (PUMP's are lower: a 0.30% pool
  fee): the rule's PUMP buys made -1.6% a buy with the 300 s sale and +2.4% with the hybrid, against +11.3% and +14.7%
  on SOL coins replayed the same way: 13-15 points worse a buy (90% intervals reach about zero on the upper side).
  Coins that hit 85% and never graduate (about 15% of SOL buys, at -84%) couldn't be counted here; any such share
  above 0-3% makes the PUMP buys a loss (V, computation; the never-graduate figures are F's, R).
- **USDC: six buys in two weeks** (+49% / +17%): too few to mean anything, and ~0.4 a day (V).
- **Cost of saying yes:** quote-aware discovery, prices, pool lookups, routes, costs, monitor and scoring, plus a new
  certification test (a new fingerprint restarts the 28-day clock), plus two new risks (PUMP's transfer-hook authority;
  PUMP seeds set by an admin) - for ~3 buys a day that would mostly displace SOL buys while the bot has two slots.
- **A forward test isn't worth running now** (section 4 has a shadow-only sketch if the owner wants the question
  closed).

## 1. Mechanism (counts, times, amounts and settings of any date; no price of a coin graduated after Oct 16)

### 1a. How many a day (V)

Every curve quoted in USDC or PUMP that has ever completed (`getProgramAccounts` on the curve program: the quote mint
at byte 83, `complete` at byte 48, every account size; read Oct 26 ~14:10 UTC), each one's coin (its token account),
canonical pool and boost vault, and the vault's first transaction (the migration that funds it: the graduation time):

| | completed | Mayhem | plain | plain, boosted | boosted a day, Oct 1-16 | Oct 17-25 |
|---|---|---|---|---|---|---|
| USDC | 3,725 | 2,523 (68%) | 1,202 | 917 | 2.5 (0-6) | 1.7 (0-5) |
| PUMP | 571 | 0 | 571 | 571 | 13.8 (2-31) | 13.0 (4-23) |

A quote-control coin (PUMP) can't be Mayhem. The 285 plain USDC curves without a boost vault graduated before BOOST:
their last transactions are mostly May-Jul; 14 were touched in October but their migration isn't among their last
10 transactions (older), so the October counts could miss at most those 14.

By month, plain boosted: USDC 35 (Jul), 274 (Aug), 545 (Sep), 57 (Oct to the 26th): USDC coins have faded; PUMP
217 (Sep), 353 (Oct). For scale, 756 random successful transactions of pump.fun's main migration wallet on Oct 3-16
(568 of them migrations; the wallet signs ~550 a day, most of pump.fun's): of the migrations, 45% SOL-quoted and
boosted (~250 a day), 40% SOL-quoted Mayhem, 11% boosted coins in the other quote-control quotes (tokenized stocks,
pre-IPO tokens, other memecoins: ~60 a day, not part of this question), 3% PUMP, 1.4% USDC (half of them Mayhem).
**USDC and PUMP add ~16 boosted graduations a day to ~250+ SOL ones: about +5-6%.**

### 1b. The buyback (V)

- **It is paid in the quote, not in SOL.** pump_amm's IDL: `init_boost` and `boost_buy_and_burn` take the pool's
  quote mint, and the boost vault is the quote-mint account of the PDA ["boost_vault", pool] (USDC: SPL Token; PUMP:
  Token-2022). research/BOOST_MONITOR_OCT26.md section 2 says other quotes "get no vault at all": wrong, they get a
  vault in their own quote, which the monitor doesn't look for (it derives the wrapped-SOL one and calls these coins
  "ineligible"; harmless while the bot doesn't trade them).
- **The same share of the pool.** `InitBoostEvent.virtual_quote_reserves` is 20.69% of the quote the migration moves
  into the pool, for every quote: SOL 17.5845 of 84.990 SOL (257 coins of Oct 3-16), USDC 2,516.20 of 12,161.43 USDC
  (56 coins of October; the same in every USDC migration read since Aug 10), PUMP a median 393,599 of 1,931,371 PUMP
  (343 coins; a ratio of 0.2065, min 0.179). In SOL at the time: a PUMP coin's BOOST was ~19.7 SOL (PUMP at
  ~5.0e-5 SOL over Oct 3-16), a USDC coin's ~23-24 SOL (SOL ~$105-110); today 16.6 SOL and 24.9 SOL. What lifts the
  price is the BOOST against the pool, which is identical: the pool's virtual quote is 20.69% of its quote in every
  case.
- **The same rhythm and end.** Median 29 buys 12 s apart, the first 2-3 s after the migration, the last at 340 s
  (USDC, 894 pools before Oct 17; 17 after) and 348 s (PUMP, 438 before; 132 after; range 299-383 after), against
  29 / 12 s / 345 s on this study's 257 SOL controls (V; 340.5 s on Oct 25-26, BOOST_MONITOR_OCT26.md, R). Before
  and after Oct 17 the same. The last buy was signed by the boost authority `HTVZ...` and emptied the vault on 16 of
  16 pools sampled since Oct 19 (8 USDC, 8 PUMP). So the bot's agent-timed sale (294-306 s) lands inside the buyback
  on these coins too.
- **Prices from the agent's buys are exact.** The pool's price after an agent buy, (quote reserves after + virtual
  quote) / base reserves after from `BoostBuyAndBurnEvent`, equals the next pool trade's pre-trade reserves (ratio
  1.000 on a PUMP and a SOL pool): the replay's exit prices are the pool's own.

### 1c. The curve: seeds, graduation threshold, price math (V)

- **Every curve has the same token side:** 1.073B virtual / 793.1M real tokens (pump.fun's Global), completing at
  279.9M virtual tokens. So the progress the bot uses, ((virtual - real tokens) / virtual tokens)^2 = the price as a
  share of the graduation price, is the same formula for every quote, and the graduation price is k / 279.9M^2
  with k = seed x 1.073B.
- **Only the quote seed differs:** SOL 30 SOL; USDC 4,292 USDC (Global's one whitelisted quote; 30 SOL at $143.07;
  the same in every USDC migration read, Aug 10 - Oct 26); PUMP from the QuoteControl PDA (224 listed quotes), set
  by a "reserves admin" (`9D6H...`) and moved over time: 770,047 PUMP today (32.4 SOL at today's 23,728 PUMP a SOL),
  161 different seeds among the 74k PUMP curves, the October graduates' 513k-780k PUMP (10-90%). Priced in SOL the
  seed has stayed near 32-34 SOL (October's median seed at October's PUMP price; today's at today's): it follows
  PUMP's price in steps, so a PUMP coin's graduation market cap in SOL drifts between updates.
- **Graduation threshold in the quote** (the raise is seed x 2.8335): SOL 85.0 SOL, USDC 12,161 USDC, PUMP ~1.93M
  PUMP (October median). Graduation market cap: SOL 410.9 SOL; USDC 58,783 USDC = 581 SOL at today's $101.22 (41%
  above a SOL coin); PUMP ~444 SOL at today's seed and price.
- **What the bot's checks see:** `decode_curve` returns None for any quote but SOL; the scanner's k check (30 SOL x
  1.073B within 2%) would fail in quote units. About 7,400 of ~10,400 open 166-byte USDC curves with a seed have k
  far off it (not standard curves); all 72,652 open PUMP curves have k = seed x 1.073B. No standard USDC or PUMP curve
  was above 30% when read (14:10 UTC).

### 1d. Fees and transfer fees (V)

- **Curve:** 0.95% protocol + 0.30% creator under the SOL, the stable (USDC) and the exotic (PUMP) schedule alike:
  1.25%.
- **PumpSwap:** SOL coins pay the SOL tiers by market cap in lamports (1.25% under 420 SOL, 1.20% to 1,470 SOL, ...).
  USDC coins pay the "stable" tiers by market cap in USDC (1.25% under 59,000 USDC, 1.20% to 300,000 USDC, ...): the
  graduation market cap of 58,783 USDC sits just under the first step, as a SOL coin's 411 sits under 420. **PUMP
  coins (and every quote-control quote) pay a flat 0.30%** (0.20 LP + 0.05 protocol + 0.05 creator): about 0.95 points
  less on the sale. Confirmed on trades: a PUMP pool's events carry 20 / 5 / 5 bps, a SOL pool's 2 / 93 / 30.
- **Token-2022 transfer fees:** none. USDC is an SPL Token mint without extensions; PUMP is Token-2022 with a
  `transferHook` (program unset, authority `DMdBa812...`) and metadata, no `transferFeeConfig`. The Oct 19 SDKs'
  `quote_transfer_fee` handling applies to neither today. PUMP's hook authority could set a hook program later; the
  bot's `mint_problem` checks the coin's mint, not the quote's.

### 1e. Jupiter: routes and costs at 0.05-0.1 SOL (V, quotes of Oct 26 ~15:30 UTC; costs only)

| Round trip SOL -> X -> SOL | 0.05 SOL | 0.1 SOL | Route (each leg one transaction) |
|---|---|---|---|
| USDC (two quotes, minutes apart) | +0.002% / -0.013% | +0.007% / +0.004% | one or two pools a way |
| PUMP (two quotes) | +0.036% / +0.008% | +0.033% / +0.015% | one to three pools a way |
| a USDC curve coin at 16% | -2.62% | -2.77% | SOL -> USDC -> pump.fun, and back |
| a PUMP curve coin at 29% | -2.77% | -3.06% | SOL -> (USDC ->) PUMP -> pump.fun |
| a USDC pool coin (graduated Oct 9) | -2.83% | -3.21% | SOL -> USDC -> PumpSwap |

The quote legs cost nothing measurable; a curve round trip is its two 1.25% fees plus the impact of a young curve,
as on SOL coins. The two pre-Oct 17 PUMP and SOL pools tried were dead and had no route. **Cost model used below**
(the audited round trip at 0.07 SOL, `SideCosts.realistic`): SOL 3.01% (buy 1.37, sale 1.33, fixed 0.31); USDC 3.11%
(+0.10 for the two quote swaps, charged although none was measured); PUMP 2.16% (the pool's 0.30% instead of 1.25%,
+0.10). The quote's own move against SOL over a 5-10 minute hold adds noise, not cost: 5-minute moves of PUMP/SOL
sd 0.41%, SOL/USDC 0.20% (GeckoTerminal, Oct 3-16; means 0).

## 2. Outcomes: coins that graduated Oct 3 00:00 - Oct 17 00:00 UTC (graduates only)

Coins: every plain (not Mayhem), boosted USDC and PUMP graduate of Oct 3 00:00 - Oct 17 00:00 UTC (36 USDC,
195 PUMP) and a random sample of SOL ones (257, from the main migration wallet, 13-34 a day). The rule replayed from
each curve's own on-chain trades and each pool's agent buys (method in the script's docstring; one 5-s scan phase;
the trigger filters not applied). Returns in the quote at the audited costs of 1e; 90% intervals resample days.
**Graduates only** (V):

| | graduates | bought | entry, median | sale price of the bought, median |
|---|---|---|---|---|
| SOL | 257 | 67 (26%) | 0.896x | 1.011x the graduation price |
| PUMP | 195 | 40 (21%) | 0.896x | 0.914x |
| USDC | 36 | 6 (17%) | 0.895x | 1.285x |

Not bought: SOL 96 under 85% until their last 5 s, 73 graduated during the look or the wait, 17 completed before the
fill, 4 one-buy launches; PUMP 72, 74, 8 and 1 at 85%+ for over 2.8 h; USDC 22 one-buy launches (created and
graduated in the same second), 6 under 85% until the last 5 s, 2 completed before the fill.

| A buy, net | 300 s sale | hybrid | sale, entry at 0.85x | jackpots | without them |
|---|---|---|---|---|---|
| SOL: 66 buys, 14 days | **+11.3%** [-1.8, +22.7] | **+14.7%** [+6.3, +23.2] | +18.2% | 6, +9.1 stakes | -2.8 / +2.8% |
| PUMP: 40 buys, 12 days | **-1.6%** [-15.7, +15.1] | **+2.4%** [-5.6, +11.3] | +3.4% | 3, +3.4 stakes | -11.0 / -6.7% |
| USDC: 6 buys, 6 days | +49.1% [+24.3, +80.5] | +16.5% [+2.9, +30.1] | +59.1% | 1, +1.4 stakes | +31.5 / +16.5% |
| **PUMP minus SOL** | **-14.6 points** [-32.0, +7.7] | **-13.0** [-24.1, +0.5] | | | |

Medians a buy (300 s sale): SOL +6.2%, PUMP +0.9%. Jackpots: buys of +100% or more with the 300 s sale, and their
total; "without them": the mean of the other buys, 300 s sale / hybrid. PUMP minus SOL is over the days with buys
of both. One SOL buy had no readable sale price: counted as bought, left out of the means.

- **By day (300 s sale, PUMP):** Oct 4 -37% (4 buys), 5 -19% (9), 6 +6% (3), 7 -84% (2), 8 -22% (1), 9 +95% (1),
  10 +46% (4), 11 +23% (3), 12 -11% (4), 13 +14% (5), 14 +11% (1), 16 +17% (3). SOL: Oct 3 -39% (3), 4 +23% (14),
  5 -3% (10), 6 -23% (2), 7 +2% (8), 8 -8% (4), 9 +41% (6), 10 -65% (1), 11 -32% (1), 12 +69% (5), 13 +21% (2), 14 +19%
  (5), 15 +36% (2), 16 -19% (3). Oct 4-5 were bad PUMP days, as set H of the Oct 21 study found (R); the later days are
  better but still under SOL's on average.
- **Jackpot dependence:** both are carried by a few coins; without their +100% buys SOL is -2.8% / +2.8% a buy and
  PUMP -11.0% / -6.7%. PUMP's fatter tail is out of the rule's reach: 23 of its graduates (12%) stood at 2x+ the
  graduation price at the sale (SOL 14, 6%), and the rule bought none of the 23 (12 were under 85% until their last
  5 s, 11 graduated during the look or the wait); it bought 4 of SOL's 14.
- **The graduates' path, bought or not** (medians, x the graduation price): opening 1.000 for all (the pool opens at
  the curve's last price); g+30 SOL 1.021, PUMP 0.989, USDC 0.977; the sale SOL 0.860, PUMP 0.889, USDC 0.877. PUMP's
  spread is wider (q25 0.34 against 0.48; q75 1.47 against 1.28). On the coins the rule buys, PUMP's median sale is
  0.914x against SOL's 1.011x, and 27 of 40 PUMP buys (42 of 66 SOL) are under 1.1x at g+30.
- **Never-graduates, not reachable here.** A coin that reached 85% and fell back leaves no list: the curve accounts
  show only today's state (`getProgramAccounts` found 114k open USDC and 95k open PUMP curves), and finding which ever
  touched 85% needs pump.fun's API or every curve's history. With F's never-graduates (-84% a buy on SOL coins, 15% of
  buys, TAILS_OCT26.md, R), the all-in PUMP buy is -9.8 / -13.9 / -22.2% (sale) and -6.2 / -10.5 / -19.2% (hybrid) at
  a 10 / 15 / 25% share: it breaks even only below 0% (sale) or 3% (hybrid). The Oct 21 live watch saw 6 of 9 non-SOL
  coins at 60%+ graduate (R): no sign their share is lower.
- **The level is not F's.** This replay's SOL coins make +11% a buy on graduates; F's own buys (+4.6% a buy with 15%
  never-graduates at -84%) imply ~+20% on graduates. The replay is cruder (one phase, no trigger filters, a random
  sample of graduates instead of the bot's triggers), so read the PUMP-SOL difference on the same pipeline and days,
  not the levels. The difference agrees in sign with the Oct 21 study (set H, Oct 4-5: PUMP -20% / -1% a buy against
  +47% / +22% on its own SOL coins, R) and is smaller on these 12 days.
- **The quote's own move** isn't in the returns: PUMP/SOL moved 0.41% (sd) in 5 minutes over Oct 3-16, SOL/USDC 0.20%
  (V): noise next to a coin's +-50%.

## 3. What it would take to trade them

Nothing was changed. What trading them would touch (from reading the code; untested):

- **Finding coins.** `strategy/boost.py` `sol_quoted` and `standard_curve`, and `data/pool_price.decode_curve`
  (None for any quote but SOL, or a k off 30 SOL x 1.073B by 2%), drop them. Needed: a quote list, and k = the coin's
  own seed x 1.073B (USDC: Global's 4,292 USDC; PUMP: the curve's `initial_virtual_quote_reserves`, byte 142,
  different per coin). The progress formula needs nothing; `data/curve_feed.py`'s on-chain filter (bytes of the
  virtual token reserves) already receives these curves.
- **Prices and units.** `CurvePrice.price_sol`, `pool_virtual_quote_sol` (/1e9), the wrapped-SOL vault check in
  `PoolPriceWatcher._discover`, `GRAD_PRICE_SOL`, `POOL_BOOST_SOL`. Needed: quote units (6 decimals; PUMP's vaults
  are Token-2022) converted to SOL with a live quote price at every decision, fill and score; a per-coin graduation
  price for the hybrid's 1.1x test and the pool-opening split; the BOOST check as 20.69% of the quote moved.
- **The pool.** `canonical_pool(mint)` derives it with wrapped SOL: `canonical_pool(mint, quote)`.
- **Graduation and buyback.** `engine._confirm_graduation` and the agent-timed sale in `fast_exits_once` (supply and
  pool tokens) are quote-free; `strategy/buyback_watch.py` needs the quote's vault and amounts.
- **Execution.** `execution/live.py` builds SOL -> mint and mint -> SOL; Jupiter would route both through the quote
  (two hops, one transaction). `execution/route_build.py`'s guard must accept the quote as a hop, and the fork
  rehearsal (`research/live_rehearsal.py`) must pass for both quotes.
- **Quote-mint safety.** `mint_problem` checks the coin's mint only. Check the quote's at each buy: PUMP's transfer
  hook is unset but its authority can set one, and a Token-2022 quote can add a transfer fee; fail closed.
- **Costs.** `risk/costs.venue_fee_pct` knows the SOL tiers (by market cap in USD). Needed: the stable tiers in USDC,
  PUMP's flat 0.30%, the quote swaps, the quote's move.
- **Paper, shadow book, report, tax.** All in SOL: paper re-quotes in SOL (`engine._paper_requote`), the shadow
  book's 1-second paths come from pump.fun's candles (in SOL or the quote, from home only). Every SOL figure has to
  pass through the quote's price of that moment.
- **Certification.** A new setting (say `strategies.boost.quotes`) must enter `strategy/certify.policy_fingerprint`,
  only when it isn't SOL alone, as `scan_source` does. It changes which coins trigger: **a new test number, and the
  28-day clock restarts.**

## 4. A forward measurement

**Not recommended now.** The replay already puts PUMP 13-15 points a buy under SOL; at ~3-4 buys a day a forward
test could only confirm a gap that size (100 buys, ~4 weeks, give a standard error of ~9-10 points on the difference
at F's ~90-point spread a buy), never show the few points that would make them worth a slot; and the third BOOST slot
(Ideas #344, +30% of stakes for nothing) is the cheaper way to more buys. If the owner wants the question closed, a
sketch that changes no trading code and so no fingerprint:

- **Recorder, shadow only:** a research script on the home PC (beside research/quote_watch.py) that keeps the USDC and
  PUMP curves `decode_curve` drops, from the same on-chain zone stream (`data/curve_feed.py`), plain (not Mayhem)
  coins only, k from each curve's seed. Nothing is bought.
- **Rule, frozen:** the bot's: first sight of 85% on the 5-s scan, a look 15 s later buying at 85-97%, looks every
  60 s up to 120 min, the fill 7 s later; the agent-timed sale (294-306 s) and the hybrid (g+30 under 1.1x);
  never-graduates sold at the 2-h stop at the curve's price. Prices from the chain, converted to SOL at the quote's
  price of that second; costs as in 1e. One table row per trigger, never-graduates included.
- **Control:** the shadow book's SOL rule buys of the same days, scored the same way.
- **Window:** from the first UTC midnight after the recorder runs; ends at 28 calendar days and 100 USDC/PUMP buys,
  at most 56 days. One read, at the end (research/registry.py), by a script frozen before the start.
- **Primary:** D = mean net a buy (USDC + PUMP) minus mean net a buy (SOL), 300 s sale; 90% interval resampling days.
  Secondary: the never-graduate share of each, the hybrid's D, jackpots.
- **Decision:** worth building only if the USDC + PUMP mean is above 0 and D's lower bound is above -5 points; NO if
  D's upper bound is under 0; anything else is inconclusive, which is NO. Even a pass only starts the build, then a
  new certification test.

## 5. Limits

- **Graduates only** (section 2): the never-graduate share of USDC/PUMP buys is unknown here.
- **A cruder replay than the shadow book's:** one 5-s phase anchored at the graduation; first sight by walking back
  and bisecting (a dip under 85% and back within a step is missed); no 60% trigger, age or below-high filter; the
  entry at the curve's marginal price at the fill; the sale at the price right after the agent's buy (the same
  optimism for every quote). Its SOL level is below F's (section 2).
- **Samples:** 14 days; 40 PUMP and 66 SOL buys; jackpots cluster by day and have a fat tail (GPD shape ~0.5,
  TAILS_OCT26.md), so even day-resampled intervals understate. The SOL coins are a random draw of the main migration
  wallet's migrations (it signs most, not all); USDC and PUMP are complete.
- **Costs are modelled, not filled:** the audited SOL round trip with the PUMP pool's fee and 0.1 points of swaps;
  no real USDC/PUMP fill was made. Jupiter's quotes, not landed swaps, say the quote legs cost ~0.
- **Counts:** the per-day counts are from each coin's boost-vault funding (the migration); the 285 USDC curves
  without a vault graduated before BOOST (14 touched in October have older migrations, section 1a). Graduations of
  the other quote-control quotes (~60 a day, 11% of migrations: tokenized stocks and others) were not studied (the
  Oct 21 study's "other" quotes did worst, -46% a buy, R).

## 6. Blinding and disclosure

- No outcome (price path, return, graduation share) was computed or printed for any coin that graduated on or
  after 2026-10-17 00:00 UTC: `outcome` and `report` refuse such coins, and the replay's coins all graduated Oct 3-16.
- Coins of any date were read for mechanism only: completion and Mayhem flags, graduation times, the agent's buy
  times, BOOST amounts, the quote moved, signers and the vault left after the last buy. The `migrations` step read
  migration transactions through Oct 26 for the BOOST and seed figures; no pool price was taken from them.
- Jupiter quotes on two live curve coins and one Oct 9 graduate: round-trip costs only; the live coins' prices were
  not kept. GeckoTerminal: the two quotes' prices Oct 3-16, and the mint and creation time of two live curves.
- No journal, shadow export or bot output was opened; the SOL controls are public migrations, not the bot's coins.
  Nothing new for research/EXPOSURE_LOG.md.
