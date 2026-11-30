# Copying US politicians' disclosed stock trades: the plan, fixed before any return was computed (Nov 30, 2026)

The owner asked what else could work besides the memecoin rule and is interested in "political info". US Congress
members must disclose their stock trades under the STOCK Act, up to 45 days after the trade. Apps and two ETFs (NANC,
KRUZ) copy them. The question: does a FOLLOWER who buys when a disclosure becomes PUBLIC (not when the politician
traded) beat simply holding SPY, after costs?

Written before any price was downloaded and before any return was computed. At this point only the disclosure
files had been read (names, dates, assets, amounts), to learn their format and span. Nothing below changes once
returns are computed; anything added later is marked as an amendment, with the reason and what had been seen.

## Rules

Public, keyless files only, at a gentle pace (about one request a second). No accounts, logins, keys, payments,
brokers or trades. Downloads stay in a scratch folder; the repo gets scripts, counts and small cleaned tables with no
personal details beyond a member's name, chamber and the disclosed trade. Nothing here touches the memecoin bot.

## Data

1. **House disclosures (primary source).** The House Clerk's yearly index
   (`https://disclosures-clerk.house.gov/public_disc/financial-pdfs/<YEAR>FD.zip`: name, filing type, filing date,
   document id) and every electronic Periodic Transaction Report it lists
   (`https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/<YEAR>/<id>.pdf`), 2015 to the data end (late Nov 2026):
   5,722 electronic reports. 2,031 paper reports (scanned images, no text; about a quarter of all reports, most of them
   before 2019) can't be read without OCR and are counted as a gap, not parsed. Each trade gives the transaction date;
   the index gives the filing date.
2. **Senate disclosures (mirror).** The Senate Stock Watcher's public mirror
   (`https://raw.githubusercontent.com/timothycarambat/senate-stock-watcher-data/master/aggregate/all_daily_summaries.json`):
   1,442 reports with the date the Senate received each and its trades, 2012 to March 2021. Its original S3 bucket
   and the House Stock Watcher's are gone (403). The Senate's own site needs an agreement click-through and session
   cookies, so it is not used: **after March 2021 the sample is House only**, and the scored years are House only.
3. **Prices.** Yahoo Finance's public chart endpoint (daily open, close, volume, dividend- and split-adjusted close;
   keyless). Stooq, the first choice, now answers with a JavaScript bot check and is not used. A second source checks
   a sample: Nasdaq's public historical endpoint (10 years, split-adjusted, no dividends), compared on the same days.
4. **Sectors.** Nasdaq's public stock screener (one file: each listed stock's sector today).
5. **Context only:** NANC and KRUZ (launched Feb 2023) and SPY since launch.

## Which trades

- **Stocks only:** asset code [ST] (or no code, in early filings before codes existed; the Senate's "Stock"), a ticker
  in the filing, and a price series that passes three checks: Yahoo calls it an equity, its first trade is before
  the disclosed trade, and its name shares a word with the filing's asset name. Tickers reused by another company
  (e.g. "FB" is now an ETF) fail these checks. Options, funds, bonds and Treasuries are left out (counted).
- **Renamed companies:** a hand-made list maps an old ticker to the new one only where the filing's asset name and a
  public rename agree (e.g. Facebook FB -> META). It is built from the list of failed tickers by trade count, before
  any return is computed, and saved as `aliases.csv`.
- **Duplicates:** an amended filing repeats trades; the same member, ticker, trade date, type and amount counts once,
  at its earliest filing date.
- **A signal:** one member's disclosed purchases of one ticker in one filing day = one buy signal (the follower can
  act once). Its amount is the largest disclosed range among them; its delay is the filing date minus the latest
  trade date. A signal with a trade date after its filing date or more than 2 years before it is a typo (counted,
  dropped).
