# Copying company insiders' open-market purchases: the plan, fixed before any return was computed (Nov 30, 2026)

Company insiders (officers, directors, owners of 10% or more) must report their trades in the company's stock to the
SEC within 2 business days (Form 4, since August 2002). Studies found that their purchases predict returns:
Lakonishok & Lee (2001), Jeng, Metrick & Zeckhauser (2003), and Cohen, Malloy & Pomorski (2012, "Decoding Inside
Information"), who split insiders into "routine" and "opportunistic". The question: does a FOLLOWER who buys after
the filing becomes public beat holding SPY, and random similar stocks, after costs, on years the rules weren't tuned
on? And did it survive publication?

Written at about 15:55 UTC, before any price was downloaded and before any return was computed. At this point only a
few listing pages had been opened (to learn their format, columns and span: filing times, trade dates, tickers,
titles, amounts). Nothing below changes once returns are computed; anything added later goes in the Amendments
table at the end, with the time and whether it came before any of its data was read.

## Rules

Public, keyless sources only, gently (one request every 1-3 seconds), with a generic User-Agent and no name, email
or contact. No accounts, logins, keys, payments, brokers or trades. Raw downloads stay in a scratch folder (each
source in its own new folder) and are deleted at the end; the repo gets scripts, counts, small tables and docs.
Nothing here touches the memecoin bot or its data.

## Data

1. **Insider trades: OpenInsider (openinsider.com), not the SEC.** The SEC's Form 3/4/5 data sets refused a generic
   User-Agent (HTTP 403 on 2026-11-30 15:48 UTC; the SEC asks automated clients to declare a contact, which this
   project never sends). OpenInsider republishes every Form 4 without a login; its robots.txt blocks only three named
   SEO crawlers. Its screener lists one row per insider per filing (several transactions in one filing combined): the
   filing's acceptance date and time, the earliest trade date, ticker, company name, insider name and SEC id (CIK,
   from the link), title, trade type, average price, shares, shares owned after, the change in holdings (%), the
   dollar value, and the link to the filing on sec.gov. Its four performance columns (1 day to 6 months after) are
   **dropped by the parser and never read**. Downloaded by calendar month of filing, 5,000 rows a page:
   - purchases ("P - Purchase"), filings from Jul 2003 (where OpenInsider starts) to the data end (late Nov 2026);
   - sales ("S - Sale"), the same span, used **only** to classify insiders as routine or opportunistic (no sale is
     traded or scored).
2. **Prices:** Yahoo Finance's public chart endpoint (daily open, close, volume, dividend- and split-adjusted close;
   keyless), from Jan 2003, as in round 5's politicians study (whose scripts are reused). A sample (SPY and 10 random
   tickers) is checked against Nasdaq's public historical endpoint.
3. **Sectors:** Nasdaq's public stock screener (each listed stock's sector today; "Unknown" for others).

## Which trades

- **Purchases only:** trade type "P - Purchase", price above 0, shares above 0. (Code P is an open-market or
  private purchase; grants, option exercises and gifts have other codes and are not used.)
- **Typos:** a trade date after the filing date, or more than 2 years before it, is dropped (counted).
- **Duplicates:** amended filings and joint filings repeat a transaction. The same insider, ticker, trade date,
  shares and price counts once, at its earliest filing.
- **Stocks with honest prices:** the ticker as filed is matched to a Yahoo series that must be a stock (EQUITY),
  must have traded on or before the trade date, and must carry the same company's name (the politicians study's
  name check against the filing's company name). Tickers reused by another company fail. Renamed companies: the
  failed tickers with the most purchase filings (at least the top 60) are reviewed by hand and mapped to a new
  ticker only where a public rename and the names agree (`aliases.csv`), before any return is computed.
- **Data rules carried over from the politicians study (its amendment 1):** a stock can be bought (by the follower
  or drawn by the null) only if its median daily dollar volume over the 63 trading days before the buy is $1 million
  or more; a single-day move of more than 10x either way ends the earlier part of a series (a bad stitch of two
  records); a lone one-day spike of 3x or more that fully reverses the next day is blanked.
- **Survivorship (unavoidable here):** Yahoo has no history for most delisted or acquired companies. Filings with
  no usable series are counted and reported by year. The null comes from the same surviving set, so the comparison
  with random similar stocks is fairer than the comparison with SPY.

