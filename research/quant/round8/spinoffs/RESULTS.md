# Buying new US spin-offs after the forced selling: results (Dec 1, 2026)

## The answer

1. **No. 0 of the 5 rules passed** (the bar was P < 0.01). The main rule: buy each new spin-off at the close of its
   20th trading day, sell 12 months later. On the 80 spin-offs listed 2019 - Nov 2026 (not used to look at the rule),
   the average trade made **+48%** after costs, SPY **+14%** over the same days. But the typical trade (the median)
   made **+12%**, and only **45% beat SPY**.
2. **Three giant winners carried it.** Sandisk went up **13x** in its first year, Resolute Holdings **5x**, Cerence
   **4x**. $2,000 run through the rule (from Mar 29, 2019) became **$28,248**; SPY made **$5,189**. Take out those
   three stocks and the same account made **$5,262**: about the same as SPY. That is a lottery, not a reliable edge,
   and the strict check said so (P 0.07 against SPY, 0.03 against small caps).
3. **The forced selling is real but small.** From the first trading day to day 20, new spin-offs fell **3.2% more
   than SPY** in 2019-2026 (6 in 10 lagged). In 2005-2018 there was no dip at all (-0.1%).
4. **The lazy option, the spin-off ETF (CSD), did not beat SPY.** $2,000 from Mar 2019 became **$4,970** in CSD and
   **$5,260** in SPY, with a much deeper fall (**-46%** against -25%). Since its start in Dec 2006: $10,109 against
   $10,298 (prices only). It did beat small caps (IWM: $3,490).
5. **Many spin-offs are missing.** Only 176 of 320 have prices (44% of 2005-2018, 79% of 2019-2026). Of the 144
   missing, 85 were bought out (most more than 2 years after listing) and 41 went bust or were delisted.

**What it means for the owner.** The famous spin-off effect shows up only as a handful of huge winners in a crowd of
average stocks. You can't tell in advance which ones they are, and most spin-offs did about as well as SPY or worse.
With $2,000 you would hold about 7 spin-offs at a time ($280 each) and make about 20 trades a year to get a result
that, without luck, matched one index fund. This is far better than the memecoin rule (about -5% a trade), but it does
not beat holding SPY reliably.

**Next action for you: none.**

## How it was done

- **Plan first.** `PLAN.md` (question, data, event rules, costs, the 5 tests, nulls, time split, bar) was committed at
  03:29 UTC before any price was downloaded. Five amendments followed (table in PLAN.md), each with its time and
  whether it came before its data was read. The code and lists were frozen (`frozen.json`, digests checked by
  `score.py`) and committed before the one scoring run at 05:31 UTC.
- **The spin-offs.** EDGAR full-text search: every Form 10 (10-12B or 10-12G) filed Jul 2004 - Nov 2026 containing
  "spin-off" (or spinoff, spin off, spun off) and, in the same filing, "information statement" (the document sent to
  the parent's holders). Kept: a company with no earlier annual or quarterly reports (new), that went ahead (filed a
  10-Q or 10-K afterwards), not a fund, shell or tracking stock, and certified for listing by NYSE, Nasdaq or NYSE
  American (or listed there today). 830 candidate filers, 320 spin-offs listed from 2005 to Nov 2026.
- **Ticker and first trading day.** The filer's current ticker from EDGAR; its Nasdaq price series must start within
  10 days before to 120 days after the exchange certification (a reused ticker does not match). Nasdaq's series
  include the 1-3 weeks of "when-issued" trading before the spin, so day 1 (the first regular-way day) is the first
  trading day after the date of the spin-off's separation 8-K (150 cases), else the first day with at least half the
  top volume of the first 25 days (26 cases). Checked against the regular-way dates of 22 well-known spin-offs: 12
  exact, 9 off by 1-3 days, 1 by 5.
- **Prices.** Nasdaq's public chart data (split-adjusted closes, no dividends) for the spin-offs, SPY, IWM, IJH, CSD
  and the random stocks alike. T-bills: the Treasury's daily 13-week bill rate. BTC and SOL: Coinbase.
- **Costs per side:** $0 commission; half-spread 0.05-0.80% by the stock's daily dollar volume, plus 0.05%
  slippage, doubled on days the stock moved more than 4% and on day 1. Average round trip: 0.6-1.1%.
