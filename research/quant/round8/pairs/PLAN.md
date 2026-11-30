# Pairs trading (the Gatev, Goetzmann & Rouwenhorst distance method) on S&P 500 stocks and top crypto coins: the plan, fixed before any return was computed (Nov 30, 2026)

**Question.** Two stocks (or coins) that moved together for a year drift apart; bet on them coming back together.
After all costs (including the fee to borrow the stock you short, or the perpetual future's funding), on years not
used to look at the rule, does this make money beyond T-bills, and does it add anything to just holding SPY or BTC?

Background: Gatev, Goetzmann & Rouwenhorst (2006, "Pairs Trading: Performance of a Relative-Value Arbitrage Rule",
Review of Financial Studies; a working paper since 1999) found annualized excess returns of up to 11% for
self-financing portfolios of pairs in US stocks, 1962-2002. Do & Faff (2010, Financial Analysts Journal) found the
profits falling over time, and Do & Faff (2012) found most of what was left gone after trading costs.

Written before any price history was downloaded. Probes so far showed only counts and whether sources answer: the
committed S&P 500 membership file of the PEAD study (`../pead/members.csv.gz`) has 647 member tickers in Dec 1998 -
2003, 142 of them never members after 2004 (so the PEAD study's ticker checks don't cover them);
`fapi.binance.com` refuses this machine (HTTP 451) while `data-api.binance.vision` (spot) and `data.binance.vision`
(the archive) answer. Anything changed later goes in the Amendments table at the end, with the time and whether it was
decided before any of its data was read.

## 1. Rules for this work

Public, keyless sources only, about one request a second, User-Agent "research-script" (no name, email or contact).
No accounts, logins, keys, payments or trades; nothing is built. Raw downloads stay in the scratch folder
(`.../scratchpad/r8pairs/<source>/`), are never committed, and are deleted at the end. Blinding: nothing about
memecoins or pump.fun (excluded from the crypto universe by the fixed list in section 3), nothing about the memecoin
bot or its data.

## 2. Data

| What | Source | Span |
|---|---|---|
| S&P 500 membership, point in time | `../pead/members.csv.gz` (built from github.com/fja05680/sp500 plus Wikipedia's changes table; see `../pead/PLAN.md`) and, for current members, Wikipedia's "Date added" (`../pead/universe_tickers.csv`) | Dec 1998 - Nov 2026 |
| Ticker -> company | `../pead/` hand-reviewed ticker -> SEC CIK map (`mapping.usable()`); for tickers it does not cover, the name review below | |
| Stock prices | Yahoo Finance chart API, daily adjusted close (dividends and splits = total return), unadjusted close for share prices | Jan 1999 - Nov 27, 2026 |
| Industries | Fama-French 12 industries from the SEC SIC code (`../pead/companies.csv`; Ken French's `Siccodes12.zip`) | |
| SPY, ^IRX (13-week T-bill yield), BTC-USD, SOL-USD | Yahoo | |
| Crypto spot, daily | `data-api.binance.vision/api/v3/klines` (pairs still listed) and `data.binance.vision` monthly 1d kline files (delisted pairs) | Jan 2019 - Oct 31, 2026 |
| Crypto USD-M perpetuals, daily, and funding | `data.binance.vision` monthly 1d kline files and monthly fundingRate files (futures/um) | Sep 2019 - Oct 31, 2026 |

The crypto test ends on Oct 31, 2026: the archive's monthly perpetual and funding files end there (Binance's futures
API refuses this machine, and there are no daily funding files). The stock test ends on Nov 27, 2026 (the last
complete trading day).

## 3. Universes

**Stocks.**
- A company is counted once (share classes merged, as in the PEAD study: one CIK, priced from the ticker with the
  most member days that Yahoo has). It is a member on a day if one of its tickers is in the membership list that
  day, or, for a current member, the day is on or after Wikipedia's "Date added".
- **Tickers the PEAD map doesn't cover** (members only before 2004, and later tickers it found no SEC match for or
  dropped): used only if Yahoo has prices on their member days AND a hand review of names finds Yahoo's company
  (the chart reply's name field) to be the same company as the index member (from Wikipedia's changes table and
  public knowledge), decided before any return is computed; decisions and reasons in `ticker_review.csv`. A ticker
  reused by another company is dropped. These companies have no SIC code: left out of the same-industry variant
  (counted).
- **Eligible at a formation date:** a member on the formation's last day, with a real (not filled) Yahoo close on
  at least 247 of the formation's 252ish trading days, including its first and last day.
- **Survivorship bias that remains (unavoidable here):** Yahoo has no history for most companies that were taken
  over or went bankrupt, so those are missing from the formation sets; the share of member companies missing is
  reported by year. This likely flatters pairs trading: a takeover target that jumps, or a company that collapses,
  is a gap that never closes, and those losses are mostly missing. If something passes, this is the first caveat.
- Data checks (as in the PEAD study): days where Yahoo's adjusted return differs from close-plus-dividend by more
  than 3 points (broken spin-off adjustments) have their return set to 0 (`adjust_flags.csv`); a one-day move above
  10x up or down ends the earlier part of that series; moves above +-50% are listed and looked at by price only.

**Crypto.**
- Candidates: Binance spot pairs quoted in USDT whose base coin also has a USD-M USDT perpetual (symbol `XUSDT`,
  or `1000XUSDT` / `1MXUSDT` for low-priced coins; returns are the same).
- Excluded by base coin: stablecoins, fiat and gold or other pegged tokens; wrapped, bridged and liquid-staking
  tokens; leveraged tokens (UP/DOWN/BULL/BEAR); tokenized stocks (the lists of the round 6 momentum study,
  `../../round6/altmom/universe.py`, copied); pump.fun's token PUMP; any coin whose first Binance day is on or after
  2026-10-17; and **memecoins, by this fixed list**: DOGE, SHIB, PEPE, FLOKI, BONK, WIF, BOME, MEME, PEOPLE, TURBO,
  NEIRO, NEIROETH, SATS, 1000SATS, ORDI, RATS, PNUT, ACT, MOODENG, GOAT, BABYDOGE, DOGS, TRUMP, MELANIA, POPCAT,
  MEW, BRETT, SPX, FARTCOIN, PENGU, MOG, BAN, CHILLGUY, CHEEMS, BROCCOLI714, BROCCOLIF3B, TST, MUBARAK, KOMA, HIPPO,
  SLERF, NOT, ELON, AKITA, KISHU, SAMO, CAT, COQ, MYRO, PONKE, GIGA, SUNDOG, AIDOGE, LADYS, WEN, DEGEN, BANANAS31,
  PIPPIN, MEMEFI, ZEREBRO, FWOG, GRIFFAIN, AI16Z, VINE, JELLYJELLY, TUT, WHY, X, HMSTR, CATI, MAJOR, PEIPEI, WOJAK,
  TOSHI, MICHI, MANEKI, RETARDIO, MOTHER, DADDY, BODEN, TREMP, LUCE, NEIROCTO, and any base that is one of these
  after stripping a `1000`, `1M` or `1000000` prefix (e.g. 1000PEPE, 1MBABYDOGE). A coin in the universe listing (names
  only) that is plainly a memecoin but missing here is added by an amendment before any return is computed.
- **Eligible at a formation date:** spot closes on at least 362 of the formation's days, including its first and
  last day; and a perpetual whose first daily candle is on or before the formation's last day, with a close that
  day. Same-coin redenominations (a 5x-plus jump after a trading gap of 3 days or more) end the earlier part of the
  series.
- **The top 30:** the eligible coins ranked by mean daily spot quote volume (USDT) over the formation's last 90
  days; the 30 largest (all of them if fewer are eligible, as in early 2020). Delisted coins are in (from the
  archive files), so their crashes count (e.g. LUNA in May 2022). Renamed coins are not stitched (an old symbol
  ends; the new one needs 12 months of its own history).

## 4. Definitions (Gatev et al. 2006, as in the paper unless said)

- **Windows.** A new portfolio starts every month. Formation = the 12 calendar months before the trading start
  (stocks: NYSE days, about 252; crypto: UTC days, 365 or 366); trading = the next 6 calendar months. So up to 6
  portfolios overlap, each with a sixth of the money, as in the paper.
- **Normalized prices.** Each stock's (coin's spot) total-return price, set to 1 at the formation's first day.
- **Distance.** The sum of squared differences of two normalized price paths over the formation (SSD).
- **Pair choice (distance method).** Each stock is matched with the partner that has the smallest SSD; the unique
  pairs so formed are ranked by SSD; the top 20 (stocks) or top 10 (crypto) are traded. Pairs whose daily returns
  correlate above 0.995 in the formation (the same asset twice) are skipped.
