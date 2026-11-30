# Post-earnings-announcement drift (PEAD) in S&P 500 stocks: results (Nov 30, 2026)

## The answer

1. **No. Buying a stock after a big earnings surprise did not beat SPY, or similar random stocks, after costs in
   2017 - Nov 2026.** 0 of the 5 rules fixed in advance passed (the bar was P < 0.01 on both; the best P was
   0.14). The rule picked on the earlier years (buy the top 5% of surprises, hold 60 trading days, about 3 months)
   made **+3.3% a trade** after costs, but SPY made **+3.8%** over the same days.
2. **The drift was real until about 2008, then it went away.** In 2005-2008 the stocks with the best surprises beat
   those with the worst by **2.7%** over the next 3 months. Since 2009 that gap is about zero on average (2017-2026:
   +0.07%). This matches Martineau (2022): in big US stocks the price now moves on the announcement days and stops.
3. **The surprise is big, but it's over before you can buy.** The best 10% of announcements beat SPY by about
   **11%** over the 3 announcement days. Buying at the close two days later and holding a week lost **0.34% a
   trade** against SPY. Costs (about 0.35% a round trip) ate whatever was left.
4. **In money:** $2,000 on the chosen rule from Jan 2017 became **$6,081** (about 100 trades a year, up to 46
   stocks at once). SPY turned $2,000 into **$7,528** with one purchase. Worst fall: -40% against -34%.
5. **Against our other options:** much better than the memecoin rule (about -5% a trade), worse than plain SPY.
   Staking SOL pays about 5% a year for no work; holding BTC made +50% a year since 2017, with an 83% fall on the way.

**What it means for the owner:** one of the oldest patterns in the stock market no longer pays, at least in big US
stocks. The news gets priced in on the announcement days; what is left afterwards is smaller than the trading costs.
An S&P 500 index fund did better with one purchase, no work and less tax paperwork. Nothing to build.

**Next action for you: none.**

---

## How it was done

The plan (`PLAN.md`) was committed at 18:57 UTC, before any filing or price history was downloaded. Everything below
follows it; 4 amendments are logged in its table (3 before any return was computed, 1 note after).

- **Universe:** S&P 500 members, point in time: the public daily member list from `github.com/fja05680/sp500`
  (built from Clenow's Norgate-based list plus Wikipedia's change history, to Aug 18, 2026), extended to Nov 2026 with
  Wikipedia's changes table. Current members also count from Wikipedia's "Date added" (catches ticker changes such as
  FB -> META). Russell 1000-size stocks outside the S&P 500 are not included.
- **Announcement dates:** every SEC 8-K with Item 2.02 ("Results of Operations"; Item 12 before Aug 2004) from
  EDGAR's public company filing lists: 54,156 filings for 621 companies. The acceptance time decides day 0: filed at or
  after 4 pm New York time -> the next trading day. 53% were filed before the open, 38% after the close, 9% during
  the day. Filings within 5 trading days of each other count as one announcement.
- **The surprise** (measure a): the stock's move minus SPY's over days -1 to +1 (the earnings-announcement return of
  Chan, Jegadeesh & Lakonishok 1996 and Brandt et al. 2008). It is ranked against all announcements of the previous
  365 days, so the rule only uses what was known. 36,125 ranked announcements, about 1,100 a year early on and 2,000
  a year now.
- **Measure (b), EPS against the analyst consensus, was dropped:** Nasdaq's public page shows only the last 4 quarters
  per stock (from Zacks); a history of analyst forecasts (I/B/E/S, Zacks) needs a paid account.
- **The trade:** buy at the close of day +2 (the surprise is known at the close of day +1), sell 5, 20 or 60 trading
  days later. Total returns from Yahoo's adjusted close.
- **Costs per side:** 0.05% / 0.10% / 0.20% by daily dollar volume (over $500M / $100-500M / under $100M), plus 0.05%
  slippage, doubled on a day the stock moved more than 4%. That came to about **0.41% a round trip** on the fitting
  years and **0.35%** on the scored years.
- **Nulls:** (1) SPY over the same days, no cost; (2) 20 random S&P 500 members of the same industry (Fama-French
  12) and the same size third, bought and sold on the same days with the same costs; (3) a check: the same stock on
  20 random non-announcement days.
