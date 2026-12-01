# Month-of-year folklore ("sell in May", "Uptober", "avoid September", Santa rally, January): results

Scored once on Dec 1, 2026 (02:11 UTC), after the plan (PLAN.md) and every frozen choice (frozen.json) were
committed. Nothing about memecoins, pump.fun or the bot was read or used.

## The answer

1. **No. None of the 5 month rules beat just holding, after costs, on years not used to pick anything.** 0 of 5
   passed (the bar was P < 0.01; the closest test had P = 0.74). A "best 6 months" rule fitted on older years
   failed too.
2. **Stocks: "sell in May" cost a lot of money.** $2,000 put in SPY in Nov 2002 and held became **$26,410** by Oct
   2026. Sitting in T-bills every May-October turned it into **$10,821**. The summer months kept rising (about
   +0.8% a month, against +1.1% in winter). It was not even safer per unit of risk: Sharpe 0.56 against 0.70.
3. **The Santa rally is the one that looks a bit real, and it is still useless.** Since 1993 SPY rose in **70%** of
   the 33 Santa windows (the last 5 trading days of December plus the first 2 of January): +0.8% on average,
   against +0.3% for any 7 days. That gap is within luck (P = 0.23). Holding only those days turned $2,000 into
   **$5,678**; holding SPY all year made **$60,967**. January was an ordinary month (+0.8%, like the rest).
4. **Crypto has had far too few Octobers to know anything.** In the 5 test years (Dec 2021 - Nov 2026) each month
   came up only 5 times. BTC rose in **4 of 5 Septembers** (the "September dip" did not show up) and in 3 of 5
   Octobers. The good months of 2010-2021 had no link to the good months since (correlation -0.14). "Sell in May"
   on BTC made **$2,571** against **$2,090** for holding. But random months in and out did about as well: the
   middle random result was $2,439, and 47% of random versions did at least as well. On ETH it ended a bit ahead
   ($779 against $718) with worse risk; on SOL it lost ($599 against $695).
5. **Why some crypto rules "beat holding": T-bills beat crypto in these years.** $2,000 in T-bills became $2,415;
   in BTC $2,090, ETH $718, SOL $695 (staked SOL ~$887). Any rule that sat in cash often looked good, whatever the
   month. SPY made $3,440. These rules trade twice a year, so they lose far less than the memecoin rule (about -5%
   a trade), but none beat holding SPY.

**What it means for the owner.** The month sayings are stories told about a handful of past years. Crypto has had
only 7 to 17 Octobers in its whole life (5 in the test years), and the "good" months keep changing. For stocks, the
sayings were checked on 24 to 33 years after they were published, and skipping the "bad" months mostly meant missing
gains. When you hear "Uptober" or "sell in May", it is fine to ignore it.

**Next action for you: none.**

---

## How it was done

- **Rules, as the sayings state them (nothing fitted):** T1 crypto "sell in May" (BTC, ETH, SOL in Nov-Apr,
  T-bills May-Oct); T2 crypto "Uptober + Q4" (in Oct-Dec, T-bills Jan-Sep); T3 crypto "avoid September" (T-bills
  in September only); T4 SPY Halloween (in Nov-Apr, T-bills May-Oct; Bouman & Jacobsen 2002); T5 SPY year-end
  window (in from the close of December's 6th-to-last trading day to January's last close: Hirsch's Santa Claus
  rally plus the January effect). Switches at a month's last close. Each source is in PLAN.md, section 1.
- **Scored years:** crypto Dec 2021 - Nov 2026 (Binance daily closes); SPY Halloween Nov 2002 - Oct 2026 (after
  the paper's Dec 2002 issue); SPY year-end window Feb 1993 - Nov 2026 (all after Hirsch 1972 and Rozeff & Kinney
  1976). Earlier years are shown as context, without a verdict.
- **Costs and cash:** crypto 0.15% a side (0.10% fee + 0.05% slippage), SPY 0.03% a side, charged on every switch.
  Idle money earns T-bills (Ken French's 1-month T-bill; the Treasury's 4-week rate for Oct-Nov 2026). Crypto with
  idle cash at 0% is a sensitivity.
- **The bar (k = 5, P < 0.05/5 = 0.01), all three needed:** (1) more yearly growth than holding, (2) a better Sharpe
  than holding, both by a paired block bootstrap of monthly returns (12-month blocks, 10,000 resamples, one-sided);
  (3) better than random months: 10,000 random placements of the rule's own in-stretches (same number, same
  lengths, same time in the market); P_rand = the share of random versions at least as good (uncentred). A crypto
  test had to pass on each of BTC, ETH and SOL.