- **Trading signal.** In the trading period the prices are normalized again to 1 at the formation's last close.
  The gap = the difference of the two normalized prices. sigma = the standard deviation of the formation-period gap.
  **Open** when the gap is wider than 2 sigma at a close: long the lower one, short the higher one. **Close** when
  the gap crosses back (changes sign or reaches 0). **One-day wait:** every trade is done at the close of the day
  after the signal (the paper's version that avoids bid-ask bounce; the no-wait version is shown as context only).
  A pair can open again after it closes. At the end of the trading period an open pair is closed ("did not
  converge"). If a leg's prices end (delisting, or no close for more than 5 days), the pair closes at the last
  close.
- **Positions and money (committed capital, as in the paper).** Each pair has a slot of $1 at the trading start.
  On opening, the slot's current value V goes long and the same V short; the slot's value moves with the long leg's
  gain minus the short leg's gain, minus costs. A closed slot earns nothing extra. The portfolio's daily return =
  the sum of the slots' daily profit / the sum of the slots' values the day before (all slots, open or not). A
  month's return compounds its days; **the strategy's monthly return is the average of the (up to 6) portfolios
  trading that month.**
- **Excess over T-bills.** The long and short legs offset, so the money behind each slot sits as collateral; as in
  the paper, the slots' profit is the excess return over the interest on that collateral (taken as the T-bill
  rate). A retail account is often paid little or nothing on that cash; that more pessimistic reading (profit minus
  the T-bill rate) is shown in the money section.
- **Employed capital (context).** The same profit divided only by the pairs that opened at least once in the
  portfolio's 6 months (the paper's second measure; it is not knowable in advance).