- **The 5 tests (k = 5):** T1 all spin-offs, buy at the day-20 close, hold 12 months; T2 buy at the day-1 close, 12
  months; T3 day 20, 24 months; T4 small spin-offs only (trading value below the median of the previous 3 years'
  spin-offs), day 20, 12 months; T5 the spin-off ETF CSD held. Context only: 6-month holds.
- **The test.** Overlapping holds are tested as a monthly portfolio: each month, every open position with an equal
  weight; SPY (and IWM) over exactly the same days. A rule passes only if its average monthly excess over SPY and over
  IWM each have P < 0.01 (block bootstrap of the months, 6-month blocks; the larger of the usual P and the uncentred
  one, where the monthly gaps are recentred on zero), and if fewer than 1% of 1,000 random portfolios beat it (each
  position swapped for a random one of the 20 stocks closest in trading value on the same days, same costs).
- **Time split.** Spin-offs listed 2005-2018 (219, 96 priced) were the fitting set, used to check code and data and
  seen before freezing; nothing was tuned. Spin-offs listed Jan 2019 - Nov 2026 (101, 80 priced) were scored once.

## Results

All tables: `TABLES.md`. Returns are prices only, after costs.

**The average path after listing (from the day-1 close, minus SPY over the same days)**

| | fit 2005-2018 (96): average | median | scored 2019-2026 (80): average | median | scored: ahead of SPY |
|---|---|---|---|---|---|
| day 20 | -0.1% | +0.9% | **-3.2%** | -4.6% | 41% |
| 3 months | +0.3% | +1.0% | -1.8% | -8.6% | 41% |
| 6 months | +2.0% | -0.9% | +0.8% | -7.1% | 41% |
| 12 months | +11.1% | +0.1% | +31.3% | -1.7% | 48% |
| 24 months | +12.6% | +3.1% | +26.6% | -12.9% | 44% |

Day 1 itself (first open to close, scored): average +6.7%, median 0.0%. The averages sit far above the medians: a few
huge winners, most spin-offs near or below SPY.

**The five rules, scored once (spin-offs listed Jan 2019 - Nov 2026)**

| rule | trades | average a trade | median | SPY same days | beat SPY | vs SPY a month (P / uncentred) | vs IWM a month (P / uncentred) | P vs random stocks | passes |
|---|---|---|---|---|---|---|---|---|---|
| T1 day 20, 12 months | 80 (66 full) | +48.5% | +11.8% | +13.6% | 45% | +1.70% (0.008 / **0.068**) | +2.02% (0.002 / **0.029**) | 0.001 | no |
| T2 day 1, 12 months | 80 (67) | +43.8% | +15.2% | +13.8% | 48% | +1.06% (0.054 / 0.202) | +1.37% (0.014 / 0.097) | 0.024 | no |
| T3 day 20, 24 months | 80 (60) | +61.2% | +23.6% | +33.0% | 43% | +0.82% (0.069 / 0.150) | +1.15% (0.007 / 0.034) | 0.010 | no |
| T4 small only, 12 months | 39 (33) | +35.8% | +12.4% | +14.6% | 39% | +1.89% (0.125 / 0.177) | +2.21% (0.065 / 0.132) | 0.014 | no |
| T5 CSD ETF, Mar 2019 - Nov 2026 | 93 months | | | | | +0.12% (0.35 / 0.46) | +0.48% (0.04 / 0.06) | | no |

"Trades" counts positions; the per-trade columns use the ones whose hold had ended. The 6-month hold (context) looked
like T1 (+1.47% a month over SPY, uncentred P 0.054). Doubling every stock cost moves each monthly gap by under 0.1
point. On the fit years, T1 made +1.24% a month over SPY (P 0.027) and also failed.

**What drove T1 (descriptive, after scoring; `extra.json`)**

| | $2,000 buy-and-hold account | monthly portfolio | monthly gap over SPY (P / uncentred) |
|---|---|---|---|
| all 80 spin-offs | $28,248 | $16,632 | +1.70% (0.008 / 0.068) |
| without Sandisk (+1,198% in 12 months) | $16,568 | $10,956 | +1.19% (0.009 / 0.050) |
| without the top 3 (Sandisk, Resolute Holdings +404%, Cerence +318%) | **$5,262** | $6,699 | +0.60% (0.057 / 0.124) |
| SPY over the same months (from Mar 29, 2019) | $5,189 | | |