- **The bar:** on 2017-01-03 to 2026-11-27, scored once, the mean excess per trade over SPY and over null 2 both
  above 0 with P < 0.05/5 = 0.01 (P from a block bootstrap of months, 3-month blocks, 10,000 draws).
- **The 5 rules (k = 5):** top 10% of surprises held 5, 20 or 60 days (V1-V3); top 5% held 20 or 60 days (V4, V5).
  The fitting years (Apr 2004 - Dec 2016) picked V5 as the headline rule.
- A synthetic self-test (`selftest.py`) found a planted drift and found none in data without it, before scoring.

## Results

All tables: `TABLES.md`. "Over SPY" = the trade after costs minus SPY over the same days.

### The rules on the scored years (2017 - Nov 2026), scored once

| Rule | Trades (a year) | Mean after costs | Over SPY (P) | Over random similar stocks (P) | Passes? |
|---|---|---|---|---|---|
| V1: top 10%, 5 days | 1,986 (200) | +0.07% | -0.34% (0.99) | -0.04% (0.66) | no |
| V2: top 10%, 20 days | 1,943 (196) | +1.30% | +0.03% (0.49) | +0.05% (0.41) | no |
| V3: top 10%, 60 days | 1,932 (195) | +2.94% | -0.78% (0.92) | -0.26% (0.77) | no |
| V4: top 5%, 20 days | 987 (100) | +1.47% | +0.18% (0.36) | +0.24% (0.14) | no |
| **V5: top 5%, 60 days (headline)** | 984 (99) | +3.29% | -0.54% (0.77) | +0.09% (0.43) | no |

Fewer than half the trades beat SPY (44-47%). Doubling the costs makes every rule worse against SPY (V5: -0.91%).

### The same rules on the fitting years (Apr 2004 - Dec 2016)

| Rule | Trades | Over SPY (P) | Over random similar stocks (P) |
|---|---|---|---|
| V1 | 1,759 | -0.27% (0.98) | -0.03% (0.58) |
| V2 | 1,759 | +0.15% (0.25) | +0.36% (0.03) |
| V3 | 1,723 | +1.05% (0.013) | +0.82% (0.008) |
| V4 | 909 | +0.45% (0.07) | +0.73% (0.004) |
| V5 | 891 | +1.40% (0.024) | +1.28% (0.017) |

Even on the years that chose the rule, no rule cleared both halves of the bar (V3 came closest). The 60-day rules
made about +1% over SPY there; on the new years they made about -0.5% to -0.8%.

### The drift by surprise decile (stock minus SPY, days 2-60 after the announcement)

| Decile | Fitting years: surprise, then days 2-60 | Scored years: surprise, then days 2-60 |
|---|---|---|
| 1 (worst news) | -10.0%, then +0.77% | -11.5%, then -0.26% |
| 5 | -0.4%, then +0.40% | -0.6%, then -1.28% |
| 10 (best news) | +10.4%, then +1.39% | +11.1%, then -0.19% |
| best minus worst | +0.62% (days 2-5: +0.07%, 2-20: +0.27%) | **+0.07%** (2-5: -0.22%, 2-20: +0.20%) |

There is no orderly pattern from decile 1 to 10 on the scored years (full table in `TABLES.md`). In the fitting
years every decile beat SPY over days 2-60, a sign of the survivorship bias below (the stocks in this data are mostly
ones that survived).

### By era (before and after the key papers)

| Era | Best 10%: days 2-60 vs SPY | Worst 10% | Best minus worst, days 2-60 |
|---|---|---|---|
| 2005-2008 (before Brandt et al. 2008) | +0.92% | -1.81% | **+2.73%** |
| 2009-2016 | +1.44% | +1.50% | -0.06% |
| 2017-2021 | -0.07% | +1.21% | -1.28% |
| 2022 - Nov 2026 (after Martineau 2022) | -0.24% | -1.43% | +1.19% |