- **Cointegration version (Engle-Granger), stocks.** For each pair, log price A on log price B with a constant over
  the formation (OLS, both orderings); an ADF test (one lag, no constant) on the residuals; cointegrated if the
  smaller of the two t-statistics is below -3.36 (MacKinnon 2010, 5%, two variables, about 250 days). Pairs are
  tested in SSD order (the 5,000 lowest-SSD pairs at most), and the first 20 that pass are traded (the choice of
  Rad, Low & Faff 2016). The gap = log A - b log B - a with the formation's a and b (the ordering with the lower
  t-statistic); sigma = the residuals' standard deviation; open beyond 2 sigma, close when the gap crosses 0; same
  one-day wait, end-of-period and delisting rules; positions dollar-neutral (V long, V short) like the distance
  method, so only the pair choice and the signal differ.
- **Long-only half, stocks.** The distance method's pairs and signals, but only the lower (lagging) stock is bought
  with the slot's value V, and sold when the pair closes. Nothing is shorted.
- **Crypto legs.** Long the lagging coin on spot (spot close), short the leading coin's perpetual (perpetual close);
  the signal uses spot prices. The short receives (or pays) the actual funding: each funding event's rate times the
  short leg's value at the previous daily close, for events after the entry close and up to the exit close.

## 5. Costs (fixed now)