- **Survivorship (unavoidable here):** Yahoo has no history for most delisted tickers. Trades with no usable series
  are counted and reported as a share; the bias can go either way (takeovers pay, bankruptcies don't).

## The follower

- **Buys** at the open of the first trading day after the filing date (a person who checks a tracker each evening),
  equal dollars in every signal.
- **Holds** 21, 63, 126 or 252 trading days (1, 3, 6, 12 months) and sells at that day's open. A series that ends
  early is sold at its last open.
- **Returns** are total returns (dividends reinvested): the open times Yahoo's adjusted-close / close ratio.
- **Costs:** a zero-commission broker; 0.10% a side for the spread and slippage (0.20% a round trip). Stress check
  (not a variant): 0.50% a side. Taxes and currency conversion are left out of the backtest and discussed in the
  write-up (both favour the index holder).
- **The portfolio a follower would really hold:** every open signal at its buy-and-hold value (equal dollars at each
  buy, no rebalancing); on days with no open signal the money sits in SPY. Daily, then monthly returns.

## Benchmark and null

- **Benchmark:** SPY, total return, over the same days (open to open). The SPY holder pays no cost.
- **Null:** for each signal, 20 random stocks from the same sector (Nasdaq's sector today) and the same size fifth,
  bought and sold on the same days with the same costs. Size = the median daily dollar volume over the 63 trading
  days before the buy, ranked into fifths among all stocks in the price set that day. The pool is every stock in the
  price set (all tickers any member disclosed) priced on both days, other than the stock itself. If fewer than 5
  qualify, the size fifth alone, then any stock (counted). The null portfolio holds those draws (1/20 each) the same
  way. It answers whether the picks beat stocks like them, or just rode a sector.

## Strategies and variants

The follower copies **purchases** (a beginner can't easily short, so "purchases only" is the base rather than a
filter). Four filters on purchases, and one test of sales:

| Code | Signals | Rule (known on the buy day) |
|---|---|---|
| B | all purchases | every buy signal |
| F1 big | large trades | the disclosed range starts at $50,001 or more |
| F2 cluster | several members | another member disclosed a purchase of the same ticker in the 30 days up to this filing date |
| F3 quick | short delay | filed 14 days or less after the latest trade |
| F4 winners | members with a record | the member's own earlier buy signals, entered in the 3 years before and already exited at this horizon, number 5 or more and beat SPY on average after costs |
| S sales | disclosed sales | "long SPY, short the sold stock" after the sale's disclosure (does a sale warn?) |

The committee filter (members whose committees oversee the company's industry) is dropped: the disclosures don't
carry committee seats, and adding a historical seats-by-industry map would be a project of its own.

6 strategies x 4 holds = **k = 24 variants**.

## The bar

The test statistic is the follower portfolio's **mean monthly return over SPY**, net of costs. Its P is the share
of 10,000 block-bootstrap resamples of months (blocks of 3 months, seed 20261129) whose mean is 0 or below. A variant
is a **candidate** only if, on the fitting years, both (a) its mean monthly excess over SPY is above 0 with
P < 0.05 / 24 = 0.0021 and (b) its mean monthly excess over its null portfolio is above 0 with P < 0.0021.

## The time split

- **Fitting years:** filings before 2024-12-01, months through Nov 2024 (positions still open then stop counting at
  the cut).
- **Scored once:** filings from 2024-12-01 to the data end (Nov 2026, the latest two years), months Dec 2024 on,
  using only signals filed in that window (positions from earlier filings are left out).
- A candidate **holds** if, on the scored years, (a) and (b) are above 0 with P < 0.05 / (number of candidates).
  All 24 variants are shown on the scored years whatever the fit said, but only candidates can pass. If no variant is
  a candidate, the answer is "no filter found an edge", whatever the scored years show.
- Power is low on the scored years at 6-12 months (one or two independent stretches); this is said in the results.

## What gets measured (no bar; reported for every strategy)

1. **Trade date vs disclosure date:** the delay (median, quartiles); an "insider-timed" copy that buys at the open
   after the latest trade date instead, same holds; each signal's return over SPY between the two buys; and the share
   of the insider-timed excess that is gone by the public date.
2. **The follower's excess over SPY:** per trade (mean, median, share that beat SPY, intervals from resampling months
   of entry in 3-month blocks) and per month (mean, share of months that beat SPY, annual excess, the worst stretch
   of the follower against SPY: largest drop of follower wealth / SPY wealth, with dates).
3. **Year by year** (did it fade once apps made it popular? Trackers such as Quiver and Unusual Whales spread from
   2020; the ETFs launched Feb 2023).
4. House vs Senate, and the 0.50% cost stress, as checks.
5. NANC and KRUZ since launch against SPY (context: the live, fee-paying version of the idea).

## Amendment 1, Nov 30 ~02:09 UTC (after the first full run printed its one-line verdict)

What had been seen: the first run's last line, "no filter found an edge, candidates: []", and warnings that the
sales test's 12-month portfolio had a day below -100%. No table, mean, P or year was read. A data check (prices
only, no strategy returns) then found broken series in the price set: illiquid over-the-counter stocks quoted at
fractions of a cent (AOZOF from $0.00001 to $0.0009 in a day; AEXAY +519,900%) and bad stitches of a company's old
and new shares (CHRD +22,525% in a day across Oasis Petroleum's 2020 bankruptcy). The plan's one-day spike rule
misses these. Two data rules, applied the same way to the follower, the insider-timed copy and the null:

1. **Liquidity floor:** a stock can be bought (by the follower or drawn by the null) only if its median daily dollar
   volume over the 63 trading days before the buy is $1 million or more. Below that, the 0.10% cost isn't realistic
   anyway. The null's size fifths are then ranked among the stocks that pass the floor.
2. **Broken stitches:** a single-day move of more than 10x up or down ends the earlier part of that series (its
   prices before the jump are dropped as a different record).

Signals and null draws removed by each rule are counted. The first run's results file is kept unread
(results_first_run.json in the scratch folder) and its verdict is reported beside the corrected one. (It was read
only after the final run, for RESULTS.md's run-to-run comparison.)

## Correction, Nov 30 ~02:12 UTC (found after the amended run's tables had been read)

The null's pool held every symbol in the price set, including 293 ETFs and 27 mutual funds that members had
disclosed, where the plan says "random stocks". The pool (and the size fifths) now hold stocks only. This is a fix
of the code to match the plan, not a new rule, but it was found after reading results, so the amended run's
numbers before the fix are reported beside the fixed ones in RESULTS.md.

## Correction 2, Nov 30 ~02:20 UTC (also found after the tables had been read)

The Senate mirror leaves the asset type blank for its 2014 filings. The code treated a blank type as "not a stock"
for the Senate but as "no code yet" for the House, where the plan says early filings without a code count. Senate
rows with a blank type and a ticker now count like the House's (the price checks still decide). This adds 2014
Senate trades to the fitting years (166 Senate buy signals). Six failed tickers that crossed the review's 5-row
line only because of these rows were reviewed the same way (three renames, three takeovers; marked in
aliases.csv).

## Not in this test

No live or paper trading, no accounts; nothing is built. The write-up describes what a practical version would need
(a brokerage account where the owner lives), without assuming the owner's country.