- **Also reported (no verdict):** F1, the 6 best calendar months fitted on early years (crypto: BTC 2010-2021 gave
  Feb, Apr, May, Oct, Nov, Dec; stocks: the US market 1926-2002 gave Jan, Jun, Jul, Aug, Nov, Dec); October alone,
  the Santa days alone, January alone; the rule's window shifted by 0-11 months; zero costs; other bootstrap blocks.

## Results: the 5 tests (scored once)

$ = what $2,000 at the start became, after costs. "Random" = the middle result of 10,000 random-month versions.

| Test | Asset | Rule | Hold | Random | Sharpe rule / hold | Worst fall rule / hold | Time in cash | P_ret / P_sharpe / P_rand | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| T1 sell in May | BTC | $2,571 | $2,090 | $2,439 | 0.23 / 0.21 | -51% / -72% | 50% | 0.32 / 0.40 / 0.47 | no evidence |
| | ETH | $779 | $718 | $1,483 | -0.23 / 0.02 | -80% / -79% | 50% | 0.48 / 0.75 / 0.78 | |
| | SOL | $599 | $695 | $1,490 | 0.12 / 0.26 | -89% / -96% | 50% | 0.53 / 0.73 / 0.77 | |
| T2 Uptober + Q4 | BTC | $1,982 | $2,090 | $2,465 | 0.00 / 0.21 | -50% / -72% | 75% | 0.50 / 0.72 / 0.66 | no evidence |
| | ETH | $1,257 | $718 | $1,937 | -0.24 / 0.02 | -62% / -79% | 75% | 0.24 / 0.74 / 0.73 | |
| | SOL | $1,198 | $695 | $1,963 | 0.10 / 0.26 | -79% / -96% | 75% | 0.28 / 0.63 / 0.68 | |
| T3 avoid September | BTC | $1,727 | $2,090 | $2,005 | 0.14 / 0.21 | -72% / -72% | 8% | 0.92 / 0.99 / 0.83 | no evidence |
| | ETH | $779 | $718 | $820 | 0.04 / 0.02 | -79% / -79% | 8% | 0.33 / 0.36 / 0.67 | |
| | SOL | $454 | $695 | $1,077 | 0.18 / 0.26 | -96% / -96% | 8% | 0.87 / 0.97 / 1.00 | |
| T4 Halloween | SPY | $10,821 | $26,410 | $9,070 | 0.56 / 0.70 | -35% / -55% | 51% | 0.97 / 0.80 / 0.32 | no evidence |
| T5 year-end window | SPY | $5,631 | $60,967 | $5,861 | 0.16 / 0.60 | -19% / -55% | 90% | 1.00 / 0.96 / 0.56 | no evidence |

Each rule switched twice a year: 11 switches for crypto (cost $15-$47 in all on $2,000), 48 for T4 ($71), 66 for T5
($74). Among the 12 ways to place the same window in the year, the folklore's window ranked: T1 4th (BTC), 10th
(ETH), 11th (SOL); T2 8th-10th; T3 7th-10th; T4 3rd. None was the best placement.

**Reported without a verdict.** F1 crypto (Feb, Apr, May, Oct, Nov, Dec): BTC $1,799, ETH $849, SOL $252 (31
switches). F1 stocks (Jan, Jun-Aug, Nov, Dec): $10,194 against $26,410. October only: BTC $3,135, ETH $2,267, SOL
$3,301 (in cash 92% of the time while crypto went nowhere or fell; random single months did about as well, P_rand
0.18-0.44). Santa days only: $5,678; January only: $5,247 (SPY held: $60,967). Zero costs, crypto cash at 0%,
1- and 3-month blocks and whole rule-years change no verdict (for the 5 tests every P stays at 0.23 or above;
TABLES.md section 3).

## Average return by calendar month (how few years each rests on)

Simple monthly returns. n = the number of years behind each number. Full tables (median, share of years up, early
vs late) in TABLES.md section 6.

| Month | BTC 2010-2026 (n) | BTC test years (5) | ETH 2015-2026 (n) | SOL 2020-2026 (n) | SPY 1993-2026 (n) | US market 1926-2026 (n) |
|---|---|---|---|---|---|---|
| Jan | +8.7% (16) | +4.7% | +27.4% (11) | +47.2% (6) | +0.8% (33) | +1.5% (100) |
| Feb | +13.1% (16) | +4.8% | +24.4% (11) | +28.8% (6) | +0.0% (34) | +0.6% (100) |
| Mar | +10.1% (16) | +8.9% | +24.5% (11) | +18.6% (6) | +1.0% (34) | +0.6% (100) |
| Apr | +32.4% (16) | -0.6% | +17.7% (11) | +13.0% (6) | +2.0% (34) | +1.4% (100) |
| May | +17.5% (16) | -0.8% | +30.1% (11) | -7.0% (6) | +1.2% (34) | +0.7% (100) |
| Jun | +5.3% (16) | -10.5% | -8.7% (11) | -8.4% (6) | +0.4% (34) | +1.0% (100) |
| Jul | +8.3% (16) | +7.1% | +11.2% (11) | +13.7% (6) | +1.4% (34) | +1.7% (101) |
| Aug | -0.2% (17) | -3.2% | +9.6% (11) | +31.5% (6) | +0.1% (34) | +1.2% (101) |
| Sep | -2.7% (17) | +4.0% | -8.6% (12) | +5.2% (7) | -0.5% (34) | -0.8% (101) |
| Oct | +24.5% (17) | +6.8% | +3.8% (12) | +7.9% (7) | +1.6% (34) | +0.4% (100) |
| Nov | +31.0% (17) | -2.1% | +1.9% (12) | +2.3% (7) | +2.3% (34) | +1.8% (100) |
| Dec | +10.1% (16) | -3.5% | +5.9% (11) | -4.5% (6) | +1.0% (33) | +1.6% (100) |