## The follower

- **When it buys:** at the open of the first trading day that starts at least 30 minutes after the filing's
  acceptance time (taken as US Eastern time, EDGAR's clock): a filing accepted before 09:00 on a trading day is
  bought at that day's open, any other at the next trading day's open.
- **A signal:** one company on one buy day, for one variant (several qualifying filings for the same company with
  the same buy day are one signal). **Repeat rule:** a company the variant already bought in the previous 30
  calendar days is not bought again (it stops one fund's daily filings from filling the portfolio). Equal dollars in
  every signal.
- **Holds** 21, 63, 126 or 252 trading days (1, 3, 6, 12 months) and sells at that day's open. A series that ends
  early is sold at its last open and the money sits in SPY until the planned exit.
- **Returns** are total returns (dividends reinvested): the open times Yahoo's adjusted-close / close ratio.
- **Costs:** 0.10% a side (spread and slippage, a zero-commission broker). **Stress check** (not a variant): 0.50% a
  side on small companies (the two smallest size fifths, below) and 0.10% on the rest. Taxes and currency conversion
  are left out of the backtest and discussed in the write-up.
- **The portfolio a person could hold:** every open signal at its buy-and-hold value (equal dollars at each buy, no
  rebalancing); on days with nothing open the money sits in SPY. Daily, then monthly returns.

## Benchmark and null

- **Benchmark:** SPY, total return, over the same days (open to open). The SPY holder pays no cost.
- **Null:** for each signal, 20 random stocks of the same sector (Nasdaq's, today) and the same size fifth, bought
  and sold on the same days with the same costs. Size = the median daily dollar volume over the 63 trading days
  before the buy, ranked into fifths among the stocks in the price set that pass the liquidity floor that day. The
  pool is every stock in the price set (every company with an insider purchase in the data and a usable series),
  priced on both days, other than the stock itself. If fewer than 6 qualify: the size fifth alone, then any stock
  (counted). The null portfolio holds those draws (1/20 each) the same way.

## Variants (purchases only)

Five from the brief and the literature, and four filters of my own on top of "all purchases":

| Code | Variant | Rule (known on the buy day) |
|---|---|---|
| A | all purchases | every purchase filing |
| C | cluster | this filing makes 3 or more different insiders of the company with purchase filings accepted in the 30 calendar days up to it (two rows with the same trade date, shares and price count as one insider: a group reporting one trade) |
| E | CEO/CFO | the insider's title names the CEO or CFO (CEO, CFO, Chief Executive, Chief Financial; co- and interim included) |
| L | large | the filing's purchases are worth $100,000 or more |
| O | opportunistic | Cohen-Malloy-Pomorski: at the start of each calendar year Y, an insider (by SEC id) who made an open-market purchase or sale in each of the years Y-3, Y-2 and Y-1 is "routine" if some calendar month had a trade in all three of those years, else "opportunistic"; this variant buys the opportunistic insiders' purchases. The data starts in Jul 2003, so it begins with 2007 (classified on 2004-2006) |
| F1 | small companies | the stock is in the two smallest size fifths on the buy day (still above the liquidity floor) |
| F2 | after a drop | over the 63 trading days before the buy (opens, up to the day before), the stock lagged SPY by 10 points or more |
| F3 | big stake | the purchase raised the insider's holdings by 20% or more ("New" positions count) |
| F4 | first in a year | the insider made no other purchase of this company in the 365 days before this filing's trade date |

9 strategies x 4 holds = **k = 36 variants**.

## The bar

The test statistic is the follower portfolio's **mean monthly return over SPY**, net of costs. Its P is the share
of 10,000 block-bootstrap resamples of months (blocks of 3 months, a fixed seed) whose mean is 0 or below. A variant
is a **candidate** only if, on the fitting years, both (a) its mean monthly excess over SPY is above 0 with
P < 0.05 / 36 = 0.00139 and (b) its mean monthly excess over its null portfolio is above 0 with P < 0.00139.

## The time split

- **Fitting years:** filings 2004-01-01 to 2018-12-31, months through Dec 2018 (positions still open then stop
  counting at the cut).
- **Scored once:** filings from 2019-01-01 to the data end (late Nov 2026), months Jan 2019 on, using only signals
  filed in that window.
- A candidate **holds** if, on the scored years, (a) and (b) are above 0 with P < 0.05 / (number of candidates).
  All 36 variants are shown on the scored years whatever the fit said, but only candidates can pass. If no variant is
  a candidate, the answer is "no variant found an edge", whatever the scored years show.
- **After publication:** Lakonishok & Lee (2001) and Jeng, Metrick & Zeckhauser (2003) were published before this
  data starts, so every year here is after them. Cohen, Malloy & Pomorski was published in 2012 (Journal of
  Finance; working paper 2010). Reported for every variant, with no bar: 2004-2011, 2012-2018 and 2019-2026.

## What gets measured (no bar; reported for every strategy)

1. **Per trade:** net excess over SPY and over the null (mean, median, share above 0, 90% intervals from resampling
   months of entry in 3-month blocks).
2. **As a portfolio:** a year over SPY, share of months that beat SPY, the worst stretch against SPY (largest drop
   of follower wealth / SPY wealth, with dates), and what $2,000 became against $2,000 in SPY (full sample and
   scored years).
3. **Trade date vs filing:** the delay (median, quartiles, share filed within 2 business days); an "insider-timed"
   copy that buys at the open after the filing's trade date instead; and each signal's return over SPY between the
   two buys (how much was gone before the public saw it).
4. **Practicality:** new buys a month, open positions on an average day, and the dollar size of each buy on $2,000.
5. **Year by year,** the three publication periods, and the cost stress.

A self-test runs the whole pipeline on synthetic prices with a planted edge before the real run (it must find it).

## Not in this test

No live or paper trading, no accounts; nothing is built. If a variant passes, RESULTS.md sketches a forward paper
test (what to record, how long, the bar) as a proposal only.

## Amendments

| When (UTC) | Change | Why | Before any of its data was read? |
|---|---|---|---|
| Nov 30 16:03 | Renamed companies are also found automatically: when a filing's ticker fails the checks, the latest ticker the same issuer (its SEC id, from the filing's sec.gov link) used in any later filing, purchase or sale, is tried, with the name check against any company name that issuer used. The hand review of the top failed tickers stays. | The OpenInsider rows carry the issuer's SEC id, which ties old and new tickers together more reliably than a hand list | Yes: only purchase listings had been parsed (no price, no return) |
| Nov 30 16:12 | Yahoo is refusing most requests (HTTP 429, "Too Many Requests", from 16:04 on; 8 symbols fetched). Prices are fetched in two passes: first the tickers listed today on Nasdaq's screener (as filed or as the issuer's latest ticker; about 4-5k of ~16k), then the rest. If the second pass cannot finish, the price set, for the follower and for the null alike, is the first pass plus whatever of the second was fetched in full alphabetical order (stated in RESULTS.md). The request pace is never raised and the User-Agent stays generic. | Yahoo usually has no history for delisted companies anyway (the politicians study: about 6% of usable signals were on stocks not listed today), so the first pass holds most of what can be priced | Yes: no price had been read |
| Nov 30 16:26 | Yahoo served only 14 symbols in 25 minutes (its limit is shared with other studies on this machine). The first pass (4,335 tickers listed today, plus SPY) is now fetched in a random order fixed by a seed (20261130), so whatever arrives is a random sample of listed companies. The price set is what has arrived by 21:00 UTC (or all of the first pass, if sooner); the 14 already fetched (alphabetical, A to AAD) stay in. Follower and null use the same set. | So that a partial download is still an unbiased sample | Yes: no price had been read |
| Nov 30 16:40 | A second, larger check on the scored years, added because the Yahoo sample will be small (about one stock a minute): Nasdaq's public historical quotes (keyless, generic User-Agent, about one request a second) for every purchase ticker listed today, plus SPY. Nasdaq keeps only 10 years (from Nov 28, 2016), split-adjusted, without dividends, so in this check every return (stocks, SPY, null) is price-only. Same filings, rules, variants, costs, null, bootstrap and bar; signals from filings on or after 2017-01-01; "fit" = 2017-2018 (too short to select candidates, shown only), scored = 2019 - Nov 2026, all 36 variants. The verdict stays the plan's (candidates from the Yahoo sample's 2004-2018 fit, scored on its 2019-2026). A variant that clears the bar only in this check is reported as "passed only in the Nasdaq check", not as a pass. | More companies on the years that matter most (after every paper), with a source that answers | Yes: no price had been read |