By entry year the median 12-month trade beat SPY's average only for 2022 and 2025 entries; 2019 entries had a median
of -30% (SPY +4%). Worst trades: RenX -87%, Korsana -78%, Orion Office REIT -52%.

## Against T-bills, SPY, small caps, the ETF, BTC, SOL and the memecoin rule ($2,000, Feb 28, 2019 - Nov 30, 2026)

| option | $2,000 became |
|---|---|
| T1 spin-off rule, buy-and-hold account (from Mar 29, 2019; SPY from then: $5,189) | $28,248 (without its top 3 winners: $5,262) |
| T1 spin-off rule, monthly portfolio (same start) | $16,632 |
| T-bills | $2,496 |
| SPY (price only; dividends add about 1.5% a year) | $5,260 |
| IWM (small caps) | $3,490 |
| IJH (mid caps) | $3,792 |
| CSD (spin-off ETF) | $4,970 |
| BTC | $31,402 |
| SOL (from Jun 17, 2021, its first Coinbase day) | $3,693 |
| SOL staked (~5% a year on top) | ~$4,819 |
| Memecoin rule (about -5% a trade), 20 trades | ~$717 |

Worst falls: the T1 monthly portfolio -36%, CSD -46%, SPY -25%.

## What it would take in practice ($700-$2,000, no country assumed)

- **Finding them:** about 10 new US spin-offs a year here (Form 10 filings on EDGAR; the exchange lists the first
  regular-way day). You need a calendar to buy on day 20 and sell a year later: about 20 trades a year.
- **Account size:** about 7 open positions at once (up to 10): $280 each with $2,000, $100 with $700. Fractional
  shares are needed at $100 slices; at $280, 2.5% of the spin-offs cost more than one slice per share.
- **Costs:** $0 commission at most brokers since Oct 2019 (before that $5-10 a trade would have taken 2-4% of a $280
  slice each way). Spreads: about 0.6% a round trip on average here, more on tiny spin-offs.
- **Taxes, in plain words:** buying spin-off shares on the market is an ordinary purchase. Owning the parent through a
  spin-off can be taxable for some holders (some spin-offs are taxable distributions, and some countries tax the new
  shares like a dividend). Selling at a gain is taxed where you live; in many places gains held under a year are
  taxed more than longer holds, and a 12-month hold sits right at that line.
- **The lazy way** (CSD, about 0.6% a year in fees) tracked SPY with deeper falls.

Since nothing passed, no forward paper test is proposed.

## Honesty

- **Tests:** 5 frozen tests (k = 5) and one context hold (6 months). None passed. Nothing was re-run to find a better
  rule. The post-scoring breakdown (`extra.py`) is descriptive and changes no verdict.
- **Seen before freezing:** the fit spin-offs' results (all variants), the self-test, the price-only data checks over
  all events (dates of moves beyond +-50% and of large falls), the volumes of 13 known spin-offs' first days (to fix
  the day-1 rule), and a dry run of the scoring code on the fit years cut at the split date.
- **Amendments** (all in PLAN.md): (1) the information-statement rule, to drop non-spin-off Form 10s (before any
  spin-off price); (2) also trying OTC tickers, and the self-test planting on random stocks; (3) day 1 skips
  when-issued trading (dates and volumes only); (4) the "own spin-off" price fix no longer fires on the spin-off's
  own separation filing (it had been erasing real early falls; the change can only lower returns); (5) freezing.
- **The uncentred check decided it.** T1's usual bootstrap P against SPY was 0.008, below the bar; the uncentred one
  (gaps recentred on zero) was 0.068. With a few giant winners, the usual P is too optimistic; this is the lesson from
  earlier studies, and the plan made the larger P the bar.
- Downloads: about 1,400 SEC requests and 1,750 Nasdaq requests (2 s or more apart), 23 Treasury files, 21 Coinbase
  pages. Yahoo was not used: no delisted spin-off has a ticker left in EDGAR to ask for.

## Limits