- **Crypto's history is tiny.** BTC has had 17 Octobers and 17 Septembers in all (2010-2026), 10 on Binance (2017-
  2026); ETH 12; SOL 7; the test years hold 5 of each. BTC's averages are pulled by a few huge early months
  (Nov 2013 +451%, Apr 2011 +346%, Oct 2010 +211%): the medians are much smaller (Oct +11%, Nov +8%, Apr +10%).
- **No month pattern can be told apart from chance.** A test that all 12 months share one distribution: BTC P = 0.46,
  ETH 0.50, SOL 0.84, SPY 0.41 (the century of US stocks: 0.035, mostly a weak September). How well 2010-2021's
  month averages lined up with 2021-2026's: BTC -0.14, ETH +0.03, SOL -0.05 (0 = no link).
- **September is the one month that is weak nearly everywhere:** -0.8% for US stocks over 101 years, -0.5% for SPY,
  -2.7% for BTC over 17 years. But it is one month in twelve, small, and BTC broke it in 4 of the last 5 years.

## Before and after publication (context, no verdict)

- **Halloween** was better on risk before the paper: US market 1926-2002, Sharpe 0.45 against 0.39 for holding,
  the best of the 12 placements, P_rand 0.033 (in-sample: the paper's own US years end in 1998). After it: 0.56
  against 0.71, 3rd of 12; the US market, Nov 2002 - Sep 2026, says the same ($11,165 against $28,551).
- **The Santa rally faded after Hirsch published it in 1972.** 1926-1971: up in 80% of 45 years, +1.75% against
  +0.22% for any 7 days (P = 0.0001). 1977-2026: up in 70%, +0.96% against +0.31% (P = 0.06). SPY 1993-2026: 70%,
  +0.81% against +0.28% (P = 0.23).
- **Crypto before the test years** (2010/2017-2021, the years the sayings grew from): "avoid September" looked best
  (BTC Sharpe 1.22 against 1.08 in 2017-2021) and then lost in 2021-2026; "sell in May" and "Uptober" made less
  money than holding even in those years (BTC 2010-2021: +117% and +68% a year against +233%).

## Against your other options (same years)

| $2,000 from Dec 2021 to Nov 2026 | Ends at |
|---|---|
| Hold SPY | $3,440 |
| T-bills only | $2,415 |
| Hold BTC / best BTC month rule (T1) | $2,090 / $2,571 |
| Hold SOL / staked SOL (~5% a year) | $695 / ~$887 |
| Hold ETH | $718 |
| The memecoin rule (about -5% a trade) | loses about 5% every trade; ~$1,550 after 5 trades, ~$1,200 after 10 |

Over the long stock tests: SPY held from Nov 2002 made $26,410 (T-bills only: $2,995); from Feb 1993, $60,967
(T-bills only: $4,586). Every month rule here loses far less than the memecoin rule, because it trades only twice
a year. None beat holding SPY, and none beat holding the coin by more than random months did.

## What it would take in practice ($700-$2,000, no country assumed)

Two trades a year on dates you can put in a calendar: about $1-$3 a switch on $700-$2,000 of crypto (0.15%), well
under $1 on SPY. The real costs are elsewhere: each sale can be a taxable event in many countries; the idle money
has to actually earn T-bill rates (a T-bill or money-market fund; a stablecoin "earn" product adds platform risk);
and the rule has to be followed through years when it looks wrong. None of that is worth doing for a rule that did
not beat holding.

## Honesty

- **Tried:** 5 tests with a verdict and 5 reported without one (F1 crypto and stocks, October only, Santa only,
  January only), all named in PLAN.md before any data was downloaded. Nothing was added after seeing results.
- **Seen when:** PLAN.md was committed (01:53 UTC) before any download. While finding the sources, search snippets
  showed a few test-year facts (BTC up in Septembers 2023-2025, a red October 2025, a Q4 2025 fall, a rising
  September 2026); they are listed in the plan and could not change a rule, as every rule is the saying as written.
  F1's months were picked on the early years only (fit.py cuts the data first). The code was debugged on the
  context years only (context_check.json), frozen (frozen.json, code hash f741464312b8f466) and committed, then
  scored once.
- **Amendments** (PLAN.md): curl for Nasdaq; the dividend check moved to stockanalysis.com (Nasdaq lists no SPY
  dividends); one data rule tripped (Binance vs Coin Metrics month-ends within 1% on 93-94% of months, not 99%):
  investigated (a cross-exchange USD reference rate against a USDT last trade, worst in 2017-2019 and on volatile
  days; no bias), and the scored years use Binance only, as planned. A note added to TABLES.md after scoring: the
  1977-2026 context rows start on Jan 3, 1977, so their first window is partial.

## Limits

- Crypto has 5 scored years (5 of each month). A real effect of a few percent a month could be neither proven nor
  ruled out; what can be said is that the sayings did not show up in money.
- The crypto test years start at the Nov 2021 top, so holding looks poor and anything in T-bills looks good. The
  random-months null is there for exactly this reason.
- SPY, not the whole market; T-bills for crypto cash assume access to them (0% is shown); trades at the month's last
  close; taxes, account fees and FX ignored; the T5 window joins the Santa rally and the January effect into one test.

## Sources

Rules: Bouman, S. and Jacobsen, B. (2002), "The Halloween Indicator, 'Sell in May and Go Away': Another Puzzle",
*American Economic Review* 92(5): 1618-1635, https://ideas.repec.org/a/aea/aecrev/v92y2002i5p1618-1635.html;
Hirsch, Y., *Stock Trader's Almanac* (1972), via https://en.wikipedia.org/wiki/Santa_Claus_rally and
https://www.nasdaq.com/articles/what-is-a-santa-claus-rally; Rozeff, M. and Kinney, W. (1976), "Capital market
seasonality: The case of stock returns", *Journal of Financial Economics* 3(4): 379-402; Wachtel, S. (1942),
*Journal of Business* 15(2): 184-193; CoinDesk (A. Dragosch, May 1, 2024), "'Sell in May and Go Away': The
Seasonality of Crypto-asset Returns", https://ca.finance.yahoo.com/news/sell-may-away-seasonality-crypto-160000451.html;
CoinDesk (May 2, 2022), https://www.coindesk.com/markets/2022/05/02/bitcoin-immune-to-sell-in-may-adage-if-history-is-guide/;
Decrypt (Sep 30, 2025), https://decrypt.co/342226/uptober-here-what-means-bitcoin; ForkLog (Oct 1, 2025),
https://forklog.com/en/analysts-elucidate-the-pattern-of-seasonal-rallies-in-q4/; Kitco (Oct 7, 2024),
https://www.kitco.com/news/article/2024-10-07/jpmorgan-predicts-bullish-uptober-bitcoin-begins-q4-rally;
CryptoSlate (Sep 3, 2022), https://cryptoslate.com/research-september-is-historically-the-worst-month-for-btc-since-2013/;
Decrypt (2024), https://decrypt.co/248314/september-effect-bitcoin-wall-street.

Data (public, keyless): Binance public data, https://data.binance.vision/ (BTCUSDT, ETHUSDT, SOLUSDT daily);
Coin Metrics community API, https://community-api.coinmetrics.io/v4/ (PriceUSD); Ken French data library,
https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html (Fama/French factors, monthly and daily);
Yahoo Finance chart API (SPY, one request); Nasdaq, https://api.nasdaq.com/api/quote/SPY/historical; stockanalysis.com
history API (SPY adjusted close); US Treasury daily bill rates,
https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_bill_rates.

## Files and rerun

In `research/quant/round8/months/`: PLAN.md (plan and amendments), RESULTS.md (this), TABLES.md (every table),
results.json, checks.json, fit_results.json, frozen.json, context_check.json (the pre-freeze debug run), bench.json;
code: fetch.py, checks.py, common.py (loaders and engine), selftest.py, fit.py, freeze.py, score.py, bench.py,
report.py. Raw downloads are not kept (the scratch folder is set in `common.SCRATCH`).

```
S=<an empty scratch folder>; set common.SCRATCH to it
python -I fetch.py $S                 # ~15 minutes, ~10 MB, about one request a second
python -I checks.py                   # exits 1 here: the Binance vs Coin Metrics rule (see Amendments)
python -I selftest.py                 # 8 checks on synthetic data
python -I fit.py                      # F1's months, early years only
python -I freeze.py                   # frozen.json
nice -n 10 python -I score.py         # ~1 minute, results.json
python -I bench.py; python -I report.py
```