- **Stocks:** 0.05% a side commission plus 0.05% slippage (a market-on-close order) on each leg traded; the whole
  per-side cost doubles on a day the stock moved more than 4% close to close. **Borrow fee:** 0.5% a year on the
  short leg's value, charged every trading day (S&P 500 names are almost always "general collateral", about
  0.25-0.5% a year at institutions; retail brokers pass on similar or higher rates). Hard-to-borrow rates are not
  modeled (rare in the S&P 500; a limit).
- **Crypto:** spot 0.10% a side, perpetual 0.05% a side (taker fees), each plus 0.05% slippage; the whole per-side
  cost doubles on a day the coin moved more than 10%. Actual funding as above.
- **Stress check (not a variant):** all costs doubled and the borrow fee at 2% a year.
- Taxes and currency conversion are not modeled.

## 6. The variants (k = 5)

| # | Market | Rule | Pairs | Yardstick for the first test |
|---|---|---|---|---|
| V1 | S&P 500 | distance method | top 20 | T-bills (the slots' profit) |
| V2 | S&P 500 | distance method, pairs within the same Fama-French 12 industry only | top 20 | T-bills |
| V3 | top 30 Binance coins | distance method, spot long / perpetual short | top 10 | T-bills |
| V4 | S&P 500 | cointegration (Engle-Granger) | 20 | T-bills |
| V5 | S&P 500 | long-only half of V1 (buy the laggard only) | top 20 | **SPY over the same days** |

V5's yardstick is SPY, not T-bills: a long-only stock rule beats T-bills just by owning stocks, so the fair question
is whether it beats owning SPY on the same days. For V5 each open slot's daily profit is the stock's return minus
SPY's return that day (SPY uncosted); its plain return and its return against T-bills are shown too.

Context only (no verdict): the no-wait versions; employed-capital returns; the cost stress; the top 20 pairs'
returns before costs.

## 7. Nulls

1. **T-bills** (built into the excess return; for V5, SPY on the same days).
2. **Random pairs from the same universe, traded by the same rule.** For each variant, 1,000 draws: at every
   formation date, 20 pairs (crypto 10) drawn at random from all pairs of that date's eligible universe (V2: from
   same-industry pairs; V4: any pairs, each traded by the cointegration rule with its own fitted line; V5: the
   laggard of random pairs bought), traded with the same windows, signal, costs and accounting. Each draw gives its
   own monthly series. Random draws use seed 20261130.
3. **Holding SPY / BTC** as context: correlation of the monthly returns, and the strategy's alpha and beta from a
   regression on SPY's (BTC's) monthly excess return.

## 8. The bar and the time split

- **Stocks:** fitting years = the monthly returns of Jan 2000 - Dec 2014; scored years = Jan 2015 - Nov 2026.
  **Crypto:** fitting years = Jan 2020 - Dec 2022; scored years = Jan 2023 - Oct 2026.