Ball & Brown (1968), Bernard & Thomas (1989, 1990) and Chan et al. (1996) all came out long before this data starts
(the 8-K Item 2.02 rule began in Aug 2004), so only "after publication" can be shown for them: the drift they found
was still visible in 2005-2008 and then faded. The long-short spread (best 10% minus worst 10%, context only) was
+0.62% over 60 days before costs on the fitting years and +0.02% on the scored years; after costs, +0.38% and
-0.44% (short-side borrow fees not counted).

### Money: $2,000 from Jan 3, 2017 to Nov 27, 2026 (idle cash in T-bills)

| | $2,000 became | A year | Worst fall | Positions at once |
|---|---|---|---|---|
| V5 (headline), every signal, equal weights | $6,081 | +11.9% | -40% | 24 on average, 46 at most |
| V5, 10 slots (each signal takes a tenth if a slot is free) | $7,976 | +15.0% | -37% | 10; took 395 of 1,008 signals |
| V3, every signal | $5,495 | +10.8% | -39% | 47 on average, 88 at most |
| V1, every signal | $2,132 | +0.7% | -47% | 4 on average, 34 at most |
| SPY, bought once | **$7,528** | **+14.3%** | -34% | 1 |
| T-bills | $2,557 | +2.5% | 0% | |

The 10-slot version of V5 ended above SPY, but it took only the first signals of each earnings season, so which
trades it got is luck: per trade the same rule trailed SPY. Nothing about it was tested in advance.

### Against holding and the other options (same years where possible)

| | Result |
|---|---|
| SPY | $2,000 -> $7,528 (+14.3% a year, worst fall -34%) |
| BTC | $2,000 -> $114,704 (+50.5% a year, worst fall -83%) |
| SOL (from Apr 2020, its first Yahoo day) | $2,000 -> $150,528 (+92% a year, worst fall -96%); about 5% a year more if staked |
| Staking SOL | about +5% a year in SOL |
| The memecoin rule | about -5% a trade |
| PEAD headline rule (V5) | +3.3% a trade, but -0.5% a trade against SPY over the same days |

## What it would take in practice ($700 - $2,000)

- **Work:** after every trading day in earnings season, find which S&P 500 companies reported, compute each one's
  3-day move against SPY, compare it with the past year's moves, and place a buy at the next day's close. About 100
  buys a year (top 5%) or 200 (top 10%), bunched into 4 seasons (late Jan - Feb, Apr - May, Jul - Aug, Oct - Nov).
- **Account size:** the headline rule held 24 stocks on average and 46 at most. On $2,000 that's $40-80 a stock; on
  $700, $15-30. The median S&P 500 share costs about $150 today (38% cost over $200), so this needs a broker with
  fractional shares and zero commissions. Any fixed fee per trade (even $1) would cost 1-3% a trade at these sizes.
- **Taxes:** every sale is a short-term gain or loss in most tax systems; that favours one index fund held for years.
- **The data:** earnings dates and prices are free (SEC, Yahoo), but a daily routine like this is easy to get wrong
  by hand.

## Honesty

- **Variants:** exactly 5 tested against the bar, all reported. Context without a verdict: the long-short spread
  (3 holds), the worst decile bought, costs doubled, two portfolio versions per rule.
- **What was seen when (UTC, Nov 30):** 18:57 plan committed (only formats and counts seen). 19:09 scripts and the
  hand review of reused tickers committed (amendment 1; names and dates only). 19:41 data checks committed
  (amendment 2: 9 broken Yahoo spin-off adjustments set to 0; amendment 3: the random-days check made
  market-adjusted); no return had been computed. 19:41 fitting years run, headline V5 frozen and committed at 19:42.
  19:42 scored years run once. Amendment 4 (no change) notes that ranks started in Apr 2004, not early 2005 as the
  plan guessed, because the 400-announcement minimum was met after one season.
- Nothing was re-run or changed after the scored results were read, except the write-up.

## Limits

- **Survivorship bias:** Yahoo keeps no history for most companies that were taken over or went bankrupt. Of the
  ~495 members on an average day, the data covers about 270 in 2004 (54%), 420 in 2017 (83%) and 496 in 2026 (99%).
  The scored years cover about 90%. The missing ones are mostly later takeovers (which tend to jump) and failures
  (which tend to fall), so the bias can go either way; it flatters "over SPY" in the early years (every decile beat
  SPY), which is why the random-similar-stock null matters more. 246 of 8,531 company-years (2.9%) also lack filings
  because the company changed its SEC filer number (Alphabet, Disney, Medtronic, Linde...) or does not file results
  under Item 2.02 (Exxon).