- **Survivorship.** Prices exist only for spin-offs that still trade under their own ticker (176 of 320). Of the 144
  missing, 85 were bought out, 16 went bankrupt, 25 were delisted for other reasons and 18 still file but could not
  be matched (ticker changed, OTC, or a series that starts too late). Most buyouts and failures came more than 2 years
  after listing, so they would rarely end a 12-month hold early, but their returns before that are unknown. Buyouts
  (85) outnumber failures (41): Cusatis, Miles & Woolridge found spin-off gains came mostly from takeovers, so the
  missing ones may hold some of the edge; failures pull the other way. The scored years miss only 21 of 101 (10
  bought out, 5 failed), so the scored verdict is the more reliable one. The random stocks are today's survivors
  too.
- **The event list.** Full-text search may miss some filings before 2007 (only 7-8 a year found in 2005-2006).
  Spin-offs registered without a Form 10 (an IPO first, or a merger at the spin) are not included, and three real
  ones (Ticketmaster 2008, Virtus 2008, Lands' End 2014) were dropped by the "new company" rule because their filer
  numbers had old reports. A few non-spin-off listings may remain (e.g. companies leaving bankruptcy).
- Day 1 is off by 1-3 trading days for some spin-offs (checked on 22). Prices only (no dividends) on both sides.
  Costs are a schedule, not real quotes. Size is trading value, not market value. 80 scored spin-offs over 92
  months is a small, heavy-tailed sample. The parents were not tested (their tickers are only in the filings' text,
  which this network cannot read).

## Sources

- SEC EDGAR full-text search: `https://efts.sec.gov/LATEST/search-index?q=...&forms=10-12B,10-12G&dateRange=custom`
- SEC EDGAR submissions: `https://data.sec.gov/submissions/CIK##########.json` (and its older `-submissions-00N` files)
- Nasdaq chart data: `https://api.nasdaq.com/api/quote/<SYM>/chart?assetclass=stocks|etf&fromdate=2004-01-01&todate=2026-11-30`;
  screener: `https://api.nasdaq.com/api/screener/stocks?tableonly=true&download=true`
- US Treasury daily bill rates: `https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/<YEAR>/all?type=daily_treasury_bill_rates`
- Coinbase Exchange candles: `https://api.exchange.coinbase.com/products/<PAIR>/candles`
- Cusatis, Miles & Woolridge (1993), "Restructuring through spinoffs: The stock market evidence", Journal of
  Financial Economics; McConnell & Ovtchinnikov (2004), "Predictability of long-term spinoff returns", Journal of
  Investment Management; Shumway (1997), "The delisting bias in CRSP data", Journal of Finance; Corwin & Schultz
  (2012), "A simple way to estimate bid-ask spreads from daily high and low prices", Journal of Finance.

## Files and rerun commands

In `research/quant/round8/spinoffs/`:

- PLAN.md (plan and amendments), RESULTS.md, TABLES.md, results.json (the scoring run), fit_results.json,
  checks.json, coverage.json, selftest.json, extra.json, frozen.json, split.json
- candidates.csv (all 830 filers and the rule that dropped each), matched.csv (the 320 events, tickers, day 1, end
  states), pool.csv (the 1,500 random-stock pool; 2 rows were withheld after the scored run because their company
  names match the repository's name filter, so score.py's frozen-file check will stop until `pool.py` regenerates it)
- Scripts: common.py, fetch_fts.py, fetch_subs.py, events.py, pool.py, match.py, fetch_prices.py, fetch_misc.py,
  core.py, study.py, fit.py, selftest.py, dryrun.py, freeze.py, score.py, extra.py, coverage.py, report.py
- Rerun (project venv, `python -I`, from the folder; raw files go to the scratch folder and were deleted):
  `fetch_fts.py`, `fetch_fts.py infostatement`, `fetch_subs.py`, `events.py`, then save Nasdaq's screener JSON to
  `<scratch>/screener/screener.json` and run `pool.py`, `match.py symbols`, `fetch_prices.py <symbols file>` (SPY,
  IWM, IJH, CSD as `etf`; the event and pool symbols as `stocks`), `fetch_misc.py`, `match.py`, `coverage.py`,
  `fit.py`, `selftest.py`, `freeze.py`, `score.py`, `extra.py`, `report.py`. About 2 hours of downloads at the gentle
  pace; the analysis takes about a minute.