- **No setting is tuned.** The rule is the paper's; every variant is fixed above. The fitting years are computed
  first and looked at (as a check that the code behaves like the paper's rule there); then the scripts are frozen
  (hashes in `frozen.json`, committed) and the scored years are computed once, with every portfolio that trades in
  them.
- **The statistic:** the mean monthly net return (V1-V4: the slots' profit after costs = the excess over T-bills;
  V5: the excess over SPY) over the scored months.
- **P (time):** the share of 10,000 block-bootstrap resamples of the scored months (moving blocks of 6 months, drawn
  with replacement to the same length; seed 20261130) whose mean is 0 or below.
- **P (random pairs):** (1 + the number of the 1,000 random-pair draws whose scored-years mean is at least the
  strategy's) / 1,001.
- **A variant passes** if its scored-years mean is above 0 with P (time) < 0.05 / 5 = 0.01 AND P (random pairs) <
  0.01. If none passes, the answer is no.

## 9. What gets reported

1. By variant: the monthly net return (committed and employed capital), yearly returns, by era (stocks: 2000-2002,
   inside the paper's sample; 2003-2006, after its sample, before publication; 2007-2014; 2015-2026 (scored);
   crypto: fitting and scored), the worst month, the worst drawdown, the share of months up.
2. Trades: round trips a year, mean holding days, the share of trades that never converged (closed at the period's
   end or by a delisting), the return per trade, the share of trades that made money, pairs that never opened.
3. Before costs, after costs, and the cost stress; costs and funding (crypto) and borrow fees (stocks) as yearly
   drags.
4. Correlation with SPY (stocks) or BTC (crypto) and the alpha/beta regression, scored years.
5. **Money on $2,000** at the start of the scored years: the strategy's slots' profit plus T-bill interest on the
   collateral, and the retail reading (no interest on the cash); against holding SPY (stocks), BTC and SOL (crypto),
   T-bills, staking SOL (about 5% a year) and the memecoin rule (about -5% a trade, from the brief; no bot data is
   opened). **What a small account can run:** the share prices of the stocks traded (how many pairs $700-$2,000 can
   hold in whole shares, since most brokers don't short fractional shares), the usual $2,000 minimum equity for a
   margin account (needed to short), and Binance's minimum order sizes for the coins.
6. Data coverage: eligible stocks per year and the member companies missing from Yahoo; the crypto universe's coins
   per year (names and counts).
7. A synthetic self-test before scoring: the code must find planted mean-reverting pairs among random walks and
   profit from them before costs, and must not profit from pure random walks before costs.
8. If something passes: a sketch of a forward paper test (what to record, how long, the bar). Proposed only.

## Amendments

| When (UTC) | What changed | Before any of its data was read? |
|---|---|---|
| Nov 30 ~20:40 | **1. A redenomination splits a coin into two assets instead of dropping the earlier part.** "Ends the earlier part of the series" is made precise: the part before the gap becomes its own asset that stops at its last close (an open pair closes there), and the part after it is a new asset that needs its own 12 months. Reason: Binance's LUNAUSDT symbol holds old LUNA (crashed May 2022) and then new LUNA; dropping the earlier part would have deleted the LUNA crash, a survivorship bias. | Yes: decided from symbol names and the round 6 study's notes; no crypto price had been read. |
| Nov 30 ~23:00 | **2. Gaps in Binance's perpetual archive.** The monthly perpetual files miss Feb 26-28, 2022 for most coins (BTC's is complete), so the rule "a perpetual with a close on the formation's last day" emptied the Mar 2022 universe. A perpetual now counts if it has a close on that day or within the 5 days before it (the same 5-day carry-forward the plan uses for prices). Also noted (no change): the archive's perpetual history starts in Jan 2020, so the first crypto portfolio (Jan 2020) has no coins, and Feb 2020 has 10 coins, rising to 28 by Sep 2020 and 30 from Oct 2020; these are fitting months. The memecoin list needed no additions: the 151 coins that ever enter the top 30 were checked by name (`crypto_checks.json`). | Yes: found by a data check on file dates and universe counts; no strategy return had been computed. |
| Nov 30 ~23:10 | **3. A slot can't lose more than it holds.** The plan's accounting let a pair's loss grow without limit: shorting BNB in Dec 2020 - Apr 2021 (it rose about 10x) lost 9.9 times the slot's money, and some months came out below -100%. No account works that way: a margin call or a liquidation closes the position first. New rule, for every variant and the random pairs alike: if a slot's value reaches zero or below at a close, its pair is closed there, the slot is set to zero (the loss is the whole slot) and it stays empty for the rest of the period. | **No**: noticed in the crypto fitting-years output (Feb 2020 - Dec 2022), which the plan allows to be looked at. The scored years had not been computed; the stock fitting years had not been run. |