- **Ticker reuse:** former members were matched to today's SEC filers by ticker and checked by hand
  (`ticker_overrides.csv`); a few mistakes may remain.
- **Dates:** the 8-K is usually filed with the press release, but a late filing would put day 0 after the real news;
  the -1..+1 window and entry at day +2 limit the damage.
- **Only one surprise measure:** analyst-based surprises (measure b) could not be tested without paid data. The
  literature finds the same fade for them in large stocks (Martineau 2022).
- **Costs are assumed, not measured,** and the size proxy is trading volume, not market value.
- Only S&P 500 stocks: the drift is said to survive longer in small and micro-cap stocks, which this test did not
  cover (and which cost more to trade).

## Sources

- SEC EDGAR company filing lists: `https://data.sec.gov/submissions/CIK##########.json`; entity search
  `https://efts.sec.gov/LATEST/search-index?keysTyped=<TICKER>`
- Yahoo Finance chart API: `https://query1.finance.yahoo.com/v8/finance/chart/<TICKER>`
- S&P 500 members by day: https://github.com/fja05680/sp500
- Wikipedia: https://en.wikipedia.org/wiki/List_of_S%26P_500_companies and
  https://en.wikipedia.org/wiki/Historical_components_of_the_S%26P_500
- Fama-French 12 industries: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/Siccodes12.zip
- Nasdaq earnings surprises (checked, last 4 quarters only): `https://api.nasdaq.com/api/company/<TICKER>/earnings-surprise`
- Ball & Brown (1968), "An empirical evaluation of accounting income numbers", Journal of Accounting Research 6(2).
- Bernard & Thomas (1989), "Post-earnings-announcement drift: delayed price response or risk premium?", Journal of
  Accounting Research 27: https://econpapers.repec.org/RePEc:bla:joares:v:27:y:1989:i::p:1-36 ; and (1990), Journal of
  Accounting and Economics 13.
- Chan, Jegadeesh & Lakonishok (1996), "Momentum strategies", Journal of Finance 51(5).
- Brandt, Kishore, Santa-Clara & Venkatachalam (2008), "Earnings announcements are full of surprises", working paper.
- Martineau (2022), "Rest in Peace Post-Earnings Announcement Drift", Critical Finance Review 11(3-4): 613-646:
  https://nowpublishers.com/article/Details/CFR-0122

## Files and rerun

Folder `research/quant/round8/pead/`: `PLAN.md` (plan and amendments), `RESULTS.md` (this), `TABLES.md` (every
table), `results.json` (scored years), `train_results.json` and `frozen.json` (fitting years and the headline rule),
`checks.json` and `prep_stats.json` (data checks), `context.json` (BTC, SOL), `announcements.csv.gz` (every
announcement with its surprise), `filings_8k.csv.gz`, `companies.csv`, `members.csv.gz`, `universe_tickers.csv`,
`ticker_cik.csv`, `ticker_overrides.csv`, `adjust_flags.csv`; scripts listed below plus `core.py`, `mapping.py`,
`net.py`, `inspect_prices.py`.

```
P="/home/user/ClaudeBot/.venv/bin/python -I"; cd research/quant/round8/pead
$P fetch_lists.py; $P universe.py; $P fetch_cik.py      # lists, membership, ticker -> SEC filer (~15 min)
$P fetch_edgar.py; $P fetch_yahoo.py                    # filings and prices (~30 min each, 1 request a second)
$P scan_adjust.py; $P prepare.py; $P checks.py          # data rules and checks
$P selftest.py                                          # synthetic check of the scoring code
$P analysis.py fit; $P analysis.py score                # fitting years, then the scored years
$P context.py; $P report.py                             # BTC/SOL context, TABLES.md
```

Raw downloads lived in the session's scratch folder and were deleted at the end. Nothing here touched the memecoin
bot, its data or memecoins.
